from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib import error, request as urllib_request
import json
import subprocess
import sys
import time
import traceback

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from runtime_logging import get_logger, log_event
from task_contract import iso_now, make_provider_failure_response, normalize_raw_error


LOGGER = get_logger("provider")


def map_failure_type_to_bucket(failure_type: str, raw_errors: dict[str, Any] | None = None) -> dict[str, str]:
    """
    将 provider 返回的 failure_type 映射到细粒度的 failure_bucket
    同时提供 next_action 指导
    """
    raw_errors = raw_errors or {}

    # 详细的映射表
    mapping = {
        # 配置提取失败
        "CONFIG_EXTRACTION_FAILED": {
            "bucket": "review_config_extraction_failed",
            "next_action": "inspect_page_html_and_js_variables_for_review_system_config"
        },
        "PRODUCT_ID_MISSING": {
            "bucket": "product_id_extraction_failed",
            "next_action": "implement_multi_strategy_product_id_extraction"
        },
        "PRODUCT_ID_MAPPING_FAILED": {
            "bucket": "product_id_mapping_failed",
            "next_action": "check_product_id_map_and_api_response_structure"
        },

        # 网络和页面访问
        "TIMEOUT_OR_NETWORK_ERROR": {
            "bucket": "page_unreachable",
            "next_action": "increase_timeout_or_check_network_connectivity"
        },
        "ANTI_BOT_OR_BLOCKED": {
            "bucket": "anti_bot_blocked",
            "next_action": "use_browser_rendering_or_adjust_request_headers"
        },

        # 商品数据提取
        "PRODUCT_DATA_EXTRACTION_FAILED": {
            "bucket": "product_mapping_failed",
            "next_action": "check_product_title_price_sku_extraction_rules"
        },
        "NOT_PRODUCT_PAGE": {
            "bucket": "non_product_page",
            "next_action": "verify_url_is_product_detail_page_not_listing"
        },

        # 评论系统
        "NO_PRODUCT_REVIEWS_AVAILABLE": {
            "bucket": "no_product_reviews",
            "next_action": "verify_product_actually_has_reviews_on_site"
        },
        "REVIEW_SYSTEM_NOT_DETECTED": {
            "bucket": "review_mapping_failed",
            "next_action": "add_review_system_detection_rules_for_this_site"
        },
        "BRAND_REVIEWS_ONLY": {
            "bucket": "brand_reviews_only",
            "next_action": "implement_product_level_filtering_for_review_system"
        },

        # 评论继续抓取
        "PAGINATION_FAILED": {
            "bucket": "pagination_failed",
            "next_action": "debug_pagination_url_and_parameters"
        },
        "LOAD_MORE_FAILED": {
            "bucket": "load_more_failed",
            "next_action": "check_load_more_button_selector_and_api_trigger"
        },
        "SCROLL_TRIGGER_MISSING": {
            "bucket": "review_mapping_failed",
            "next_action": "implement_scroll_based_lazy_loading_detection"
        },
        "INCOMPLETE_FULL_REVIEW_CRAWL": {
            "bucket": "insufficient_full_crawl_evidence",
            "next_action": "add_pagination_or_cursor_continuation_logic"
        },

        # Provider 基础设施
        "DOCKER_PROVIDER_UNAVAILABLE": {
            "bucket": "provider_unavailable",
            "next_action": "check_docker_compose_and_scraper_api_health"
        },
        "DOCKER_PROVIDER_CONFIG_ERROR": {
            "bucket": "provider_unavailable",
            "next_action": "set_scraper_compose_file_and_working_dir_env_vars"
        },

        # API 调用
        "API_CAPTURE_FAILED": {
            "bucket": "review_api_failed",
            "next_action": "inspect_api_response_structure_and_parameters"
        },

        # 浏览器fallback
        "BROWSER_FALLBACK_FAILED": {
            "bucket": "browser_rendering_failed",
            "next_action": "check_browser_click_scroll_wait_logic"
        },
    }

    result = mapping.get(failure_type)
    if result:
        return result

    # 未映射的错误类型 - 尝试从 raw_errors 中推断
    exception_type = raw_errors.get("exception_type", "")
    exception_message = str(raw_errors.get("exception_message", "")).lower()

    # 基于异常类型的fallback映射
    if "timeout" in exception_message or "timed out" in exception_message:
        return {
            "bucket": "page_unreachable",
            "next_action": "increase_timeout_settings"
        }

    if "ssl" in exception_message or "certificate" in exception_message or "tls" in exception_message:
        return {
            "bucket": "tls_certificate_error",
            "next_action": "check_ssl_certificate_and_trust_chain"
        }

    if "connection" in exception_message or "network" in exception_message:
        return {
            "bucket": "page_unreachable",
            "next_action": "check_network_connectivity_and_dns"
        }

    if "cloudflare" in exception_message or "captcha" in exception_message:
        return {
            "bucket": "anti_bot_blocked",
            "next_action": "implement_cloudflare_bypass_or_captcha_solving"
        }

    # 完全未知的错误
    return {
        "bucket": "unknown_runtime_error",
        "next_action": "inspect_raw_error_details_and_classify_failure_type",
        "unclassified_failure_type": failure_type,
        "exception_type": exception_type,
    }


