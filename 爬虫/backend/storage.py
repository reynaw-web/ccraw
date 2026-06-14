from __future__ import annotations

from typing import Any
import json
import hashlib
import logging
import re
import socket
import time
from html import unescape
from urllib.parse import urlparse

from runtime_logging import get_logger, log_event


MAX_DIAGNOSTICS_JSON_BYTES = 12_000
MAX_EVENT_DIAGNOSTICS_JSON_BYTES = 8_000
MAX_STORED_COMMENTS = 200
MAX_COMMENT_CONTENT_LENGTH = 1200


def _normalize_task_status(status: str | None) -> str:
    return str(status or "failed")


def _display_task_status(
    status: str | None,
    *,
    task_result_status: str | None = None,
    primary_failure_type: str | None = None,
    captured_count: int = 0,
) -> str:
    current = _normalize_task_status(status)
    if (
        task_result_status == "partial_blocked"
        and current == "failed"
        and not primary_failure_type
        and captured_count > 0
    ):
        return "partial_success"
    return current


def _recompute_status(task: dict[str, Any]) -> str:
    completeness = task.get("review_completeness") or task.get("completeness") or {}
    captured_count = completeness.get("captured_count") or completeness.get("captured_reviews") or 0
    return _display_task_status(
        task.get("status"),
        task_result_status=task.get("task_result_status"),
        primary_failure_type=task.get("primary_failure_type"),
        captured_count=_redis_int(captured_count),
    )


def _truncate_text(value: str, limit: int) -> str:
    if len(value) <= limit:
        return value
    return value[: max(limit - 3, 0)] + "..."


def _sanitize_jsonish(
    value: Any,
    *,
    max_depth: int = 5,
    max_items: int = 20,
    max_string_length: int = 500,
) -> Any:
    if max_depth <= 0:
        return "[truncated-depth]"
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return _truncate_text(value, max_string_length)
    if isinstance(value, list):
        items = [_sanitize_jsonish(item, max_depth=max_depth - 1, max_items=max_items, max_string_length=max_string_length) for item in value[:max_items]]
        if len(value) > max_items:
            items.append(f"... ({len(value) - max_items} more items)")
        return items
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        items = list(value.items())
        for key, item in items[:max_items]:
            result[str(key)] = _sanitize_jsonish(
                item,
                max_depth=max_depth - 1,
                max_items=max_items,
                max_string_length=max_string_length,
            )
        if len(items) > max_items:
            result["_truncated_items"] = len(items) - max_items
        return result
    return _truncate_text(str(value), max_string_length)


