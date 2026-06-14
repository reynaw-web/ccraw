from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
import os
import re


PROJECT_ROOT = Path(__file__).resolve().parents[1]
TESTSET_DOCS_DIR = PROJECT_ROOT / "docs" / "testsets"
ACTIVE_TESTSET_PATH = TESTSET_DOCS_DIR / "active-testset-derived.md"
BOUNDARY_TESTSET_PATH = TESTSET_DOCS_DIR / "no-product-review-boundaries.md"
HARD_SITE_ROLLOUT_PATH = TESTSET_DOCS_DIR / "hard-site-rollout.md"
ACTIVE_TESTSET_ENV = "REVIEW_CRAWLER_ACTIVE_TESTSET_PATH"
ARCHIVE_VALIDATED_TESTSET_ENV = "REVIEW_CRAWLER_ARCHIVE_VALIDATED_TESTSET_PATH"


class TestsetConfigurationError(RuntimeError):
    def __init__(self, *, env_var: str, path: Path, message: str) -> None:
        self.env_var = env_var
        self.path = path
        super().__init__(message)


@dataclass(frozen=True)
class TestsetRow:
    row_id: str
    site_id: str
    brand: str
    category: str
    url: str
    domain: str
    estimated_review_count: int | None
    source_status: str
    notes: str


def _parse_int(value: str | None) -> int | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return int(float(text))
    except ValueError:
        return None


def _domain_from_url(url: str) -> str:
    return urlparse(url).netloc.lower()


def _is_separator_row(cells: list[str]) -> bool:
    if not cells:
        return False
    return all(re.fullmatch(r"[:\- ]+", cell or "") is not None for cell in cells)


def _iter_markdown_table_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    headers: list[str] | None = None
    rows: list[dict[str, str]] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line.startswith("|") or line.count("|") < 2:
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if _is_separator_row(cells):
            continue
        if headers is None:
            headers = cells
            continue
        if len(cells) != len(headers):
            continue
        rows.append({header: cells[index] for index, header in enumerate(headers)})
    return rows


def _configured_path(env_var: str, default_path: Path) -> Path:
    configured = os.environ.get(env_var, "").strip()
    if configured:
        return Path(configured).expanduser()
    return default_path


def active_testset_path() -> Path:
    return _configured_path(ACTIVE_TESTSET_ENV, ACTIVE_TESTSET_PATH)


def archive_validated_testset_path() -> Path:
    return _configured_path(ARCHIVE_VALIDATED_TESTSET_ENV, HARD_SITE_ROLLOUT_PATH)


def _empty_active_testset_payload(path: Path, message: str) -> dict[str, Any]:
    return {
        "testset_id": "rich_reviews_90_seed",
        "status": "configuration_error",
        "source_file": str(path),
        "archive_validated_site_count": None,
        "error": {
            "type": "ACTIVE_TESTSET_CONFIG_ERROR",
            "message": message,
            "env_var": ACTIVE_TESTSET_ENV,
            "path": str(path),
        },
        "summary": {
            "total_urls": 0,
            "total_sites": 0,
            "ran_urls": 0,
            "success_urls": 0,
            "partial_success_urls": 0,
            "failed_urls": 0,
            "no_review_urls": 0,
            "unrun_urls": 0,
            "success_sites": 0,
            "usable_sites": 0,
        },
        "site_rollup": [],
        "items": [],
    }


def _load_markdown_testset(path: Path) -> list[TestsetRow]:
    rows: list[TestsetRow] = []
    for index, item in enumerate(_iter_markdown_table_rows(path), start=1):
        url = str(item.get("url") or "").strip()
        site_id = str(item.get("site_id") or "").strip()
        if not url or not site_id:
            continue
        rows.append(
            TestsetRow(
                row_id=str(item.get("row_id") or f"{site_id}:{index}").strip(),
                site_id=site_id,
                brand=str(item.get("brand") or "").strip(),
                category=str(item.get("category") or "").strip(),
                url=url,
                domain=str(item.get("domain") or _domain_from_url(url)).strip(),
                estimated_review_count=_parse_int(item.get("estimated_review_count")),
                source_status=str(item.get("source_status") or "").strip(),
                notes=str(item.get("notes") or "").strip(),
            )
        )
    return rows


def load_active_testset() -> list[TestsetRow]:
    return _load_markdown_testset(active_testset_path())


def _latest_task_summary(repository: Any, row: TestsetRow) -> dict[str, Any] | None:
    task = repository.find_latest_task_for_url(row.url)
    return _task_summary(task)


def _task_summary(task: dict[str, Any] | None) -> dict[str, Any] | None:
    if not task:
        return None
    return {
        "task_id": task["task_id"],
        "status": task["status"],
        "primary_failure_type": task.get("primary_failure_type"),
        "primary_failed_node_id": task.get("primary_failed_node_id"),
        "captured_reviews": (task.get("completeness") or {}).get("captured_reviews"),
        "target_reviews": (task.get("completeness") or {}).get("target_reviews"),
        "target_reached": (task.get("completeness") or {}).get("target_reached"),
        "review_system": (task.get("discovery") or {}).get("review_system"),
        "created_at": task.get("created_at"),
    }