class ProviderConfigurationError(RuntimeError):
    pass


class ProviderConfig:
    def __init__(
        self,
        *,
        mode: str = "docker",
        api_base: str = "http://127.0.0.1:8765",
        timeout_seconds: float = 45.0,
        include_diagnostics: bool = True,
        allow_browser_fallback: bool = True,
        auto_start_docker_api: bool = True,
        scraper_compose_file: str | None = None,
        scraper_working_dir: str | None = None,
    ) -> None:
        self.mode = mode
        self.api_base = api_base
        self.timeout_seconds = timeout_seconds
        self.include_diagnostics = include_diagnostics
        self.allow_browser_fallback = allow_browser_fallback
        self.auto_start_docker_api = auto_start_docker_api
        self.scraper_compose_file = scraper_compose_file
        self.scraper_working_dir = scraper_working_dir


class ReviewCrawlerProvider:
    def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError


def build_provider_request_payload(payload: dict[str, Any], config: ProviderConfig) -> dict[str, Any]:
    body: dict[str, Any] = {
        "product_url": payload["url"],
        "crawl_target": payload["crawl_target"],
        "strategy_level": payload["strategy_level"],
        "review_mode": payload["review_mode"],
        "debug_level": payload["debug_level"],
        "accept_rating_only": True,
        "include_diagnostics": config.include_diagnostics,
        "timeout_seconds": config.timeout_seconds,
        "allow_browser_fallback": config.allow_browser_fallback,
    }
    if payload.get("review_mode") == "count":
        body["review_limit"] = int(payload.get("review_limit") or payload.get("max_reviews") or 20)
    if payload.get("review_since") not in (None, ""):
        body["review_since"] = payload["review_since"]
    if payload.get("review_until") not in (None, ""):
        body["review_until"] = payload["review_until"]
    if payload.get("target_acceptance") not in (None, ""):
        body["target_acceptance"] = payload["target_acceptance"]
    return body