def _json_dump_limited(value: Any, *, byte_limit: int) -> str:
    sanitized = _sanitize_jsonish(value)
    encoded = json.dumps(sanitized, ensure_ascii=False)
    if len(encoded.encode("utf-8")) <= byte_limit:
        return encoded
    clipped = _sanitize_jsonish(value, max_depth=4, max_items=12, max_string_length=220)
    encoded = json.dumps(clipped, ensure_ascii=False)
    if len(encoded.encode("utf-8")) <= byte_limit:
        return encoded
    fallback = {"truncated": True, "preview": _truncate_text(encoded, max(byte_limit // 2, 120))}
    return json.dumps(fallback, ensure_ascii=False)


def _json_dump_important(value: Any, *, byte_limit: int, important_keys: list[str] | None = None) -> str:
    encoded = json.dumps(value, ensure_ascii=False)
    if len(encoded.encode("utf-8")) <= byte_limit:
        return encoded
    return _json_dump_limited(value, byte_limit=byte_limit)


def _json_load_or_default(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default


def _sanitize_comments_preview(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    previews: list[dict[str, Any]] = []
    for item in items[:MAX_STORED_COMMENTS]:
        previews.append(
            {
                "author": _truncate_text(str(item.get("author") or ""), 80),
                "date": _truncate_text(str(item.get("date") or ""), 40),
                "rating": item.get("rating"),
                "content": _truncate_text(str(item.get("content") or ""), MAX_COMMENT_CONTENT_LENGTH),
            }
        )
    return previews


RUNNING_TASK_TTL_SECONDS = 24 * 60 * 60
SUCCESS_TASK_TTL_SECONDS = 30 * 24 * 60 * 60
FAILED_TASK_TTL_SECONDS = 14 * 24 * 60 * 60
MAX_REVIEW_PAGE_SIZE = 100
MAX_EVENT_STREAM_LENGTH = 500
LOGGER = get_logger("storage")
TASK_RESULT_STATUSES = [
    "queued",
    "running",
    "retrying",
    "success_target_reached",
    "success_available_exhausted",
    "no_product_reviews",
    "partial_blocked",
    "failed",
]

REDIS_TASK_HASH_FIELDS = [
    "task_id",
    "site_id",
    "url",
    "domain",
    "status",
    "collection_mode",
    "max_reviews",
    "pagination_mode",
    "render_mode",
    "debug_level",
    "time_range_label",
    "created_at",
    "primary_failure_type",
    "primary_failed_node_id",
    "provider_mode",
    "config_hash",
    "task_result_status",
    "strategy_level",
    "strategy_used",
    "review_mode",
    "review_limit",
    "review_since",
    "review_until",
    "captured_count",
    "deduped_count",
    "duplicate_reviews_removed",
    "target_reached",
]


class RedisProtocolError(RuntimeError):
    pass


class MinimalRedisClient:
    """Small RESP client for the Redis commands used by Phase 3 storage."""

    def __init__(self, url: str) -> None:
        parsed = urlparse(url)
        self.host = parsed.hostname or "127.0.0.1"
        self.port = int(parsed.port or 6379)
        self.db = int((parsed.path or "/0").strip("/") or "0")
        self.password = parsed.password
        self.decode_responses = True
        self._pipeline_commands: list[tuple[Any, ...]] | None = None

    def _connect(self) -> socket.socket:
        connection = socket.create_connection((self.host, self.port), timeout=5)
        stream = connection.makefile("rb")
        if self.password:
            self._write_command(connection, ("AUTH", self.password))
            self._read_response(stream)
        if self.db:
            self._write_command(connection, ("SELECT", self.db))
            self._read_response(stream)
        return connection

    def execute_command(self, *parts: Any) -> Any:
        if self._pipeline_commands is not None:
            self._pipeline_commands.append(parts)
            return self
        with self._connect() as connection:
            stream = connection.makefile("rb")
            self._write_command(connection, parts)
            return self._read_response(stream)

    def pipeline(self) -> "MinimalRedisPipeline":
        return MinimalRedisPipeline(self)

    def flushdb(self) -> Any:
        return self.execute_command("FLUSHDB")

    def hgetall(self, key: str) -> dict[str, Any]:
        raw = self.execute_command("HGETALL", key)
        return {str(raw[index]): raw[index + 1] for index in range(0, len(raw), 2)}

    def hget(self, key: str, field: str) -> Any:
        return self.execute_command("HGET", key, field)

    def lrange(self, key: str, start: int, stop: int) -> list[Any]:
        return list(self.execute_command("LRANGE", key, start, stop) or [])

    def llen(self, key: str) -> int:
        return int(self.execute_command("LLEN", key) or 0)

    def xrange(self, key: str, min_id: str = "-", max_id: str = "+", count: int | None = None) -> list[Any]:
        try:
            if count is None:
                rows = list(self.execute_command("XRANGE", key, min_id, max_id) or [])
            else:
                rows = list(self.execute_command("XRANGE", key, min_id, max_id, "COUNT", count) or [])
        except RedisProtocolError as exc:
            message = str(exc).lower()
            if "unknown command" not in message and "wrongtype" not in message:
                raise
            return self._xrange_from_list(key, count=count)
        normalized = []
        for row in rows:
            if not isinstance(row, list) or len(row) != 2:
                normalized.append(row)
                continue
            fields = row[1]
            if isinstance(fields, list):
                fields = {str(fields[index]): fields[index + 1] for index in range(0, len(fields), 2)}
            normalized.append((row[0], fields))
        if normalized:
            return normalized
        return self._xrange_from_list(key, count=count)

    def _xrange_from_list(self, key: str, *, count: int | None = None) -> list[Any]:
        raw_items = self.lrange(key, 0, -1)
        if count is not None:
            raw_items = raw_items[:count]
        rows = []
        for index, raw_item in enumerate(raw_items):
            fields = _json_load_or_default(raw_item, raw_item)
            if not isinstance(fields, dict):
                fields = {"value": fields}
            rows.append((f"{index}-0", fields))
        return rows
        return normalized

    def zscore(self, key: str, member: str) -> float | None:
        value = self.execute_command("ZSCORE", key, member)
        return None if value is None else float(value)

    def ttl(self, key: str) -> int:
        return int(self.execute_command("TTL", key))

    def _write_command(self, connection: socket.socket, parts: tuple[Any, ...]) -> None:
        encoded_parts = [self._encode_part(part) for part in parts]
        payload = [f"*{len(encoded_parts)}\r\n".encode("utf-8")]
        for part in encoded_parts:
            payload.append(f"${len(part)}\r\n".encode("utf-8"))
            payload.append(part)
            payload.append(b"\r\n")
        connection.sendall(b"".join(payload))

    def _encode_part(self, part: Any) -> bytes:
        if isinstance(part, bytes):
            return part
        if isinstance(part, bool):
            return b"1" if part else b"0"
        return str(part).encode("utf-8")

    def _read_response(self, stream: Any) -> Any:
        prefix = stream.read(1)
        if prefix == b"+":
            return stream.readline().rstrip(b"\r\n").decode("utf-8")
        if prefix == b"-":
            raise RedisProtocolError(stream.readline().rstrip(b"\r\n").decode("utf-8"))
        if prefix == b":":
            return int(stream.readline().rstrip(b"\r\n"))
        if prefix == b"$":
            length = int(stream.readline().rstrip(b"\r\n"))
            if length == -1:
                return None
            payload = stream.read(length)
            stream.read(2)
            return payload.decode("utf-8")
        if prefix == b"*":
            length = int(stream.readline().rstrip(b"\r\n"))
            if length == -1:
                return None
            return [self._read_response(stream) for _ in range(length)]
        if prefix == b"":
            raise RedisProtocolError("Redis connection closed before response")
        raise RedisProtocolError(f"Unsupported Redis response prefix: {prefix!r}")


class MinimalRedisPipeline:
    def __init__(self, client: MinimalRedisClient) -> None:
        self.client = client
        self.commands: list[tuple[Any, ...]] = []

    def execute_command(self, *parts: Any) -> "MinimalRedisPipeline":
        self.commands.append(parts)
        return self

    def delete(self, *keys: str) -> "MinimalRedisPipeline":
        if keys:
            self.commands.append(("DEL", *keys))
        return self

    def hset(
        self,
        name: str,
        key: str | None = None,
        value: Any | None = None,
        mapping: dict[str, Any] | None = None,
    ) -> "MinimalRedisPipeline":
        if mapping is not None:
            # Redis 3 on Windows does not support multi-field HSET, so keep the
            # fallback client compatible by issuing HMSET for mapping writes.
            self.commands.append(("HMSET", name, *_flatten_hash(mapping)))
        elif key is not None:
            self.commands.append(("HSET", name, key, value))
        return self

    def rpush(self, name: str, *values: Any) -> "MinimalRedisPipeline":
        self.commands.append(("RPUSH", name, *values))
        return self

    def sadd(self, name: str, *values: Any) -> "MinimalRedisPipeline":
        self.commands.append(("SADD", name, *values))
        return self

    def zadd(self, name: str, mapping: dict[str, float]) -> "MinimalRedisPipeline":
        parts: list[Any] = ["ZADD", name]
        for member, score in mapping.items():
            parts.extend([score, member])
        self.commands.append(tuple(parts))
        return self

    def zrem(self, name: str, *values: Any) -> "MinimalRedisPipeline":
        if values:
            self.commands.append(("ZREM", name, *values))
        return self

    def xadd(
        self,
        name: str,
        fields: dict[str, Any],
        *,
        maxlen: int | None = None,
        approximate: bool = True,
    ) -> "MinimalRedisPipeline":
        parts: list[Any] = ["XADD", name]
        if maxlen is not None:
            parts.extend(["MAXLEN"])
            if approximate:
                parts.append("~")
            parts.append(maxlen)
        parts.append("*")
        parts.extend(_flatten_hash(fields))
        self.commands.append(tuple(parts))
        return self

    def ltrim(self, name: str, start: int, stop: int) -> "MinimalRedisPipeline":
        self.commands.append(("LTRIM", name, start, stop))
        return self

    def expire(self, name: str, time_seconds: int) -> "MinimalRedisPipeline":
        self.commands.append(("EXPIRE", name, time_seconds))
        return self

    def __getattr__(self, name: str) -> Any:
        command = name.upper()

        def call(*parts: Any) -> "MinimalRedisPipeline":
            self.commands.append((command, *parts))
            return self

        return call

    def execute(self) -> list[Any]:
        with self.client._connect() as connection:
            stream = connection.makefile("rb")
            self.client._write_command(connection, ("MULTI",))
            self.client._read_response(stream)
            for command in self.commands:
                self.client._write_command(connection, command)
                self.client._read_response(stream)
            self.client._write_command(connection, ("EXEC",))
            return list(self.client._read_response(stream) or [])


def _build_redis_client(redis_url: str) -> Any:
    try:
        import redis  # type: ignore
    except Exception:
        return MinimalRedisClient(redis_url)
    return redis.Redis.from_url(redis_url, decode_responses=True)


def _redis_json_load(value: Any, default: Any) -> Any:
    if isinstance(value, bytes):
        value = value.decode("utf-8")
    return _json_load_or_default(value, default)


def _redis_bool(value: Any) -> bool:
    return str(value).lower() in {"1", "true", "yes"}


def _redis_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        return default


def _redis_float(value: Any, default: float | None = None) -> float | None:
    if value in (None, ""):
        return default
    try:
        return float(value)
    except Exception:
        return default


def _score_from_task(task: dict[str, Any]) -> float:
    raw = str(task.get("created_at") or "")
    try:
        from datetime import datetime

        normalized = raw.replace("Z", "+00:00")
        return datetime.fromisoformat(normalized).timestamp()
    except Exception:
        return time.time()


def _task_ttl_seconds(task: dict[str, Any]) -> int:
    status = str(task.get("task_result_status") or task.get("status") or "")
    legacy_status = str(task.get("status") or "")
    if legacy_status in {"queued", "running", "retrying"} or status in {"queued", "running", "retrying", ""}:
        return RUNNING_TASK_TTL_SECONDS
    if status in {"success_target_reached", "success_available_exhausted", "no_product_reviews"}:
        return SUCCESS_TASK_TTL_SECONDS
    if status in {"partial_blocked", "failed"}:
        return FAILED_TASK_TTL_SECONDS
    if legacy_status in {"success", "no_reviews"}:
        return SUCCESS_TASK_TTL_SECONDS
    return FAILED_TASK_TTL_SECONDS


def _flatten_hash(value: dict[str, Any]) -> list[Any]:
    flattened: list[Any] = []
    for key, item in value.items():
        if item is None:
            continue
        flattened.extend([key, _redis_hash_value(item)])
    return flattened


def _redis_hash_value(value: Any) -> Any:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return value


HTML_TAG_RE = re.compile(r"<[^>]+>")
WHITESPACE_RE = re.compile(r"\s+")
CONTENT_PREFIX_RE = re.compile(r"^(review|comment|content|text)\s*:\s*", re.IGNORECASE)


def _review_text(value: Any) -> str:
    if value in (None, ""):
        return ""
    text = unescape(str(value))
    text = HTML_TAG_RE.sub(" ", text)
    text = CONTENT_PREFIX_RE.sub("", text.strip())
    return WHITESPACE_RE.sub(" ", text).strip()


def _normalized_content(value: Any) -> str:
    return _review_text(value).casefold()


def _coerce_optional_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except Exception:
        return None


def _coerce_optional_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(value)
    except Exception:
        return None


def _coerce_optional_bool(value: Any) -> bool | None:
    if value in (None, ""):
        return None
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y", "verified"}:
        return True
    if text in {"0", "false", "no", "n", "unverified"}:
        return False
    return None


def _source_hash(review: dict[str, Any]) -> str:
    basis = {
        "source_url": review.get("source_url") or "",
        "source_api": review.get("source_api") or "",
        "source_dom": review.get("source_dom") or "",
        "source_page": review.get("source_page") or "",
    }
    encoded = json.dumps(basis, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _review_fingerprint(review: dict[str, Any]) -> str:
    dedupe_key = review.get("dedupe_key")
    if dedupe_key not in (None, ""):
        return str(dedupe_key)
    review_id = review.get("review_id") or review.get("raw_review_id")
    if review_id not in (None, ""):
        return "id:" + str(review_id)
    normalized_content = review.get("normalized_content") or _normalized_content(review.get("content") or review.get("text"))
    basis = {
        "product_url": review.get("product_url") or review.get("source_url") or "",
        "author": review.get("author") or "",
        "date": review.get("date_normalized") or review.get("date") or "",
        "rating": review.get("rating"),
        "content": normalized_content,
    }
    if review.get("is_rating_only") and not normalized_content:
        basis["source_hash"] = _source_hash(review)
    encoded = json.dumps(basis, ensure_ascii=False, sort_keys=True)
    return "hash:" + hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _normalize_review_for_storage(review: dict[str, Any]) -> dict[str, Any]:
    content = _review_text(review.get("content") or review.get("text"))
    normalized_content = review.get("normalized_content") or _normalized_content(content)
    media_urls = review.get("media_urls") or []
    if isinstance(media_urls, str):
        media_urls = [media_urls]
    if not isinstance(media_urls, list):
        media_urls = []
    clean_media_urls = [str(item).strip() for item in media_urls if item not in (None, "")]
    verified_purchase = review.get("verified_purchase")
    if verified_purchase is None:
        verified_purchase = _coerce_optional_bool(review.get("verified"))
    rating = _coerce_optional_float(review.get("rating"))
    return {
        "review_id": review.get("review_id"),
        "raw_review_id": review.get("raw_review_id"),
        "author": str(review.get("author") or "").strip(),
        "date": str(review.get("date") or ""),
        "date_raw": review.get("date_raw"),
        "date_normalized": review.get("date_normalized"),
        "rating": rating,
        "title": _review_text(review.get("title")),
        "content": content,
        "normalized_content": normalized_content,
        "is_rating_only": bool(review.get("is_rating_only")),
        "is_product_review": bool(review.get("is_product_review", True)),
        "verified": review.get("verified"),
        "verified_purchase": verified_purchase,
        "helpful_count": _coerce_optional_int(review.get("helpful_count")),
        "variant": review.get("variant"),
        "media_urls": clean_media_urls,
        "media_count": _coerce_optional_int(review.get("media_count")) or len(clean_media_urls),
        "source": review.get("source"),
        "source_url": review.get("source_url"),
        "source_page": review.get("source_page"),
        "source_api": review.get("source_api"),
        "source_dom": review.get("source_dom"),
        "product_url": review.get("product_url") or review.get("source_url"),
        "dedupe_key": review.get("dedupe_key"),
    }


class RedisTaskRepository:
    def __init__(
        self,
        redis_url: str,
        *,
        max_review_page_size: int = MAX_REVIEW_PAGE_SIZE,
        max_event_stream_length: int = MAX_EVENT_STREAM_LENGTH,
    ) -> None:
        self.redis_url = redis_url
        self.client = _build_redis_client(redis_url)
        self.max_review_page_size = max_review_page_size
        self.max_event_stream_length = max_event_stream_length

    def persist_task_shell(self, task: dict[str, Any], events: list[dict[str, Any]]) -> None:
        self.persist_task_bundle(task, events)

    def persist_task_bundle(self, task: dict[str, Any], events: list[dict[str, Any]]) -> None:
        task_id = str(task["task_id"])
        task_key = self._task_key(task_id)
        product_key = self._product_key(task_id)
        evidence_key = self._evidence_key(task_id)
        failure_key = self._failure_key(task_id)
        reviews_key = self._reviews_key(task_id)
        dedupe_key = self._dedupe_key(task_id)
        events_key = self._events_key(task_id)
        score = _score_from_task(task)
        reviews, duplicate_reviews_removed = self._dedupe_reviews(list(task.get("reviews") or task.get("comments") or task.get("comments_preview") or []))
        task_hash = self._task_hash(
            task,
            captured_count=len(reviews),
            deduped_count=len(reviews),
            duplicate_reviews_removed=duplicate_reviews_removed,
        )
        product_hash = self._json_hash(task.get("product") or {})
        evidence_hash = self._json_hash(task.get("product_evidence") or {})
        failure_hash = self._json_hash(task.get("failure_record") or {})
        ttl_seconds = _task_ttl_seconds(task)

        try:
            pipe = self.client.pipeline()
            for key in [task_key, product_key, evidence_key, failure_key, reviews_key, dedupe_key, events_key]:
                pipe.delete(key)
            self._pipeline_hset(pipe, task_key, task_hash)
            if product_hash:
                self._pipeline_hset(pipe, product_key, product_hash)
            if evidence_hash:
                self._pipeline_hset(pipe, evidence_key, evidence_hash)
            if failure_hash:
                self._pipeline_hset(pipe, failure_key, failure_hash)
            for review in reviews:
                pipe.rpush(reviews_key, json.dumps(review, ensure_ascii=False))
                pipe.sadd(dedupe_key, _review_fingerprint(review))
            event_payloads = [json.dumps(self._event_hash(event), ensure_ascii=False) for event in events[-self.max_event_stream_length :]]
            for event_payload in event_payloads:
                pipe.rpush(events_key, event_payload)
            if event_payloads:
                pipe.ltrim(events_key, -self.max_event_stream_length, -1)
            pipe.zadd("recent:tasks", {task_id: score})
            pipe.zadd(f"site:{task['site_id']}:tasks", {task_id: score})
            for status in TASK_RESULT_STATUSES:
                pipe.zrem(f"status:{status}:tasks", task_id)
            pipe.zadd(f"status:{task_hash['task_result_status']}:tasks", {task_id: score})
            for key in [task_key, product_key, evidence_key, failure_key, reviews_key, dedupe_key, events_key]:
                pipe.expire(key, ttl_seconds)
            pipe.execute()
        except Exception as exc:
            log_event(
                LOGGER,
                logging.ERROR,
                "redis_failure",
                f"redis_failure operation=persist_task_bundle task_id={task_id} error={exc}",
                operation="persist_task_bundle",
                task_id=task_id,
                site_id=str(task.get("site_id") or ""),
                provider_mode=str(task.get("provider_mode") or ""),
                error_type=type(exc).__name__,
                error_message=str(exc),
            )
            raise

    def _pipeline_hset(self, pipe: Any, key: str, mapping: dict[str, Any]) -> None:
        if not mapping:
            return
        flattened = _flatten_hash(mapping)
        if not flattened:
            return
        if len(flattened) == 2:
            pipe.execute_command("HSET", key, flattened[0], flattened[1])
            return
        pipe.execute_command("HMSET", key, *flattened)

    def _dedupe_reviews(self, reviews: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
        seen: set[str] = set()
        unique: list[dict[str, Any]] = []
        duplicate_reviews_removed = 0
        for item in reviews:
            normalized = _normalize_review_for_storage(item)
            fingerprint = _review_fingerprint(normalized)
            if fingerprint in seen:
                duplicate_reviews_removed += 1
                continue
            seen.add(fingerprint)
            unique.append(normalized)
        return unique, duplicate_reviews_removed

    def _task_hash(
        self,
        task: dict[str, Any],
        *,
        captured_count: int,
        deduped_count: int,
        duplicate_reviews_removed: int,
    ) -> dict[str, Any]:
        request = task.get("request") or {}
        review_completeness = dict(task.get("review_completeness") or task.get("completeness") or {})
        review_completeness["captured_count"] = captured_count
        review_completeness["captured_reviews"] = captured_count
        review_completeness["deduped_count"] = deduped_count
        review_completeness["deduped_reviews"] = deduped_count
        review_completeness["duplicate_reviews_removed"] = duplicate_reviews_removed
        request_fulfillment = dict(task.get("request_fulfillment") or {})
        request_fulfillment["captured_count"] = captured_count
        request_fulfillment["task_result_status"] = task.get("task_result_status") or request_fulfillment.get("task_result_status")
        provider_details = task.get("provider_details") or {}
        strategy = dict(task.get("strategy") or {})
        if not strategy:
            strategy = {
                "strategy_level": request.get("strategy_level") or "auto",
                "strategy_used": task.get("strategy_used") or provider_details.get("strategy_used") or None,
                "provider_mode": task.get("provider_mode") or "unknown",
                "crawl_target": request.get("crawl_target") or "product_and_reviews",
                "review_mode": request.get("review_mode") or "",
                "target_acceptance": request.get("target_acceptance") or "available_exhausted",
            }
        task_hash: dict[str, Any] = {
            "task_id": task["task_id"],
            "site_id": task["site_id"],
            "url": task["url"],
            "domain": task["domain"],
            "status": task["status"],
            "collection_mode": task["collection_mode"],
            "max_reviews": int(task["max_reviews"]),
            "pagination_mode": task["pagination_mode"],
            "render_mode": task["render_mode"],
            "debug_level": task["debug_level"],
            "time_range_label": task.get("time_range_label") or "",
            "created_at": task["created_at"],
            "primary_failure_type": task.get("primary_failure_type") or "",
            "primary_failed_node_id": task.get("primary_failed_node_id") or "",
            "provider_mode": task.get("provider_mode") or "unknown",
            "config_hash": task.get("config_hash") or "",
            "task_result_status": task.get("task_result_status") or request_fulfillment.get("task_result_status") or task.get("status"),
            "strategy_level": strategy.get("strategy_level") or "auto",
            "strategy_used": strategy.get("strategy_used") or "",
            "strategy_json": _json_dump_limited(strategy, byte_limit=2_000),
            "review_mode": request.get("review_mode") or "",
            "review_limit": request.get("review_limit") or "",
            "review_since": request.get("review_since") or "",
            "review_until": request.get("review_until") or "",
            "captured_count": captured_count,
            "deduped_count": deduped_count,
            "duplicate_reviews_removed": duplicate_reviews_removed,
            "target_reached": bool(review_completeness.get("target_reached")),
            "request_json": _json_dump_limited(request, byte_limit=4_000),
            "provider_details_json": _json_dump_limited(provider_details, byte_limit=4_000),
            "history_json": _json_dump_limited(task.get("history") or {}, byte_limit=3_000),
            "discovery_json": _json_dump_limited(task.get("discovery") or {}, byte_limit=6_000),
            "completeness_json": _json_dump_important(review_completeness, byte_limit=16_000),
            "review_completeness_json": _json_dump_important(review_completeness, byte_limit=16_000),
            "request_fulfillment_json": _json_dump_limited(request_fulfillment, byte_limit=3_000),
            "raw_errors_json": _json_dump_limited(task.get("raw_errors") or {}, byte_limit=4_000),
            "nodes_json": _json_dump_limited(task.get("nodes") or [], byte_limit=12_000),
        }
        return {key: _redis_hash_value(value) for key, value in task_hash.items() if value is not None}

    def _json_hash(self, value: dict[str, Any]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, item in value.items():
            if item is None:
                continue
            if isinstance(item, (dict, list)):
                result[str(key)] = json.dumps(item, ensure_ascii=False)
            elif isinstance(item, bool):
                result[str(key)] = "true" if item else "false"
            else:
                result[str(key)] = item
        return result

    def _event_hash(self, event: dict[str, Any]) -> dict[str, Any]:
        return {
            key: _redis_hash_value(value)
            for key, value in event.items()
            if value is not None
        }

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        raw = self.client.hgetall(self._task_key(task_id))
        if not raw:
            return None
        product = self.get_product(task_id) or {}
        evidence = self.get_evidence(task_id) or {}
        failure_record = self.get_failure(task_id) or {}
        reviews_page = self.get_reviews(task_id, cursor=0, limit=self.max_review_page_size)
        request = _redis_json_load(raw.get("request_json"), {})
        provider_details = _redis_json_load(raw.get("provider_details_json"), {})
        discovery = _redis_json_load(raw.get("discovery_json"), {})
        strategy = _redis_json_load(raw.get("strategy_json"), {})
        primary_failure_type = raw.get("primary_failure_type") or None
        captured_count = _redis_int(raw.get("captured_count"))
        display_status = _display_task_status(
            raw.get("status"),
            task_result_status=raw.get("task_result_status"),
            primary_failure_type=primary_failure_type,
            captured_count=captured_count,
        )
        if not strategy:
            strategy = {
                "strategy_level": raw.get("strategy_level") or request.get("strategy_level") or "auto",
                "strategy_used": raw.get("strategy_used") or None,
                "provider_mode": raw.get("provider_mode") or "unknown",
                "crawl_target": request.get("crawl_target") or "product_and_reviews",
                "review_mode": raw.get("review_mode") or request.get("review_mode") or "",
                "target_acceptance": request.get("target_acceptance") or "available_exhausted",
            }
        task = {
            "task_id": raw.get("task_id"),
            "site_id": raw.get("site_id"),
            "url": raw.get("url"),
            "domain": raw.get("domain"),
            "status": display_status,
            "collection_mode": raw.get("collection_mode"),
            "max_reviews": _redis_int(raw.get("max_reviews")),
            "pagination_mode": raw.get("pagination_mode"),
            "render_mode": raw.get("render_mode"),
            "debug_level": raw.get("debug_level"),
            "time_range_label": raw.get("time_range_label"),
            "created_at": raw.get("created_at"),
            "primary_failure_type": primary_failure_type,
            "primary_failed_node_id": raw.get("primary_failed_node_id") or None,
            "provider_mode": raw.get("provider_mode"),
            "config_hash": raw.get("config_hash") or None,
            "request": request,
            "task_result_status": raw.get("task_result_status"),
            "strategy": strategy,
            "strategy_used": raw.get("strategy_used") or None,
            "review_system": (discovery or {}).get("review_system"),
            "product": product,
            "product_evidence": evidence,
            "request_fulfillment": _redis_json_load(raw.get("request_fulfillment_json"), {}),
            "raw_errors": _redis_json_load(raw.get("raw_errors_json"), {}),
            "failure_record": failure_record,
            "provider_details": provider_details,
            "history": _redis_json_load(raw.get("history_json"), {}),
            "discovery": discovery,
            "completeness": _redis_json_load(raw.get("completeness_json"), {}),
            "review_completeness": _redis_json_load(raw.get("review_completeness_json"), {}),
            "nodes": _redis_json_load(raw.get("nodes_json"), []),
            "reviews": reviews_page["reviews"],
            "comments": reviews_page["reviews"],
            "comments_preview": reviews_page["reviews"],
        }
        task["review_completeness"]["captured_count"] = captured_count
        task["review_completeness"]["captured_reviews"] = captured_count
        task["review_completeness"]["deduped_count"] = _redis_int(raw.get("deduped_count"))
        task["review_completeness"]["deduped_reviews"] = _redis_int(raw.get("deduped_count"))
        task["review_completeness"]["duplicate_reviews_removed"] = _redis_int(raw.get("duplicate_reviews_removed"))
        task["request_fulfillment"]["captured_count"] = _redis_int(raw.get("captured_count"))
        task["request_fulfillment"]["task_result_status"] = task["task_result_status"]
        return task

    def get_product(self, task_id: str) -> dict[str, Any] | None:
        raw = self.client.hgetall(self._product_key(task_id))
        if not raw:
            return None
        product = self._expand_json_hash(raw)
        for field in ["price", "original_price", "discount", "rating"]:
            if field in product:
                product[field] = _redis_float(product.get(field))
        if "review_count" in product:
            product["review_count"] = _redis_int(product.get("review_count"))
        return product

    def get_evidence(self, task_id: str) -> dict[str, Any] | None:
        raw = self.client.hgetall(self._evidence_key(task_id))
        if not raw:
            return None
        evidence = self._expand_json_hash(raw)
        if "confidence" in evidence:
            evidence["confidence"] = _redis_float(evidence.get("confidence"))
        return evidence

    def get_failure(self, task_id: str) -> dict[str, Any] | None:
        raw = self.client.hgetall(self._failure_key(task_id))
        return self._expand_json_hash(raw) if raw else None

    def get_events(self, task_id: str, *, limit: int | None = None) -> list[dict[str, Any]] | None:
        try:
            rows = self.client.xrange(self._events_key(task_id), count=limit)
        except Exception as exc:
            message = str(exc).lower()
            if "unknown command" in message and "xrange" in message:
                raw_items = self.client.lrange(self._events_key(task_id), 0, -1)
                if limit is not None:
                    raw_items = raw_items[:limit]
                rows = [(f"{index}-0", _redis_json_load(item, {})) for index, item in enumerate(raw_items)]
            else:
                raise
        if not rows:
            return None
        events: list[dict[str, Any]] = []
        for row in rows:
            fields = row[1] if isinstance(row, (list, tuple)) and len(row) == 2 else {}
            events.append(self._expand_json_hash(dict(fields)))
        return events

    def get_reviews(self, task_id: str, *, cursor: int = 0, limit: int = 20) -> dict[str, Any]:
        safe_limit = max(1, min(int(limit), self.max_review_page_size))
        start = max(0, int(cursor))
        stop = start + safe_limit - 1
        raw_items = self.client.lrange(self._reviews_key(task_id), start, stop)
        total = self.client.llen(self._reviews_key(task_id))
        reviews = [_redis_json_load(item, {}) for item in raw_items]
        next_cursor = stop + 1 if stop + 1 < total else None
        return {
            "reviews": reviews,
            "cursor": start,
            "limit": safe_limit,
            "next_cursor": next_cursor,
            "total": total,
        }

    def list_tasks(
        self,
        *,
        limit: int = 20,
        site_id: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        if site_id:
            key = f"site:{site_id}:tasks"
        elif status:
            key = f"status:{status}:tasks"
        else:
            key = "recent:tasks"
        raw_ids = self.client.execute_command("ZREVRANGE", key, 0, max(int(limit) - 1, 0))
        tasks: list[dict[str, Any]] = []
        for task_id in raw_ids or []:
            task = self.get_task(str(task_id))
            if task:
                tasks.append(task)
        return tasks

    def get_sites(self) -> list[dict[str, Any]]:
        tasks = self.list_tasks(limit=200)
        by_site: dict[str, list[dict[str, Any]]] = {}
        for task in tasks:
            by_site.setdefault(str(task.get("site_id") or "unknown-site"), []).append(task)
        return [self._site_summary(site_id, site_tasks) for site_id, site_tasks in sorted(by_site.items())]

    def get_site(self, site_id: str, *, task_limit: int = 10) -> dict[str, Any] | None:
        recent_tasks = self.list_tasks(site_id=site_id, limit=task_limit)
        if not recent_tasks:
            return None
        summary = self._site_summary(site_id, recent_tasks)
        latest_task = recent_tasks[0]
        review_systems = sorted(
            {
                str((task.get("discovery") or {}).get("review_system"))
                for task in recent_tasks
                if (task.get("discovery") or {}).get("review_system")
            }
        )
        access_modes = sorted(
            {
                str((task.get("discovery") or {}).get("review_access_path_label"))
                for task in recent_tasks
                if (task.get("discovery") or {}).get("review_access_path_label")
            }
        )
        return {
            **summary,
            "latest_task_id": latest_task.get("task_id"),
            "latest_review_system": (latest_task.get("discovery") or {}).get("review_system"),
            "latest_access_path_label": (latest_task.get("discovery") or {}).get("review_access_path_label"),
            "latest_failure_type": latest_task.get("primary_failure_type"),
            "last_updated_at": latest_task.get("created_at"),
            "review_systems": review_systems,
            "access_modes": access_modes,
            "latest_task": latest_task,
            "recent_tasks": recent_tasks,
        }

    def find_history(self, *, site_id: str, config_hash: str, limit: int = 5) -> dict[str, Any]:
        site_tasks = self.list_tasks(site_id=site_id, limit=limit)
        matched = [task for task in self.list_tasks(limit=50) if task.get("config_hash") == config_hash][:limit]
        return {
            "matched_config_runs": len(matched),
            "same_site_recent_runs": len(site_tasks),
            "last_same_config_task": self._history_item(matched[0]) if matched else None,
            "recent_failures": [self._history_item(task) for task in site_tasks if task.get("status") == "failed"][:3],
            "cache_reused": False,
        }

    def find_latest_task_for_url(self, url: str) -> dict[str, Any] | None:
        normalized = (url or "").strip().rstrip("/")
        if not normalized:
            return None
        for task in self.list_tasks(limit=50):
            if str(task.get("url") or "").rstrip("/") == normalized:
                return task
        return None

    def count_tasks(self) -> int:
        return len(self.client.execute_command("ZREVRANGE", "recent:tasks", 0, -1) or [])

    def next_task_number(self) -> int:
        max_seen = 0
        for task_id in self.client.execute_command("ZREVRANGE", "recent:tasks", 0, -1) or []:
            if str(task_id).startswith("task-"):
                try:
                    max_seen = max(max_seen, int(str(task_id)[5:]))
                except Exception:
                    continue
        return max_seen + 1

    def _history_item(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "task_id": task.get("task_id"),
            "status": task.get("status"),
            "created_at": task.get("created_at"),
            "primary_failure_type": task.get("primary_failure_type"),
        }

    def _site_summary(self, site_id: str, tasks: list[dict[str, Any]]) -> dict[str, Any]:
        latest = tasks[0]
        task_counts: dict[str, int] = {}
        failure_types: dict[str, int] = {}
        for task in tasks:
            status = _normalize_task_status(str(task.get("status") or "failed"))
            task_counts[status] = task_counts.get(status, 0) + 1
            failure_type = task.get("primary_failure_type")
            if failure_type:
                failure_types[str(failure_type)] = failure_types.get(str(failure_type), 0) + 1
        return {
            "site_id": site_id,
            "domain": latest.get("domain") or site_id.replace("-", "."),
            "latest_status": _normalize_task_status(str(latest.get("status") or "failed")),
            "task_counts": task_counts,
            "failure_types": failure_types,
            "note": self._site_note(latest),
        }

    def _site_note(self, task: dict[str, Any]) -> str:
        if task.get("status") == "failed":
            return f"最近失败在 {task.get('primary_failed_node_id') or 'unknown'}，主类型 {task.get('primary_failure_type') or 'UNKNOWN'}。"
        if task.get("status") == "no_reviews":
            return "最近任务确认当前商品页没有可提取评论。"
        completeness = task.get("review_completeness") or task.get("completeness") or {}
        discovery = task.get("discovery") or {}
        captured = completeness.get("captured_count") or completeness.get("captured_reviews") or 0
        target = completeness.get("target_count") or completeness.get("target_reviews") or task.get("max_reviews") or 0
        review_system = discovery.get("review_system") or "unknown"
        return f"最近任务已返回 {captured} 条评论（用户目标 {target} 条），评论链路识别为 {review_system}。"

    def _expand_json_hash(self, raw: dict[str, Any]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in raw.items():
            if isinstance(value, bytes):
                value = value.decode("utf-8")
            if isinstance(value, str) and value[:1] in {"{", "[", "\""}:
                result[str(key)] = _json_load_or_default(value, value)
            elif value in {"True", "False", "true", "false"}:
                result[str(key)] = _redis_bool(value)
            else:
                result[str(key)] = value
        return result

    def _task_key(self, task_id: str) -> str:
        return f"task:{task_id}"

    def _product_key(self, task_id: str) -> str:
        return f"task:{task_id}:product"

    def _evidence_key(self, task_id: str) -> str:
        return f"task:{task_id}:evidence"

    def _failure_key(self, task_id: str) -> str:
        return f"task:{task_id}:failure"

    def _reviews_key(self, task_id: str) -> str:
        return f"task:{task_id}:reviews"

    def _dedupe_key(self, task_id: str) -> str:
        return f"task:{task_id}:review_dedupe"

    def _events_key(self, task_id: str) -> str:
        return f"task:{task_id}:events"