def _normalize_lookup_url(url: str) -> str:
    return (url or "").strip().rstrip("/")


def _latest_tasks_by_url(repository: Any, rows: list[TestsetRow]) -> dict[str, dict[str, Any]]:
    if not hasattr(repository, "list_tasks"):
        return {}
    limit = max(200, min(1000, len(rows) * 5))
    tasks = repository.list_tasks(limit=limit)
    lookup_urls = {_normalize_lookup_url(row.url) for row in rows}
    latest_by_url: dict[str, dict[str, Any]] = {}
    for task in tasks:
        normalized_url = _normalize_lookup_url(str(task.get("url") or ""))
        if normalized_url in lookup_urls and normalized_url not in latest_by_url:
            latest_by_url[normalized_url] = task
    return latest_by_url


def _latest_task_for_row(
    repository: Any,
    row: TestsetRow,
    latest_by_url: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    normalized_url = _normalize_lookup_url(row.url)
    if normalized_url in latest_by_url:
        return latest_by_url[normalized_url]
    if hasattr(repository, "list_tasks"):
        return None
    return repository.find_latest_task_for_url(row.url)


def build_active_testset_payload(repository: Any) -> dict[str, Any]:
    source_path = active_testset_path()
    if not source_path.exists():
        return _empty_active_testset_payload(
            source_path,
            f"active testset file not found: {source_path}. Set {ACTIVE_TESTSET_ENV} to a valid markdown testset file.",
        )

    rows = _load_markdown_testset(source_path)
    sites = sorted({row.site_id for row in rows})
    archive_site_count = None
    archive_path = archive_validated_testset_path()
    if archive_path.exists():
        archive_site_count = len({row.site_id for row in _load_markdown_testset(archive_path)})

    latest_by_url = _latest_tasks_by_url(repository, rows)
    items: list[dict[str, Any]] = []
    site_rollup: dict[str, dict[str, Any]] = {}
    for row in rows:
        latest_task = _task_summary(_latest_task_for_row(repository, row, latest_by_url))
        run_status = "unrun"
        if latest_task:
            run_status = latest_task["status"]
        items.append(
            {
                "row_id": row.row_id,
                "site_id": row.site_id,
                "brand": row.brand,
                "category": row.category,
                "url": row.url,
                "domain": row.domain,
                "estimated_review_count": row.estimated_review_count,
                "source_status": row.source_status,
                "notes": row.notes,
                "run_status": run_status,
                "latest_task": latest_task,
            }
        )
        site = site_rollup.setdefault(
            row.site_id,
            {
                "site_id": row.site_id,
                "brand": row.brand,
                "category": row.category,
                "total_urls": 0,
                "success_urls": 0,
                "partial_success_urls": 0,
                "failed_urls": 0,
                "no_review_urls": 0,
                "unrun_urls": 0,
                "latest_failure_type": None,
            },
        )
        site["total_urls"] += 1
        if run_status == "success":
            site["success_urls"] += 1
        elif run_status == "partial_success":
            site["partial_success_urls"] += 1
        elif run_status == "no_reviews":
            site["no_review_urls"] += 1
        elif run_status == "unrun":
            site["unrun_urls"] += 1
        else:
            site["failed_urls"] += 1
            site["latest_failure_type"] = (latest_task or {}).get("primary_failure_type")

    ran_items = [item for item in items if item["run_status"] != "unrun"]
    success_items = [item for item in items if item["run_status"] == "success"]
    partial_success_items = [item for item in items if item["run_status"] == "partial_success"]
    failed_items = [item for item in items if item["run_status"] == "failed"]
    no_review_items = [item for item in items if item["run_status"] == "no_reviews"]
    unrun_items = [item for item in items if item["run_status"] == "unrun"]
    success_sites = {
        item["site_id"]
        for item in items
        if item["run_status"] == "success"
    }
    usable_sites = {
        item["site_id"]
        for item in items
        if item["run_status"] in {"success", "partial_success"}
    }

    return {
        "testset_id": "rich_reviews_90_seed",
        "status": "ok",
        "source_file": str(source_path),
        "archive_validated_site_count": archive_site_count,
        "summary": {
            "total_urls": len(items),
            "total_sites": len(sites),
            "ran_urls": len(ran_items),
            "success_urls": len(success_items),
            "partial_success_urls": len(partial_success_items),
            "failed_urls": len(failed_items),
            "no_review_urls": len(no_review_items),
            "unrun_urls": len(unrun_items),
            "success_sites": len(success_sites),
            "usable_sites": len(usable_sites),
        },
        "site_rollup": sorted(site_rollup.values(), key=lambda item: item["site_id"]),
        "items": items,
    }


def next_unrun_row(repository: Any) -> TestsetRow | None:
    rows = load_active_testset()
    latest_by_url = _latest_tasks_by_url(repository, rows)
    for row in rows:
        if _latest_task_for_row(repository, row, latest_by_url) is None:
            return row
    return None