class DockerReviewCrawlerProvider(ReviewCrawlerProvider):
    def __init__(self, config: ProviderConfig) -> None:
        self.config = config

    def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        stage = "extract_reviews"
        started_at = time.time()
        log_event(
            LOGGER,
            20,
            "provider_call_started",
            "provider_call_started provider call started",
            provider_mode=self.config.mode,
            source="provider.extract_reviews",
            url=payload.get("url"),
        )
        try:
            if self.config.auto_start_docker_api:
                stage = "health_check"
                self._ensure_scraper_api_running()
            stage = "extract_reviews"
            response = self._call_extract_reviews(payload)
            log_event(
                LOGGER,
                20,
                "provider_call_completed",
                "provider_call_completed provider call completed",
                provider_mode=self.config.mode,
                source=f"provider.{stage}",
                duration_ms=int((time.time() - started_at) * 1000),
                success=bool(response.get("success")),
            )
            return response
        except Exception as exc:
            raw_errors = self._exception_to_raw_errors(exc, stage=stage)
            failure_type = "DOCKER_PROVIDER_UNAVAILABLE"
            if isinstance(exc, ProviderConfigurationError):
                failure_type = "DOCKER_PROVIDER_CONFIG_ERROR"
            log_event(
                LOGGER,
                40,
                "provider_call_failed",
                f"provider_call_failed provider call failed: {raw_errors.get('error_message')}",
                provider_mode=self.config.mode,
                source=f"provider.{stage}",
                duration_ms=int((time.time() - started_at) * 1000),
                error_type=raw_errors.get("error_type"),
                error_message=raw_errors.get("error_message"),
            )
            return make_provider_failure_response(
                payload,
                message=str(exc),
                provider_mode="docker",
                raw_errors=raw_errors,
                failure_type=failure_type,
            )

    def _exception_to_raw_errors(self, exc: Exception, *, stage: str) -> dict[str, Any]:
        response_body_excerpt = None
        http_status = None
        if isinstance(exc, error.HTTPError):
            http_status = exc.code
            try:
                response_body_excerpt = exc.read().decode("utf-8", errors="replace")
            except Exception:
                response_body_excerpt = None
        traceback_excerpt = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
        return normalize_raw_error(
            {
                "exception_type": type(exc).__name__,
                "exception_message": str(exc),
                "http_status": http_status,
                "response_body_excerpt": response_body_excerpt,
                "traceback_excerpt": traceback_excerpt[-2000:],
                "provider_stage": stage,
                "provider_mode": self.config.mode,
                "created_at": iso_now(),
            },
            fallback_type=type(exc).__name__,
            fallback_message=str(exc),
            source=f"provider.{stage}",
        )

    def _ensure_scraper_api_running(self) -> None:
        self._resolve_scraper_runtime()
        health_url = f"{self.config.api_base}/health"
        if self._health_ok(health_url):
            return
        self._start_docker_api()
        deadline = time.time() + 25
        while time.time() < deadline:
            if self._health_ok(health_url):
                return
            time.sleep(1.0)
        raise RuntimeError("Docker scraper-api did not become healthy within the expected time")

    def _health_ok(self, url: str) -> bool:
        try:
            with urllib_request.urlopen(url, timeout=3) as response:
                return response.status == 200
        except Exception:
            return False

    def _start_docker_api(self) -> None:
        compose_file, working_dir = self._resolve_scraper_runtime()
        subprocess.run(
            [
                "docker",
                "compose",
                "-f",
                str(compose_file),
                "up",
                "-d",
                "scraper-api",
            ],
            cwd=str(working_dir),
            check=True,
            capture_output=True,
            text=True,
        )

    def _resolve_scraper_runtime(self) -> tuple[Path, Path]:
        compose_file = self._optional_path(self.config.scraper_compose_file)
        if compose_file is None:
            raise ProviderConfigurationError(
                "scraper compose file is not configured. "
                "Set REVIEW_CRAWLER_SCRAPER_COMPOSE_FILE and REVIEW_CRAWLER_SCRAPER_WORKING_DIR "
                "for this crawler project."
            )

        working_dir = self._optional_path(self.config.scraper_working_dir) or compose_file.parent

        if not compose_file.exists() or not compose_file.is_file():
            raise ProviderConfigurationError(
                f"scraper compose file not found: {compose_file}. "
                "Set REVIEW_CRAWLER_SCRAPER_COMPOSE_FILE and REVIEW_CRAWLER_SCRAPER_WORKING_DIR "
                "for this crawler project."
            )
        if not working_dir.exists() or not working_dir.is_dir():
            raise ProviderConfigurationError(
                f"scraper working directory is invalid: {working_dir}. "
                "Set REVIEW_CRAWLER_SCRAPER_WORKING_DIR to a valid directory for this crawler project."
            )
        return compose_file, working_dir

    def _optional_path(self, value: str | None) -> Path | None:
        if value in (None, ""):
            return None
        return Path(value).expanduser()

    def _call_extract_reviews(self, payload: dict[str, Any]) -> dict[str, Any]:
        body = json.dumps(build_provider_request_payload(payload, self.config)).encode("utf-8")
        req = urllib_request.Request(
            f"{self.config.api_base}/extract-reviews",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib_request.urlopen(req, timeout=self.config.timeout_seconds + 10) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw)


def build_provider(config: ProviderConfig) -> ReviewCrawlerProvider:
    if config.mode != "docker":
        raise ValueError(f"unsupported provider mode: {config.mode}")
    return DockerReviewCrawlerProvider(config)
