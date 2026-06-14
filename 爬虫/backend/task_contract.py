from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from html import unescape
from typing import Any
from urllib.parse import urlparse
import hashlib
import re


NODE_SEQUENCE = [
    "url_validation",
    "task_bootstrap",
    "history_lookup",
    "page_fetch",
    "product_data_extraction",
    "review_activation",
    "review_continuation",
    "result_normalization",
    "completeness_check",
]

NODE_TITLES = {
    "url_validation": "URL 校验",
    "task_bootstrap": "任务初始化",
    "history_lookup": "历史复用检查",
    "page_fetch": "页面获取",
    "product_data_extraction": "商品数据提取",
    "review_activation": "评论链路激活",
    "review_continuation": "评论继续抓取",
    "result_normalization": "结果标准化",
    "completeness_check": "完整度校验",
}

FAILURE_CATALOG: dict[str, dict[str, Any]] = {
    "PRODUCT_DATA_EXTRACTION_FAILED": {
        "task_status": "failed",
        "node_id": "product_data_extraction",
        "summary": "商品详情字段没有稳定抽取出来，当前任务无法形成有效 product 契约。",
        "suggestion": "检查商品标题、价格、SKU、规格和 breadcrumbs 的提取规则。",
        "suspected_layer": "商品详情抽取与标准化",
    },
    "NOT_PRODUCT_PAGE": {
        "task_status": "failed",
        "node_id": "url_validation",
        "summary": "当前链接更像列表页或非商品详情页，没有进入有效商品评论抓取。",
        "suggestion": "请改成具体商品详情页 URL，而不是分类页、搜索页或活动页。",
        "suspected_layer": "URL 识别与页面类型判定",
    },
    "NO_PRODUCT_REVIEWS_AVAILABLE": {
        "task_status": "no_reviews",
        "node_id": "review_continuation",
        "summary": "当前商品页没有可提取的真实评论正文，或评论系统返回空结果。",
        "suggestion": "确认该商品是否真的有评论，以及是否需要切换地区、变体或登录态。",
        "suspected_layer": "评论系统接口或页面评论区探测",
    },
    "LOW_REVIEW_COUNT": {
        "task_status": "success",
        "node_id": "completeness_check",
        "summary": "已经抓到真实商品评论，但数量低于当前用户设置的目标值。",
        "suggestion": "如需更多评论，可继续补分页、滚动或评论接口深挖；当前结果本身仍可展示。",
        "suspected_layer": "完整度判定与分页继续策略",
    },
    "BRAND_REVIEWS_ONLY": {
        "task_status": "failed",
        "node_id": "review_continuation",
        "summary": "抓到的更像品牌站评论或全站评论，不一定是当前商品评论。",
        "suggestion": "检查商品级过滤参数是否缺失，确认评论系统是否漏传 product id。",
        "suspected_layer": "评论系统配置提取或商品级过滤",
    },
    "RATING_ONLY": {
        "task_status": "failed",
        "node_id": "completeness_check",
        "summary": "页面只暴露评分或评论数，没有足够的评论正文可分析。",
        "suggestion": "确认正文是否被放在点击层、接口层或登录后区域。",
        "suspected_layer": "评论正文可见性与结构化判定",
    },
    "ANTI_BOT_OR_BLOCKED": {
        "task_status": "failed",
        "node_id": "page_fetch",
        "summary": "抓取过程遇到风控、挑战页或访问限制。",
        "suggestion": "检查代理、浏览器渲染策略、请求频率和站点风控特征。",
        "suspected_layer": "页面抓取与反爬处理",
    },
    "TIMEOUT_OR_NETWORK_ERROR": {
        "task_status": "failed",
        "node_id": "page_fetch",
        "summary": "页面请求或评论抓取超时，当前任务没有拿到稳定页面结果。",
        "suggestion": "检查网络链路、目标站点稳定性和超时设置。",
        "suspected_layer": "网络请求与浏览器抓取",
    },
    "REVIEW_SYSTEM_NOT_DETECTED": {
        "task_status": "failed",
        "node_id": "review_activation",
        "summary": "页面存在疑似评论区域，但当前规则没有稳定识别出评论系统。",
        "suggestion": "补充该站点的评论系统识别规则，确认评论是否需点击或滚动后才出现。",
        "suspected_layer": "评论系统识别规则",
    },
    "CONFIG_EXTRACTION_FAILED": {
        "task_status": "failed",
        "node_id": "review_activation",
        "summary": "已经识别到评论系统，但没有成功提取商品级配置参数。",
        "suggestion": "检查页面脚本中的 merchant/store/product 参数提取逻辑。",
        "suspected_layer": "评论系统配置提取",
    },
    "API_CAPTURE_FAILED": {
        "task_status": "failed",
        "node_id": "review_continuation",
        "summary": "评论系统接口已定位，但抓取结果为空或返回结构不符合预期。",
        "suggestion": "检查接口参数、分页参数和返回结构解析逻辑。",
        "suspected_layer": "评论接口调用与解析",
    },
    "BROWSER_FALLBACK_FAILED": {
        "task_status": "failed",
        "node_id": "review_continuation",
        "summary": "浏览器兜底流程没有成功把评论加载出来。",
        "suggestion": "检查是否需要点击评论入口、触发滚动、切换 Tab 或等待瀑布流加载。",
        "suspected_layer": "浏览器交互兜底流程",
    },
    "NON_REVIEW_CONTENT_MISCLASSIFIED": {
        "task_status": "failed",
        "node_id": "result_normalization",
        "summary": "抓到的内容更像评分组件、问答或其他非评论内容，没有通过标准化判定。",
        "suggestion": "检查评论项字段映射和去噪规则。",
        "suspected_layer": "评论标准化与误分类去除",
    },
    "SCROLL_TRIGGER_MISSING": {
        "task_status": "failed",
        "node_id": "review_continuation",
        "summary": "只抓到首屏评论，继续滚动后没有稳定触发后续评论请求。",
        "suggestion": "补充滚动触发阈值、节流等待和无新增判断，确认瀑布流接口是否依赖埋点参数。",
        "suspected_layer": "滚动触发策略 / 瀑布流提取",
    },
    "PAGINATION_FAILED": {
        "task_status": "failed",
        "node_id": "review_continuation",
        "summary": "首批商品评论已抓到，但后续分页请求失败，无法证明评论已抓全。",
        "suggestion": "检查下一页 URL、分页参数、状态码、返回结构和分页终止条件。",
        "suspected_layer": "评论分页继续抓取",
    },
    "LOAD_MORE_FAILED": {
        "task_status": "failed",
        "node_id": "review_continuation",
        "summary": "首批商品评论已抓到，但加载更多流程失败，无法继续补齐评论。",
        "suggestion": "检查 load-more 按钮选择器、点击节流、接口触发和无新增判断。",
        "suspected_layer": "评论加载更多继续抓取",
    },
    "INCOMPLETE_FULL_REVIEW_CRAWL": {
        "task_status": "failed",
        "node_id": "review_continuation",
        "summary": "评论抓取返回了部分商品评论，但没有足够证据证明全量抓取完成。",
        "suggestion": "补充分页、cursor、load-more 或滚动完成信号，再判断是否已穷尽。",
        "suspected_layer": "全量评论完整度判断",
    },
    "DOCKER_PROVIDER_UNAVAILABLE": {
        "task_status": "failed",
        "node_id": "page_fetch",
        "summary": "独立调试台没有成功拉起或连通 Docker 爬虫 provider。",
        "suggestion": "检查 Docker Desktop、compose 服务、镜像构建状态，以及 scraper-api 健康检查。",
        "suspected_layer": "Docker provider 适配层",
    },
    "DOCKER_PROVIDER_CONFIG_ERROR": {
        "task_status": "failed",
        "node_id": "page_fetch",
        "summary": "Docker provider 的 compose 路径或工作目录没有为当前爬虫项目正确配置。",
        "suggestion": "设置 REVIEW_CRAWLER_SCRAPER_COMPOSE_FILE 和 REVIEW_CRAWLER_SCRAPER_WORKING_DIR，或关闭自动启动并直接指向已运行的 scraper-api。",
        "suspected_layer": "Docker provider 配置边界",
    },
}

DEFAULT_FAILURE_META = {
    "task_status": "failed",
    "node_id": "result_normalization",
    "summary": "任务执行失败，但当前错误尚未映射到明确分类。",
    "suggestion": "查看节点诊断详情，补充 failure type 字典和源码层映射。",
    "suspected_layer": "未知",
}


def iso_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def normalize_raw_error(
    raw_error: dict[str, Any] | None,
    *,
    fallback_type: str,
    fallback_message: str,
    source: str = "provider.extract_reviews",
    created_at: str | None = None,
) -> dict[str, Any]:
    current = deepcopy(raw_error or {})
    error_type = current.get("error_type") or current.get("exception_type") or fallback_type
    error_message = current.get("error_message") or current.get("exception_message") or fallback_message
    provider_stage = current.get("provider_stage")
    resolved_source = current.get("source") or source
    if provider_stage and not str(resolved_source).endswith(str(provider_stage)):
        resolved_source = f"provider.{provider_stage}"
    normalized = {
        **current,
        "error_type": error_type,
        "error_message": error_message,
        "http_status": current.get("http_status"),
        "response_body_preview": current.get("response_body_preview", current.get("response_body_excerpt")),
        "traceback_preview": current.get("traceback_preview", current.get("traceback_excerpt")),
        "source": resolved_source,
        "created_at": current.get("created_at") or created_at or iso_now(),
    }
    normalized.setdefault("exception_type", error_type)
    normalized.setdefault("exception_message", error_message)
    if normalized.get("response_body_preview") is not None:
        normalized.setdefault("response_body_excerpt", normalized.get("response_body_preview"))
    if normalized.get("traceback_preview") is not None:
        normalized.setdefault("traceback_excerpt", normalized.get("traceback_preview"))
    return normalized


def clean_domain(url: str) -> str:
    parsed = urlparse(url)
    return parsed.netloc.lower()


def site_id_from_url(url: str) -> str:
    domain = clean_domain(url)
    return domain.replace(".", "-") or "unknown-site"


def is_valid_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


class TaskRequestValidationError(ValueError):
    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field
        self.message = message


ALLOWED_CRAWL_TARGETS = {"product_only", "reviews_only", "product_and_reviews"}
ALLOWED_STRATEGY_LEVELS = {"auto", "L0", "L1", "L2", "L3", "L4", "L5"}
ALLOWED_REVIEW_MODES = {"all", "count", "time"}
ALLOWED_TARGET_ACCEPTANCE = {"target_reached", "available_exhausted"}
ALLOWED_COLLECTION_MODES = {"fixed_count", "all_visible", "recent_year", "smoke"}


def _require_enum(field: str, value: Any, allowed: set[str], *, default: str) -> str:
    current = str(value or default).strip()
    if current not in allowed:
        raise TaskRequestValidationError(field, f"{field} must be one of: {', '.join(sorted(allowed))}")
    return current


def _require_positive_int(field: str, value: Any, *, default: int | None = None) -> int:
    current_value = value if value not in (None, "") else default
    try:
        current = int(current_value)
    except Exception as exc:  # pragma: no cover - defensive parsing
        raise TaskRequestValidationError(field, f"{field} must be a positive integer") from exc
    if current <= 0:
        raise TaskRequestValidationError(field, f"{field} must be a positive integer")
    return current


def normalize_task_create_payload(payload: dict[str, Any]) -> dict[str, Any]:
    url = str(payload.get("url") or "").strip()
    if not is_valid_url(url):
        raise TaskRequestValidationError("url", "url must be a valid http(s) product detail page URL")

    crawl_target = _require_enum("crawl_target", payload.get("crawl_target"), ALLOWED_CRAWL_TARGETS, default="product_and_reviews")
    strategy_level = _require_enum("strategy_level", payload.get("strategy_level"), ALLOWED_STRATEGY_LEVELS, default="auto")

    collection_mode = str(payload.get("collection_mode") or "").strip()
    legacy_collection_mode = collection_mode if collection_mode in ALLOWED_COLLECTION_MODES else None

    review_mode_input = payload.get("review_mode")
    if review_mode_input is None:
        if legacy_collection_mode == "recent_year":
            review_mode = "time"
        elif legacy_collection_mode == "all_visible":
            review_mode = "all"
        else:
            review_mode = "count"
    else:
        review_mode = _require_enum("review_mode", review_mode_input, ALLOWED_REVIEW_MODES, default="count")

    review_limit_present = payload.get("review_limit") not in (None, "")
    if review_mode == "count":
        review_limit = _require_positive_int(
            "review_limit",
            payload.get("review_limit", payload.get("max_reviews")),
            default=payload.get("max_reviews", 20),
        )
    else:
        if review_limit_present:
            raise TaskRequestValidationError("review_limit", "review_limit is only allowed when review_mode is count")
        review_limit = int(payload.get("max_reviews") or 20)

    target_acceptance = _require_enum(
        "target_acceptance",
        payload.get("target_acceptance"),
        ALLOWED_TARGET_ACCEPTANCE,
        default="available_exhausted",
    )
    debug_level = str(payload.get("debug_level") or "standard").strip() or "standard"

    if review_mode == "count":
        normalized_collection_mode = legacy_collection_mode or "fixed_count"
        normalized_max_reviews = review_limit
    elif review_mode == "time":
        normalized_collection_mode = legacy_collection_mode or "recent_year"
        normalized_max_reviews = review_limit
    else:
        normalized_collection_mode = legacy_collection_mode or "all_visible"
        normalized_max_reviews = review_limit

    normalized = {
        "url": url,
        "crawl_target": crawl_target,
        "strategy_level": strategy_level,
        "review_mode": review_mode,
        "review_limit": review_limit,
        "target_acceptance": target_acceptance,
        "debug_level": debug_level,
        "collection_mode": normalized_collection_mode,
        "max_reviews": normalized_max_reviews,
        "pagination_mode": str(payload.get("pagination_mode") or "auto"),
        "render_mode": str(payload.get("render_mode") or "browser_render"),
        "time_range_label": str(payload.get("time_range_label") or "最近一年"),
    }
    if review_mode == "time":
        normalized["review_since"] = payload.get("review_since")
        normalized["review_until"] = payload.get("review_until")
    return normalized


def failure_meta(failure_type: str | None) -> dict[str, Any]:
    if not failure_type:
        return deepcopy(DEFAULT_FAILURE_META | {"task_status": "success", "node_id": None, "summary": "", "suggestion": "", "suspected_layer": ""})
    return deepcopy(FAILURE_CATALOG.get(failure_type, DEFAULT_FAILURE_META))


def failure_payload(failure_type: str | None) -> dict[str, Any] | None:
    if not failure_type:
        return None
    meta = failure_meta(failure_type)
    return {
        "failure_type": failure_type,
        "summary": meta["summary"],
        "suggestion": meta["suggestion"],
        "suspected_layer": meta["suspected_layer"],
    }


def _build_raw_errors(
    response: dict[str, Any],
    diagnostics: dict[str, Any],
    *,
    fallback_message: str,
    fallback_type: str,
) -> dict[str, Any]:
    raw_errors = deepcopy(response.get("raw_errors") or {})
    if diagnostics.get("provider_error") and not raw_errors:
        raw_errors["exception_message"] = diagnostics.get("provider_error")
    if response.get("raw_error_type") and "exception_type" not in raw_errors:
        raw_errors["exception_type"] = response.get("raw_error_type")
    if response.get("raw_error_message") and "exception_message" not in raw_errors:
        raw_errors["exception_message"] = response.get("raw_error_message")
    raw_errors.setdefault("exception_type", fallback_type)
    raw_errors.setdefault("exception_message", fallback_message)
    raw_errors.setdefault("http_status", diagnostics.get("http_status"))
    raw_errors.setdefault("response_body_excerpt", diagnostics.get("response_body_excerpt"))
    raw_errors.setdefault("traceback_excerpt", diagnostics.get("traceback_excerpt"))
    raw_errors.setdefault("provider_stage", diagnostics.get("provider_stage"))
    raw_errors.setdefault("provider_mode", diagnostics.get("provider_mode"))
    return normalize_raw_error(
        raw_errors,
        fallback_type=fallback_type,
        fallback_message=fallback_message,
        source="provider.extract_reviews",
    )


def _build_failure_record(
    *,
    failure_type: str | None,
    failure_node_id: str | None,
    stop_reason: str,
    comment_count: int,
    strategy_level: str,
    created_at: str,
    raw_errors: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    if not failure_type and not failure_node_id:
        return None

    # 使用新的映射函数获取 failure_bucket 和 next_action
    from provider import map_failure_type_to_bucket
    bucket_info = map_failure_type_to_bucket(failure_type or "UNKNOWN", raw_errors)

    return {
        "failure_type": failure_type,
        "failed_node_id": failure_node_id,
        "stop_reason": stop_reason,
        "captured_count": comment_count,
        "strategy_level": strategy_level,
        "created_at": created_at,
        "failure_bucket": bucket_info.get("bucket", "unknown_runtime_error"),
        "next_action": bucket_info.get("next_action", "inspect_failure_details"),
    }


def _build_request_fulfillment(
    *,
    response: dict[str, Any],
    review_completeness: dict[str, Any],
    task_result_status: str,
    target_reached: bool,
    available_exhausted: bool,
    max_reviews: int,
) -> dict[str, Any]:
    request_fulfillment = deepcopy(response.get("request_fulfillment") or {})
    request_fulfillment.setdefault("target_reached", target_reached)
    request_fulfillment.setdefault("available_exhausted", available_exhausted)
    request_fulfillment.setdefault("target_count", max_reviews)
    request_fulfillment.setdefault("captured_count", review_completeness.get("captured_count") or review_completeness.get("captured_reviews"))
    request_fulfillment.setdefault("task_result_status", task_result_status)
    request_fulfillment.setdefault("limit_cap_applied", bool(request_fulfillment.get("limit_cap_applied")))
    return request_fulfillment


def _build_strategy_contract(
    payload: dict[str, Any],
    *,
    provider_mode: str,
    strategy_used: Any = None,
) -> dict[str, Any]:
    return {
        "strategy_level": str(payload.get("strategy_level") or "auto"),
        "strategy_used": strategy_used,
        "provider_mode": provider_mode,
        "crawl_target": str(payload.get("crawl_target") or "product_and_reviews"),
        "review_mode": str(payload.get("review_mode") or "count"),
        "target_acceptance": str(payload.get("target_acceptance") or "available_exhausted"),
    }


def make_provider_failure_response(
    payload: dict[str, Any],
    *,
    message: str,
    provider_mode: str,
    raw_errors: dict[str, Any] | None = None,
    failure_type: str = "DOCKER_PROVIDER_UNAVAILABLE",
    stop_reason: str = "provider_error",
    failed_node_id: str = "page_fetch",
) -> dict[str, Any]:
    created_at = iso_now()
    normalized_raw_errors = normalize_raw_error(
        raw_errors
        or {
            "exception_type": "provider_unavailable",
            "exception_message": message,
            "provider_stage": "extract_reviews",
            "provider_mode": provider_mode,
        },
        fallback_type="provider_unavailable",
        fallback_message=message,
        source="provider.extract_reviews",
        created_at=created_at,
    )
    failure_record = _build_failure_record(
        failure_type=failure_type,
        failure_node_id=failed_node_id,
        stop_reason=stop_reason,
        comment_count=0,
        strategy_level=str(payload.get("strategy_level") or "auto"),
        created_at=created_at,
        raw_errors=normalized_raw_errors,
    )
    return {
        "status": "failed",
        "success": False,
        "failure_type": failure_type,
        "strategy_used": "docker_provider_unavailable",
        "review_system": "unknown",
        "elapsed_ms": 0,
        "product_url": payload["url"],
        "comments_count": 0,
        "comments": [],
        "is_product_page": None,
        "product_reviews_state": "unknown",
        "raw_errors": normalized_raw_errors,
        "failure_record": failure_record,
        "request_fulfillment": {
            "target_reached": False,
            "available_exhausted": False,
            "target_count": int(payload.get("review_limit") or payload.get("max_reviews") or 0),
            "captured_count": 0,
            "task_result_status": "failed",
            "limit_cap_applied": False,
        },
        "diagnostics": {
            "provider_mode": provider_mode,
            "provider_error": message,
            "stop_reason": stop_reason,
            "failed_node_id": failed_node_id,
        },
        "raw_error_type": (raw_errors or {}).get("exception_type", "provider_unavailable"),
        "raw_error_message": (raw_errors or {}).get("exception_message", message),
    }


def _review_access_label(diagnostics: dict[str, Any]) -> str:
    if diagnostics.get("review_iframe_detected") or diagnostics.get("iframe_review_hints"):
        return "评论系统很可能挂在 iframe 里，当前 URL 需要先命中 iframe 才能继续抓评论。"
    if diagnostics.get("clicked_review_entry"):
        return "需要点击评论入口后加载"
    if diagnostics.get("scroll_required") or diagnostics.get("waterfall_scroll_required"):
        return "需要滚动 / 瀑布流后继续加载"
    if diagnostics.get("intercepted_api_urls"):
        if diagnostics.get("review_container_selector"):
            return "当前 URL 本身有评论区，真实评论通过评论系统接口分页加载。"
        return "评论主要通过评论系统接口返回。"
    if diagnostics.get("review_container_selector"):
        return "当前 URL 直接可见评论区。"
    return "当前无法稳定判断评论入口方式。"


def _source_params(diagnostics: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "product_id",
        "shop_domain",
        "shop_id",
        "store_id",
        "merchant_id",
        "api_key",
        "subscriber_id",
        "store",
        "sku",
        "product_lookup",
        "table_name",
        "page_product_id",
    ]
    params: dict[str, Any] = {}
    for key in keys:
        value = diagnostics.get(key)
        if value not in (None, "", []):
            params[key] = value
    return params


def _first_non_empty(*values: Any) -> Any:
    for value in values:
        if value not in (None, "", [], {}):
            return value
    return None


def _build_discovery_detail_lines(diagnostics: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    if diagnostics.get("review_iframe_detected"):
        lines.append(f"评论 iframe 数量: {diagnostics.get('review_iframe_count') or 0}")
    click_labels = diagnostics.get("click_entry_labels") or []
    if click_labels:
        lines.append("点击过的评论入口: " + " / ".join(str(item) for item in click_labels[:4]))
    click_trace = diagnostics.get("review_click_trace") or []
    if click_trace:
        click_modes = [str(item.get("action")) for item in click_trace if item.get("action")]
        if click_modes:
            lines.append("评论入口触发方式: " + " / ".join(click_modes[:4]))
    entry_selectors = diagnostics.get("review_entry_selectors") or []
    if entry_selectors:
        lines.append("评论入口 selector: " + " / ".join(str(item) for item in entry_selectors[:4]))
    target_selectors = diagnostics.get("review_target_selectors") or []
    if target_selectors:
        lines.append("评论目标 selector: " + " / ".join(str(item) for item in target_selectors[:4]))
    iframe_hints = diagnostics.get("iframe_review_hints") or []
    if iframe_hints:
        iframe_urls = [str(item.get("url", "")) for item in iframe_hints[:2] if item.get("url")]
        if iframe_urls:
            lines.append("命中的评论 iframe: " + " / ".join(iframe_urls))
    if diagnostics.get("review_container_selector"):
        lines.append(f"当前评论容器 selector: {diagnostics.get('review_container_selector')}")
    candidates = diagnostics.get("review_container_candidates") or []
    if candidates:
        lines.append("评论容器候选: " + " / ".join(str(item) for item in candidates[:4]))
    return lines


def _build_extraction_detail_lines(diagnostics: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    scroll_trace = diagnostics.get("scroll_trace") or []
    if scroll_trace:
        ratios = [str(item.get("scroll_ratio")) for item in scroll_trace if item.get("scroll_ratio") is not None]
        if ratios:
            lines.append("滚动尝试深度: " + " / ".join(ratios))
    if diagnostics.get("review_click_attempts") is not None:
        lines.append(f"评论入口点击次数: {diagnostics.get('review_click_attempts')}")
    if diagnostics.get("scroll_depth_attempts") is not None:
        lines.append(f"滚动尝试次数: {diagnostics.get('scroll_depth_attempts')}")
    if diagnostics.get("scroll_wait_total_ms") is not None:
        lines.append(f"滚动累计等待: {diagnostics.get('scroll_wait_total_ms')} ms")
    if diagnostics.get("last_scroll_ratio") is not None:
        lines.append(f"最后滚动比例: {diagnostics.get('last_scroll_ratio')}")
    if diagnostics.get("intercepted_review_response_count") is not None:
        lines.append(f"拦截到评论响应数: {diagnostics.get('intercepted_review_response_count')}")
    intercepted_urls = diagnostics.get("intercepted_api_urls") or []
    if intercepted_urls:
        lines.append("评论接口来源: " + " / ".join(str(item) for item in intercepted_urls[:3]))
    if diagnostics.get("pagination_param_keys"):
        lines.append("分页参数键: " + " / ".join(str(item) for item in (diagnostics.get("pagination_param_keys") or [])[:5]))
    if diagnostics.get("observed_page_numbers"):
        lines.append("已观察页码: " + " / ".join(str(item) for item in (diagnostics.get("observed_page_numbers") or [])[:6]))
    if diagnostics.get("observed_offsets"):
        lines.append("已观察 offset: " + " / ".join(str(item) for item in (diagnostics.get("observed_offsets") or [])[:6]))
    if diagnostics.get("observed_limits"):
        lines.append("已观察 limit: " + " / ".join(str(item) for item in (diagnostics.get("observed_limits") or [])[:6]))
    if diagnostics.get("pagination_depth_observed") not in (None, ""):
        lines.append(f"分页深度: {diagnostics.get('pagination_depth_observed')}")
    if diagnostics.get("cursor_pagination_detected"):
        lines.append("分页模式: cursor")
    config_source = diagnostics.get("config_source")
    config_fields = diagnostics.get("config_fields") or []
    if config_source:
        lines.append(f"参数来源: {config_source}")
    if config_fields:
        lines.append("参数字段: " + " / ".join(str(item) for item in config_fields))
    field_sources = diagnostics.get("field_sources") or []
    if field_sources:
        preview = []
        for item in field_sources[:6]:
            field = item.get("field")
            source = item.get("source")
            value = item.get("value")
            label = f"{field}<-{source}"
            if value:
                label += f"({value})"
            preview.append(label)
        if preview:
            lines.append("字段来源: " + " / ".join(preview))
    params = _source_params(diagnostics)
    if params:
        preview = [f"{key}={value}" for key, value in list(params.items())[:5]]
        lines.append("关键参数: " + " / ".join(preview))
    return lines


def _suspected_source_file(failure_type: str | None, diagnostics: dict[str, Any]) -> str:
    if diagnostics.get("provider_error"):
        return "review-crawler-debug-standalone/backend/provider.py"
    mapping = {
        "PRODUCT_DATA_EXTRACTION_FAILED": "review-crawler-debug-standalone/backend/task_contract.py",
        "REVIEW_SYSTEM_NOT_DETECTED": "configured-scraper-provider/review-extraction",
        "CONFIG_EXTRACTION_FAILED": "configured-scraper-provider/review-extraction",
        "API_CAPTURE_FAILED": "configured-scraper-provider/review-extraction",
        "BROWSER_FALLBACK_FAILED": "configured-scraper-provider/review-extraction",
        "SCROLL_TRIGGER_MISSING": "configured-scraper-provider/review-extraction",
        "PAGINATION_FAILED": "configured-scraper-provider/review-extraction",
        "LOAD_MORE_FAILED": "configured-scraper-provider/review-extraction",
        "INCOMPLETE_FULL_REVIEW_CRAWL": "configured-scraper-provider/review-extraction",
        "TIMEOUT_OR_NETWORK_ERROR": "configured-scraper-provider/review-extraction",
        "ANTI_BOT_OR_BLOCKED": "configured-scraper-provider/review-extraction",
        "DOCKER_PROVIDER_UNAVAILABLE": "review-crawler-debug-standalone/backend/provider.py",
        "DOCKER_PROVIDER_CONFIG_ERROR": "review-crawler-debug-standalone/backend/provider.py",
    }
    return mapping.get(failure_type or "", "configured-scraper-provider/review-extraction")


def _explain_collection_mode(collection_mode: str, max_reviews: int, time_range_label: str) -> str:
    if collection_mode == "fixed_count":
        return (
            f"当前任务按固定条数执行，用户目标是返回 {max_reviews} 条评论。"
            "如果页面真实商品评论不足，会如实返回现有条数，并同时说明页面可见总量。"
        )
    if collection_mode == "recent_year":
        return f"当前任务按时间范围执行，优先抓取 {time_range_label or '最近一年'} 内的评论。"
    if collection_mode == "all_visible":
        return "当前任务按当前站点可见评论尽量抓全，不强制固定条数。"
    if collection_mode == "smoke":
        return "当前任务是 smoke 模式，只验证首批评论是否能稳定抓出来。"
    return "当前任务使用自定义收集模式。"


def _bool_label(value: bool) -> str:
    return "是" if value else "否"


def _review_entry_selector(diagnostics: dict[str, Any]) -> str | None:
    selectors = diagnostics.get("review_entry_selectors") or []
    if selectors:
        return str(selectors[0])
    return _first_non_empty(
        diagnostics.get("review_entry_selector"),
        diagnostics.get("review_tab_selector"),
        diagnostics.get("load_more_selector"),
    )


def _brand_review_risk(diagnostics: dict[str, Any]) -> bool:
    return bool(
        diagnostics.get("brand_review_risk")
        or diagnostics.get("is_brand_review")
        or diagnostics.get("brand_reviews_only")
    )


def _has_json_ld_reviews(diagnostics: dict[str, Any]) -> bool:
    return bool(diagnostics.get("jsonld_review_count") or diagnostics.get("jsonld_reviews_detected"))


def _has_embedded_script_data(diagnostics: dict[str, Any]) -> bool:
    return bool(diagnostics.get("embedded_review_data_detected") or diagnostics.get("config_source") in {"embedded_script", "window_state"})


def _page_claimed_review_count(response: dict[str, Any], diagnostics: dict[str, Any]) -> int | None:
    hint = _first_non_empty(
        diagnostics.get("page_claimed_review_count"),
        diagnostics.get("review_count_hint"),
    )
    if hint in (None, ""):
        return None
    try:
        return int(hint)
    except Exception:
        return None


PRODUCT_CORE_FIELDS = [
    "title",
    "brand",
    "price",
    "currency",
    "availability",
    "rating",
    "review_count",
    "sku",
    "variants",
    "specs",
    "features",
    "description",
    "breadcrumbs",
]

PRODUCT_ENHANCEMENT_FIELDS = [
    "color",
    "material",
    "dimensions",
    "weight",
    "category",
    "canonical_url",
]

PRODUCT_REQUIRED_FIELDS = [
    "title",
]


def _coerce_optional_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(value)
    except Exception:
        return None


def _normalize_text(value: Any, *, upper: bool = False, lower: bool = False) -> str | None:
    if value in (None, ""):
        return None
    text = str(value).strip()
    if not text:
        return None
    if upper:
        text = text.upper()
    if lower:
        text = text.lower()
    return text


def _coerce_optional_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text:
        return None
    if text.endswith("%"):
        text = text[:-1]
    text = text.replace(",", "")
    try:
        return float(text)
    except Exception:
        return None


def _coerce_optional_bool(value: Any) -> bool | None:
    if value in (None, ""):
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y", "verified", "verified_purchase"}:
        return True
    if text in {"0", "false", "no", "n", "unverified"}:
        return False
    return None


def _normalize_availability(value: Any) -> str | None:
    normalized = _normalize_text(value, lower=True)
    if normalized is None:
        return None
    return normalized.replace(" ", "")


HTML_TAG_RE = re.compile(r"<[^>]+>")
WHITESPACE_RE = re.compile(r"\s+")
CONTENT_PREFIX_RE = re.compile(r"^(review|comment|content|text)\s*:\s*", re.IGNORECASE)


def _strip_html_text(value: Any) -> str:
    if value in (None, ""):
        return ""
    text = unescape(str(value))
    text = HTML_TAG_RE.sub(" ", text)
    text = CONTENT_PREFIX_RE.sub("", text.strip())
    return WHITESPACE_RE.sub(" ", text).strip()


def _normalized_review_content(value: Any) -> str:
    return _strip_html_text(value).casefold()


def _normalize_review_date(value: Any) -> tuple[str, str | None]:
    raw = "" if value in (None, "") else str(value).strip()
    if not raw:
        return "", None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        return raw, raw
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}T.*", raw):
        return raw, raw[:10]
    for fmt in ("%b %d, %Y", "%B %d, %Y", "%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y"):
        try:
            return raw, datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    return raw, None


def _normalize_media_urls(review: dict[str, Any]) -> list[str]:
    media = _first_non_empty(
        review.get("media_urls"),
        review.get("media"),
        review.get("images"),
        review.get("image_urls"),
        [],
    )
    urls: list[str] = []
    if isinstance(media, str):
        media = [media]
    if isinstance(media, list):
        for item in media:
            url = item.get("url") if isinstance(item, dict) else item
            if url in (None, ""):
                continue
            urls.append(str(url).strip())
    return [url for url in urls if url]


def _is_product_review(review: dict[str, Any]) -> bool:
    explicit = review.get("is_product_review")
    if explicit is not None:
        return bool(explicit)
    scope = str(_first_non_empty(review.get("review_scope"), review.get("scope"), review.get("type"), "")).strip().lower()
    return scope not in {"brand", "company", "site", "store", "merchant", "global"}


def _review_source_hash(review: dict[str, Any]) -> str:
    basis = {
        "source_url": review.get("source_url") or "",
        "source_api": review.get("source_api") or "",
        "source_dom": review.get("source_dom") or "",
        "source_page": review.get("source_page") or "",
    }
    encoded = repr(sorted(basis.items())).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _review_dedupe_key(review: dict[str, Any]) -> str:
    review_id = review.get("review_id") or review.get("raw_review_id")
    if review_id not in (None, ""):
        return "id:" + str(review_id)
    basis = {
        "product_url": review.get("product_url") or "",
        "author": review.get("author") or "",
        "date": review.get("date_normalized") or review.get("date") or "",
        "rating": review.get("rating"),
        "content": review.get("normalized_content") or "",
    }
    if review.get("is_rating_only") and not basis["content"]:
        basis["source_hash"] = _review_source_hash(review)
    encoded = repr(sorted(basis.items())).encode("utf-8")
    return "hash:" + hashlib.sha256(encoded).hexdigest()


def _normalize_provider_reviews(reviews: list[dict[str, Any]], *, product_url: str) -> tuple[list[dict[str, Any]], int]:
    normalized_reviews: list[dict[str, Any]] = []
    filtered_count = 0
    for item in reviews:
        if not isinstance(item, dict):
            continue
        if not _is_product_review(item):
            filtered_count += 1
            continue
        content = _strip_html_text(_first_non_empty(item.get("content"), item.get("text"), ""))
        title = _strip_html_text(item.get("title"))
        date_raw, date_normalized = _normalize_review_date(item.get("date"))
        media_urls = _normalize_media_urls(item)
        review_id = _normalize_text(_first_non_empty(item.get("review_id"), item.get("id")))
        raw_review_id = _normalize_text(_first_non_empty(item.get("raw_review_id"), item.get("raw_id")))
        rating = _coerce_optional_float(item.get("rating"))
        is_rating_only = bool(item.get("is_rating_only")) or (not content and rating is not None)
        normalized = {
            "review_id": review_id,
            "raw_review_id": raw_review_id,
            "author": _normalize_text(item.get("author")) or "",
            "rating": rating,
            "title": title,
            "content": content,
            "normalized_content": _normalized_review_content(content),
            "date": date_normalized or date_raw,
            "date_raw": date_raw,
            "date_normalized": date_normalized,
            "variant": deepcopy(item.get("variant") or item.get("variants")),
            "verified_purchase": _coerce_optional_bool(_first_non_empty(item.get("verified_purchase"), item.get("verified"))),
            "helpful_count": _coerce_optional_int(item.get("helpful_count")),
            "media_urls": media_urls,
            "media_count": len(media_urls),
            "source": item.get("source"),
            "source_url": _normalize_text(item.get("source_url")) or product_url,
            "source_api": item.get("source_api"),
            "source_dom": item.get("source_dom"),
            "source_page": item.get("source_page"),
            "is_rating_only": is_rating_only,
            "is_product_review": True,
            "product_url": product_url,
        }
        normalized["dedupe_key"] = _review_dedupe_key(normalized)
        normalized_reviews.append(normalized)
    return normalized_reviews, filtered_count


def _summarize_evidence_value(
    value: Any,
    *,
    max_depth: int = 4,
    max_items: int = 12,
    max_string_length: int = 180,
) -> tuple[Any, bool]:
    truncated = False

    def summarize(current: Any, depth: int) -> Any:
        nonlocal truncated
        if depth <= 0:
            truncated = True
            return "[truncated-depth]"
        if current is None or isinstance(current, (bool, int, float)):
            return current
        if isinstance(current, str):
            if len(current) > max_string_length:
                truncated = True
                return current[: max_string_length - 3] + "..."
            return current
        if isinstance(current, list):
            items = [summarize(item, depth - 1) for item in current[:max_items]]
            if len(current) > max_items:
                truncated = True
            return items
        if isinstance(current, dict):
            result: dict[str, Any] = {}
            items = list(current.items())
            for key, item in items[:max_items]:
                result[str(key)] = summarize(item, depth - 1)
            if len(items) > max_items:
                truncated = True
            return result
        text = str(current)
        if len(text) > max_string_length:
            truncated = True
            return text[: max_string_length - 3] + "..."
        return text

    return summarize(value, max_depth), truncated


def _set_summary_fields(target: dict[str, Any], name: str, value: Any) -> None:
    if value in (None, "", [], {}):
        return
    summary, truncated = _summarize_evidence_value(value)
    target[f"{name}_summary"] = summary
    target[f"{name}_truncated"] = truncated


def _normalize_string_list(value: Any) -> list[str]:
    if value in (None, ""):
        return []
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    if isinstance(value, list):
        result: list[str] = []
        for item in value:
            text = str(item).strip()
            if text and text not in result:
                result.append(text)
        return result
    return []


def _build_product_contract(response: dict[str, Any], diagnostics: dict[str, Any], *, comment_count: int) -> tuple[dict[str, Any], dict[str, Any]]:
    product_source = deepcopy(response.get("product") or {})
    provider_product_evidence = deepcopy(response.get("product_evidence") or {})
    has_product_images = bool(
        provider_product_evidence.get("has_product_images")
        or diagnostics.get("has_product_images")
        or product_source.get("image_urls")
        or product_source.get("images")
        or product_source.get("product_images")
    )
    product = {
        "title": _normalize_text(product_source.get("title")),
        "brand": _normalize_text(product_source.get("brand")),
        "price": _coerce_optional_float(product_source.get("price")),
        "original_price": _coerce_optional_float(product_source.get("original_price")),
        "discount": _coerce_optional_float(product_source.get("discount")),
        "currency": _normalize_text(product_source.get("currency"), upper=True),
        "availability": _normalize_availability(product_source.get("availability")),
        "rating": _coerce_optional_float(product_source.get("rating")),
        "review_count": _first_non_empty(product_source.get("review_count"), diagnostics.get("page_claimed_review_count"), response.get("comments_count"), comment_count),
        "sku": _normalize_text(product_source.get("sku")),
        "product_id": _normalize_text(product_source.get("product_id")),
        "variants": product_source.get("variants") or [],
        "specs": product_source.get("specs") or {},
        "features": _normalize_string_list(product_source.get("features")),
        "description": _normalize_text(product_source.get("description")),
        "breadcrumbs": product_source.get("breadcrumbs") or [],
        "color": _normalize_text(_first_non_empty(product_source.get("color"), product_source.get("colour"))),
        "material": _normalize_text(product_source.get("material")),
        "dimensions": product_source.get("dimensions") or {},
        "weight": _normalize_text(product_source.get("weight")),
        "category": _normalize_text(product_source.get("category")),
        "canonical_url": _normalize_text(product_source.get("canonical_url")),
    }
    if product["review_count"] not in (None, ""):
        product["review_count"] = _coerce_optional_int(product["review_count"])
    computed_missing_fields = [field for field in PRODUCT_CORE_FIELDS if product.get(field) in (None, "", [], {})]
    missing_fields = list(provider_product_evidence.get("missing_fields") or [])
    for field in computed_missing_fields:
        if field not in missing_fields:
            missing_fields.append(field)
    image_only_fields = _normalize_string_list(
        _first_non_empty(
            provider_product_evidence.get("image_only_fields"),
            diagnostics.get("product_image_only_fields"),
        )
    )
    ocr_backlog_fields = _normalize_string_list(
        _first_non_empty(
            provider_product_evidence.get("ocr_backlog_fields"),
            diagnostics.get("product_ocr_backlog_fields"),
            image_only_fields,
        )
    )
    for field in image_only_fields + ocr_backlog_fields:
        if field not in missing_fields and product.get(field) in (None, "", [], {}):
            missing_fields.append(field)
    missing_required_fields = [field for field in PRODUCT_REQUIRED_FIELDS if product.get(field) in (None, "", [], {})]
    raw_product_fields = {
        key: value
        for key, value in product_source.items()
        if key not in set(product.keys()) | {"image_urls", "images", "product_images"}
    }
    product_evidence = {
        "field_sources": deepcopy(provider_product_evidence.get("field_sources") or diagnostics.get("product_field_sources") or {}),
        "missing_fields": missing_fields,
        "missing_required_fields": missing_required_fields,
        "product_detail_image_only": bool(provider_product_evidence.get("product_detail_image_only") or diagnostics.get("product_detail_image_only")),
        "image_only_fields": image_only_fields,
        "ocr_backlog_fields": ocr_backlog_fields,
        "product_url": response.get("product_url"),
        "confidence": _coerce_optional_float(provider_product_evidence.get("confidence", diagnostics.get("product_confidence"))),
        "has_product_images": has_product_images,
        "raw_product_fields": raw_product_fields,
        "failure_category": None,
        "failure_fields": [],
        "jsonld_summary": None,
        "jsonld_truncated": False,
        "hydration_summary": None,
        "hydration_truncated": False,
        "selector_hits_summary": None,
        "selector_hits_truncated": False,
        "api_response_summary": None,
        "api_response_truncated": False,
    }
    if missing_required_fields:
        product_evidence["failure_category"] = "missing_required_fields"
        product_evidence["failure_fields"] = list(missing_required_fields)
    _set_summary_fields(
        product_evidence,
        "jsonld",
        _first_non_empty(
            provider_product_evidence.get("jsonld_summary"),
            provider_product_evidence.get("jsonld"),
            diagnostics.get("jsonld_summary"),
            diagnostics.get("jsonld"),
        ),
    )
    _set_summary_fields(
        product_evidence,
        "hydration",
        _first_non_empty(
            provider_product_evidence.get("hydration_summary"),
            provider_product_evidence.get("hydration_data"),
            diagnostics.get("hydration_summary"),
            diagnostics.get("hydration_data"),
        ),
    )
    _set_summary_fields(
        product_evidence,
        "selector_hits",
        _first_non_empty(
            provider_product_evidence.get("selector_hits_summary"),
            provider_product_evidence.get("selector_hits"),
            diagnostics.get("selector_hits_summary"),
            diagnostics.get("selector_hits"),
        ),
    )
    _set_summary_fields(
        product_evidence,
        "api_response",
        _first_non_empty(
            provider_product_evidence.get("api_response_summary"),
            provider_product_evidence.get("api_response"),
            diagnostics.get("api_response_summary"),
            diagnostics.get("api_response"),
        ),
    )
    return product, product_evidence


def _task_result_status_from_response(
    response: dict[str, Any],
    *,
    task_status: str,
    current_failure_type: str | None,
    current_failure_meta: dict[str, Any],
    target_reached: bool,
    comment_count: int,
    diagnostics: dict[str, Any],
) -> str:
    stop_reason = str(diagnostics.get("stop_reason") or "").strip()
    if current_failure_type == "PRODUCT_DATA_EXTRACTION_FAILED":
        return "failed"
    if current_failure_type == "NOT_PRODUCT_PAGE":
        return "failed"
    if current_failure_type == "NO_PRODUCT_REVIEWS_AVAILABLE" or stop_reason == "page_has_no_reviews":
        return "no_product_reviews"
    if target_reached:
        return "success_target_reached"
    available_exhausted = (
        current_failure_type == "LOW_REVIEW_COUNT"
        or stop_reason == "site_visible_reviews_exhausted"
        or bool(diagnostics.get("available_exhausted"))
        or bool(diagnostics.get("full_crawl_reached"))
    )
    if available_exhausted:
        return "success_available_exhausted"
    blocked_indicators = {
        "SCROLL_TRIGGER_MISSING",
        "REVIEW_SYSTEM_NOT_DETECTED",
        "API_CAPTURE_FAILED",
        "BROWSER_FALLBACK_FAILED",
        "TIMEOUT_OR_NETWORK_ERROR",
        "ANTI_BOT_OR_BLOCKED",
        "PAGINATION_FAILED",
        "LOAD_MORE_FAILED",
        "INCOMPLETE_FULL_REVIEW_CRAWL",
    }
    if comment_count > 0 and (current_failure_type in blocked_indicators or stop_reason in {"scroll_not_triggered", "review_system_not_detected", "provider_error", "browser_fallback_failed", "api_capture_failed", "pagination_failed", "load_more_failed", "incomplete_full_review_crawl"}):
        return "partial_blocked"
    if task_status == "success" and comment_count > 0:
        return "partial_blocked"
    return "failed"


def _has_auditable_full_crawl_evidence(diagnostics: dict[str, Any], *, comment_count: int) -> bool:
    stop_reason = str(diagnostics.get("stop_reason") or "").strip()
    if stop_reason not in {"site_visible_reviews_exhausted", "page_has_no_reviews"}:
        return False
    if comment_count == 0 and stop_reason == "page_has_no_reviews":
        return True
    return any(
        diagnostics.get(key) not in (None, "", [], {})
        for key in (
            "page_claimed_review_count",
            "review_count_hint",
            "intercepted_api_urls",
            "observed_page_numbers",
            "pagination_attempts",
            "pagination_successes",
            "review_container_selector",
            "config_source",
        )
    )


def _legacy_task_status(task_result_status: str, *, primary_failure_type: str | None = None, comment_count: int = 0) -> str:
    mapping = {
        "success_target_reached": "success",
        "success_available_exhausted": "success",
        "no_product_reviews": "no_reviews",
        "failed": "failed",
    }
    if task_result_status == "partial_blocked":
        return "failed" if primary_failure_type else "partial_success" if comment_count > 0 else "failed"
    return mapping.get(task_result_status, "failed")


def _build_review_completeness(
    *,
    response: dict[str, Any],
    diagnostics: dict[str, Any],
    collection_mode: str,
    max_reviews: int,
    task_result_status: str,
    target_reached: bool,
    available_exhausted: bool,
    comment_count: int,
    page_claimed_reviews: int | None,
    estimated_visible_reviews: int | None,
    newest_review_date: str | None,
    oldest_review_date: str | None,
    pagination_attempts: int,
    pagination_successes: int,
    collection_mode_explanation: str,
    current_failure_meta: dict[str, Any],
) -> dict[str, Any]:
    provider_review_completeness = deepcopy(response.get("review_completeness") or {})
    stop_reason = str(diagnostics.get("stop_reason") or ("target_reached" if target_reached else "analysis_not_ready"))
    stop_reason_detail = diagnostics.get("stop_reason_detail") or diagnostics.get("provider_error") or diagnostics.get("raw_error_message") or current_failure_meta.get("summary") or ""
    partial_reason = {
        "success_target_reached": "用户目标已达到。",
        "success_available_exhausted": "当前可见或可访问评论已穷尽。",
        "no_product_reviews": "确认商品本身没有可提取的评论。",
        "partial_blocked": current_failure_meta.get("summary") or "抓到部分评论，但无法证明已穷尽。",
        "failed": current_failure_meta.get("summary") or "任务失败。",
    }.get(task_result_status, "")
    declared_count = page_claimed_reviews if page_claimed_reviews is not None else estimated_visible_reviews
    full_crawl_reached = available_exhausted or task_result_status == "no_product_reviews"
    review_completeness = {
        "captured_reviews": comment_count,
        "captured_count": comment_count,
        "provider_returned_reviews": response.get("comments_count"),
        "target_reviews": max_reviews,
        "target_count": max_reviews,
        "target_reached": target_reached,
        "available_exhausted": available_exhausted,
        "full_crawl_reached": full_crawl_reached,
        "full_crawl_evidence": {
            "stop_reason": stop_reason,
            "stop_reason_label": _stop_reason_label(stop_reason),
            "page_claimed_reviews": page_claimed_reviews,
            "declared_count": declared_count,
            "estimated_visible_reviews": estimated_visible_reviews,
            "pagination_attempts": pagination_attempts,
            "pagination_successes": pagination_successes,
            "review_click_attempts": diagnostics.get("review_click_attempts"),
            "scroll_depth_attempts": diagnostics.get("scroll_depth_attempts"),
            "scroll_wait_total_ms": diagnostics.get("scroll_wait_total_ms"),
        },
        "estimated_visible_reviews": estimated_visible_reviews,
        "stop_reason": stop_reason,
        "stop_reason_label": _stop_reason_label(stop_reason),
        "stop_reason_detail": stop_reason_detail,
        "partial_reason": partial_reason,
        "page_claimed_reviews": page_claimed_reviews,
        "declared_count": declared_count,
        "deduped_reviews": comment_count,
        "newest_review_date": newest_review_date,
        "oldest_review_date": oldest_review_date,
        "pagination_attempts": pagination_attempts,
        "pagination_successes": pagination_successes,
        "collection_mode": collection_mode,
        "collection_mode_explanation": collection_mode_explanation,
        "date_parse_uncertain": bool(diagnostics.get("date_parse_uncertain")),
        "time_range_exhaustion_uncertain": bool(diagnostics.get("time_range_exhaustion_uncertain")),
        "task_result_status": task_result_status,
    }
    for key, value in provider_review_completeness.items():
        if value not in (None, "", [], {}):
            review_completeness[key] = value
    return review_completeness


def _pagination_attempts(diagnostics: dict[str, Any]) -> int:
    explicit_attempts = diagnostics.get("pagination_attempts")
    if explicit_attempts not in (None, ""):
        try:
            return int(explicit_attempts)
        except Exception:
            pass
    observed_pages = diagnostics.get("observed_page_numbers") or []
    scroll_attempts = diagnostics.get("scroll_depth_attempts") or 0
    click_attempts = diagnostics.get("review_click_attempts") or 0
    return max(len(observed_pages), int(scroll_attempts), int(click_attempts), 1 if diagnostics.get("pagination_detected") else 0)


def _pagination_successes(diagnostics: dict[str, Any]) -> int:
    explicit_successes = diagnostics.get("pagination_successes")
    if explicit_successes not in (None, ""):
        try:
            return int(explicit_successes)
        except Exception:
            pass
    observed_pages = diagnostics.get("observed_page_numbers") or []
    response_count = diagnostics.get("intercepted_review_response_count")
    if response_count not in (None, ""):
        try:
            return int(response_count)
        except Exception:
            pass
    return len(observed_pages)


def _stop_reason_label(stop_reason: str) -> str:
    mapping = {
        "target_reached": "达到当前抓取目标",
        "analysis_not_ready": "评论已抓到，但分析准备未闭环",
        "scroll_not_triggered": "滚动后没有稳定触发下一批评论",
        "review_system_not_detected": "没有识别出稳定评论系统",
        "page_has_no_reviews": "页面确认没有评论",
        "site_visible_reviews_exhausted": "当前站点可见评论已经抓完",
        "invalid_url": "输入 URL 无效",
    }
    return mapping.get(stop_reason, stop_reason or "未知")


def _time_target_reached(diagnostics: dict[str, Any]) -> bool:
    stop_reason = str(diagnostics.get("stop_reason") or "").strip()
    return (
        stop_reason in {"target_reached", "time_boundary_reached", "time_range_exhausted"}
        or bool(diagnostics.get("time_boundary_reached"))
        or bool(diagnostics.get("time_range_exhausted"))
    )


def _latest_review_date(comments: list[dict[str, Any]]) -> str | None:
    dates = [str(item.get("date")) for item in comments if item.get("date")]
    if not dates:
        return None
    return max(dates)


def _oldest_review_date(comments: list[dict[str, Any]]) -> str | None:
    dates = [str(item.get("date")) for item in comments if item.get("date")]
    if not dates:
        return None
    return min(dates)


def _estimated_visible_reviews(response: dict[str, Any]) -> int | None:
    hint = (response.get("diagnostics") or {}).get("review_count_hint")
    if hint in (None, ""):
        return None
    try:
        return int(hint)
    except Exception:
        return None


def _build_task_status(response: dict[str, Any], *, collection_mode: str, target_reviews: int) -> str:
    failure_type = response.get("failure_type")
    if response.get("success"):
        return "success"
    return failure_meta(failure_type)["task_status"]


def _visible_total_label(estimated_visible_reviews: int | None, page_claimed_reviews: int | None, captured_reviews: int) -> str:
    visible_total = estimated_visible_reviews
    if visible_total in (None, ""):
        visible_total = page_claimed_reviews
    if visible_total in (None, ""):
        visible_total = captured_reviews
    return str(visible_total)


def _analysis_ready_summary(
    *,
    task_status: str,
    collection_mode: str,
    target_reached: bool,
    captured_reviews: int,
    target_reviews: int,
    estimated_visible_reviews: int | None,
    page_claimed_reviews: int | None,
    current_failure_meta: dict[str, Any],
) -> str:
    if task_status == "no_reviews":
        return "确认页面无评论，这是无评论而不是抓取失败。"
    if task_status == "failed":
        return current_failure_meta["summary"]
    visible_total = _visible_total_label(estimated_visible_reviews, page_claimed_reviews, captured_reviews)
    if collection_mode == "fixed_count":
        if target_reached:
            return (
                f"用户目标 {target_reviews} 条，当前已按要求返回 {captured_reviews} 条；"
                f"页面可见评论总量约 {visible_total} 条。"
            )
        return (
            f"用户目标 {target_reviews} 条，但当前页面真实可见评论约 {visible_total} 条，"
            f"本次如实返回 {captured_reviews} 条，这仍然算抓取成功。"
        )
    return f"当前已返回 {captured_reviews} 条真实评论；页面可见评论总量约 {visible_total} 条。"


def _node_duration_map(response: dict[str, Any]) -> dict[str, int]:
    elapsed = max(int(response.get("elapsed_ms") or 0), 600)
    page_fetch = min(max(int(elapsed * 0.65), 280), max(elapsed - 240, 280))
    return {
        "url_validation": 12,
        "task_bootstrap": 9,
        "history_lookup": 7,
        "page_fetch": page_fetch,
        "product_data_extraction": 36,
        "review_activation": 84,
        "review_continuation": max(int(elapsed * 0.22), 120),
        "result_normalization": 28,
        "completeness_check": 18,
    }


def build_running_task(
    payload: dict[str, Any],
    *,
    task_id: str,
    provider_mode: str,
    config_hash: str | None = None,
    history: dict[str, Any] | None = None,
    created_at: str | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    url = payload["url"]
    domain = clean_domain(url)
    site_id = site_id_from_url(url)
    collection_mode = str(payload.get("collection_mode", "fixed_count"))
    max_reviews = int(payload.get("max_reviews") or 20)
    pagination_mode = str(payload.get("pagination_mode", "auto"))
    render_mode = str(payload.get("render_mode", "browser_render"))
    debug_level = str(payload.get("debug_level", "standard"))
    time_range_label = str(payload.get("time_range_label", "最近一年"))
    created_at_value = created_at or iso_now()
    history_summary = deepcopy(history or {})
    collection_mode_explanation = _explain_collection_mode(collection_mode, max_reviews, time_range_label)
    product = {
        "title": None,
        "brand": None,
        "price": None,
        "original_price": None,
        "discount": None,
        "currency": None,
        "availability": None,
        "rating": None,
        "review_count": None,
        "sku": None,
        "product_id": None,
        "variants": [],
        "specs": {},
        "features": [],
        "description": None,
        "breadcrumbs": [],
        "color": None,
        "material": None,
        "dimensions": {},
        "weight": None,
        "category": None,
        "canonical_url": None,
    }
    review_completeness = {
        "captured_reviews": 0,
        "captured_count": 0,
        "target_reviews": max_reviews,
        "target_count": max_reviews,
        "target_reached": False,
        "available_exhausted": False,
        "full_crawl_reached": False,
        "full_crawl_evidence": {},
        "estimated_visible_reviews": None,
        "stop_reason": "running",
        "stop_reason_label": "后台正在执行真实抓取",
        "stop_reason_detail": "",
        "partial_reason": "",
        "page_claimed_reviews": 0,
        "declared_count": 0,
        "deduped_reviews": 0,
        "newest_review_date": None,
        "oldest_review_date": None,
        "pagination_attempts": 0,
        "pagination_successes": 0,
        "collection_mode": collection_mode,
        "collection_mode_explanation": collection_mode_explanation,
        "date_parse_uncertain": False,
        "time_range_exhaustion_uncertain": False,
        "task_result_status": None,
    }
    request_fulfillment = {
        "target_reached": False,
        "available_exhausted": False,
        "target_count": max_reviews,
        "captured_count": 0,
        "task_result_status": None,
        "limit_cap_applied": False,
    }
    raw_errors: dict[str, Any] = {}
    failure_record = None
    strategy = _build_strategy_contract(payload, provider_mode=provider_mode)

    def make_node(node_id: str) -> dict[str, Any]:
        return {
            "node_id": node_id,
            "title": NODE_TITLES[node_id],
            "status": "pending",
            "input_summary": "",
            "action_summary": "",
            "output_summary": "",
            "duration_ms": None,
            "failure": None,
            "diagnostics": {},
        }

    nodes = [make_node(node_id) for node_id in NODE_SEQUENCE]

    nodes[NODE_SEQUENCE.index("url_validation")] = {
        "node_id": "url_validation",
        "title": NODE_TITLES["url_validation"],
        "status": "success",
        "input_summary": "商品详情页 URL",
        "action_summary": "校验协议、域名和商品页特征",
        "output_summary": f"识别为 {domain} 商品详情页",
        "duration_ms": 12,
        "failure": None,
        "diagnostics": {"normalized_domain": domain, "path": urlparse(url).path or "/"},
    }
    nodes[NODE_SEQUENCE.index("task_bootstrap")] = {
        "node_id": "task_bootstrap",
        "title": NODE_TITLES["task_bootstrap"],
        "status": "success",
        "input_summary": f"{collection_mode} / {max_reviews} 条 / {debug_level}",
        "action_summary": "冻结任务配置，初始化独立调试任务",
        "output_summary": "任务已创建，正在把真实抓取交给后台线程执行",
        "duration_ms": 9,
        "failure": None,
        "diagnostics": {
            "provider_mode": provider_mode,
            "collection_mode": collection_mode,
            "pagination_mode": pagination_mode,
            "render_mode": render_mode,
        },
    }
    nodes[NODE_SEQUENCE.index("history_lookup")] = {
        "node_id": "history_lookup",
        "title": NODE_TITLES["history_lookup"],
        "status": "success",
        "input_summary": f"配置 hash {config_hash or 'unknown'}",
        "action_summary": "检查是否存在可复用历史任务",
        "output_summary": (
            f"同配置历史 {history_summary.get('matched_config_runs', 0)} 次，同站点近况 {history_summary.get('same_site_recent_runs', 0)} 次；本次继续实时抓取"
        ),
        "duration_ms": 7,
        "failure": None,
        "diagnostics": history_summary or {"cache_hit": False},
    }
    nodes[NODE_SEQUENCE.index("page_fetch")] = {
        "node_id": "page_fetch",
        "title": NODE_TITLES["page_fetch"],
        "status": "running",
        "input_summary": "商品详情页",
        "action_summary": "正在请求真实页面并等待 provider 返回第一批结果",
        "output_summary": "页面抓取已发出，等待 Docker provider 返回",
        "duration_ms": None,
        "failure": None,
        "diagnostics": {"provider_mode": provider_mode},
    }

    task = {
        "task_id": task_id,
        "site_id": site_id,
        "url": url,
        "domain": domain,
        "status": "running",
        "collection_mode": collection_mode,
        "max_reviews": max_reviews,
        "pagination_mode": pagination_mode,
        "render_mode": render_mode,
        "debug_level": debug_level,
        "time_range_label": time_range_label,
        "request": deepcopy(payload),
        "created_at": created_at_value,
        "primary_failure_type": None,
        "primary_failed_node_id": None,
        "provider_mode": provider_mode,
        "config_hash": config_hash,
        "provider_details": {"provider_mode": provider_mode},
        "history": history_summary,
        "nodes": nodes,
        "product": product,
        "product_evidence": {
            "field_sources": {},
            "missing_fields": list(PRODUCT_CORE_FIELDS),
            "missing_required_fields": list(PRODUCT_REQUIRED_FIELDS),
            "product_detail_image_only": False,
            "image_only_fields": [],
            "ocr_backlog_fields": [],
            "product_url": url,
            "confidence": None,
            "has_product_images": False,
            "raw_product_fields": {},
            "failure_category": None,
            "failure_fields": [],
            "jsonld_summary": None,
            "jsonld_truncated": False,
            "hydration_summary": None,
            "hydration_truncated": False,
            "selector_hits_summary": None,
            "selector_hits_truncated": False,
            "api_response_summary": None,
            "api_response_truncated": False,
        },
        "discovery": {
            "review_system": "running",
            "review_access_path_label": "后台已接管真实抓取，等待发现评论入口。",
            "url_has_reviews_directly": False,
            "requires_click_to_open_reviews": False,
            "requires_scroll_to_load_reviews": False,
            "uses_review_system_api": False,
            "review_iframe_detected": False,
            "review_entry_selector": None,
            "review_entry_labels": [],
            "review_iframe_count": 0,
            "has_jsonld_reviews": False,
            "has_embedded_script_data": False,
            "has_rating_only": False,
            "brand_review_risk": False,
        },
        "completeness": review_completeness,
        "review_completeness": review_completeness,
        "task_result_status": None,
        "strategy": strategy,
        "strategy_used": None,
        "review_system": "running",
        "reviews": [],
        "request_fulfillment": request_fulfillment,
        "raw_errors": raw_errors,
        "failure_record": failure_record,
        "node_diagnostics": {},
        "comments_preview": [],
        "comments": [],
    }
    events = [
        {
            "type": "task_started",
            "task_id": task_id,
            "status": "running",
            "created_at": created_at_value,
        },
        {
            "type": "task_progress",
            "task_id": task_id,
            "node_id": "page_fetch",
            "status": "running",
            "created_at": created_at_value,
            "action_summary": "后台线程已启动，真实页面抓取进行中。",
            "output_summary": "前端现在可以持续轮询事件与任务详情。",
        },
    ]
    return task, events


def build_task_from_scraper_response(
    payload: dict[str, Any],
    *,
    task_id: str,
    response: dict[str, Any],
    provider_mode: str,
    config_hash: str | None = None,
    history: dict[str, Any] | None = None,
    created_at: str | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    url = payload["url"]
    domain = clean_domain(url)
    site_id = site_id_from_url(url)
    collection_mode = str(payload.get("collection_mode", "fixed_count"))
    max_reviews = int(payload.get("max_reviews") or 20)
    pagination_mode = str(payload.get("pagination_mode", "auto"))
    render_mode = str(payload.get("render_mode", "browser_render"))
    debug_level = str(payload.get("debug_level", "standard"))
    time_range_label = str(payload.get("time_range_label", "最近一年"))
    diagnostics = deepcopy(response.get("diagnostics") or {})
    history_summary = deepcopy(history or {})
    raw_failure_type = response.get("failure_type")
    raw_failure_meta = failure_meta(raw_failure_type)
    advisory_failure_type = raw_failure_type if raw_failure_meta.get("task_status") == "success" else None
    current_failure_type = None if advisory_failure_type else raw_failure_type
    current_failure_meta = failure_meta(current_failure_type)
    provider_reviews = list(response.get("reviews") or response.get("comments") or [])
    product_url = str(response.get("product_url") or url)
    comments, filtered_review_count = _normalize_provider_reviews(provider_reviews, product_url=product_url)
    comment_count = len(comments)
    if filtered_review_count:
        diagnostics["filtered_non_product_reviews"] = filtered_review_count
    estimated_visible_reviews = _estimated_visible_reviews(response)
    if collection_mode == "fixed_count":
        target_reached = comment_count >= max_reviews
    elif collection_mode == "recent_year":
        target_reached = _time_target_reached(diagnostics)
    else:
        target_reached = bool(response.get("success")) or comment_count > 0
    stop_reason = diagnostics.get("stop_reason") or ("target_reached" if target_reached else "analysis_not_ready")
    provider_details = {
        "provider_mode": provider_mode,
        "strategy_used": response.get("strategy_used"),
        "elapsed_ms": response.get("elapsed_ms", 0),
    }
    strategy = _build_strategy_contract(payload, provider_mode=provider_mode, strategy_used=response.get("strategy_used"))
    collection_mode_explanation = _explain_collection_mode(collection_mode, max_reviews, time_range_label)
    page_claimed_reviews = _page_claimed_review_count(response, diagnostics)
    pagination_attempts = _pagination_attempts(diagnostics)
    pagination_successes = _pagination_successes(diagnostics)
    newest_review_date = _latest_review_date(comments)
    oldest_review_date = _oldest_review_date(comments)
    product, product_evidence = _build_product_contract(response, diagnostics, comment_count=comment_count)
    has_product_payload = bool(
        response.get("product")
        or response.get("product_evidence")
        or diagnostics.get("product_field_sources")
        or diagnostics.get("product_detail_image_only")
        or diagnostics.get("has_product_images")
    )
    if has_product_payload and product_evidence.get("missing_required_fields"):
        diagnostics.setdefault("product_missing_required_fields", product_evidence["missing_required_fields"])
        current_failure_type = "PRODUCT_DATA_EXTRACTION_FAILED"
        current_failure_meta = failure_meta(current_failure_type)
    failure_node_id = current_failure_meta.get("node_id")
    task_status = _build_task_status(response, collection_mode=collection_mode, target_reviews=max_reviews)
    task_result_status = _task_result_status_from_response(
        response,
        task_status=task_status,
        current_failure_type=current_failure_type or advisory_failure_type,
        current_failure_meta=current_failure_meta if current_failure_type else raw_failure_meta,
        target_reached=target_reached,
        comment_count=comment_count,
        diagnostics=diagnostics,
    )
    provider_task_result_status = response.get("task_result_status")
    if provider_task_result_status in {"success_target_reached", "success_available_exhausted", "no_product_reviews", "partial_blocked", "failed"}:
        task_result_status = str(provider_task_result_status)
    if task_result_status == "success_available_exhausted" and not _has_auditable_full_crawl_evidence(
        diagnostics,
        comment_count=comment_count,
    ):
        task_result_status = "partial_blocked"
        diagnostics["stop_reason"] = "insufficient_full_crawl_evidence"
        diagnostics["available_exhausted"] = False
        diagnostics["full_crawl_reached"] = False
    available_exhausted = task_result_status in {"success_available_exhausted", "no_product_reviews"}
    task_status = _legacy_task_status(
        task_result_status,
        primary_failure_type=current_failure_type or advisory_failure_type,
        comment_count=comment_count,
    )
    discovery_detail_lines = _build_discovery_detail_lines(diagnostics)
    extraction_detail_lines = _build_extraction_detail_lines(diagnostics)
    suspected_source_file = _suspected_source_file(current_failure_type or advisory_failure_type, diagnostics)
    review_completeness = _build_review_completeness(
        response=response,
        diagnostics=diagnostics,
        collection_mode=collection_mode,
        max_reviews=max_reviews,
        task_result_status=task_result_status,
        target_reached=target_reached,
        available_exhausted=available_exhausted,
        comment_count=comment_count,
        page_claimed_reviews=page_claimed_reviews,
        estimated_visible_reviews=estimated_visible_reviews,
        newest_review_date=newest_review_date,
        oldest_review_date=oldest_review_date,
        pagination_attempts=pagination_attempts,
        pagination_successes=pagination_successes,
        collection_mode_explanation=collection_mode_explanation,
        current_failure_meta=current_failure_meta if current_failure_type else raw_failure_meta,
    )
    raw_errors = _build_raw_errors(
        response,
        diagnostics,
        fallback_message=str(response.get("raw_error_message") or diagnostics.get("provider_error") or current_failure_meta.get("summary") or ""),
        fallback_type=str(response.get("raw_error_type") or "provider_response"),
    )
    if has_product_payload and product_evidence.get("missing_required_fields"):
        raw_errors["product_missing_required_fields"] = list(product_evidence["missing_required_fields"])
        raw_errors.setdefault(
            "exception_message",
            "required product fields missing: " + ", ".join(product_evidence["missing_required_fields"]),
        )
    request_fulfillment = _build_request_fulfillment(
        response=response,
        review_completeness=review_completeness,
        task_result_status=task_result_status,
        target_reached=target_reached,
        available_exhausted=available_exhausted,
        max_reviews=max_reviews,
    )
    failure_record = deepcopy(response.get("failure_record")) or _build_failure_record(
        failure_type=current_failure_type or advisory_failure_type,
        failure_node_id=failure_node_id,
        stop_reason=stop_reason,
        comment_count=comment_count,
        strategy_level=str(payload.get("strategy_level") or "auto"),
        created_at=created_at or iso_now(),
        raw_errors=raw_errors,
    )

    node_durations = _node_duration_map(response)
    review_system = response.get("review_system") or "unknown"
    preview_comments = deepcopy(comments)

    def make_node(node_id: str) -> dict[str, Any]:
        return {
            "node_id": node_id,
            "title": NODE_TITLES[node_id],
            "status": "pending",
            "input_summary": "",
            "action_summary": "",
            "output_summary": "",
            "duration_ms": None,
            "failure": None,
            "diagnostics": {},
        }

    nodes = [make_node(node_id) for node_id in NODE_SEQUENCE]
    failure_index = NODE_SEQUENCE.index(failure_node_id) if failure_node_id in NODE_SEQUENCE else None

    def set_node(node_id: str, *, status: str, input_summary: str, action_summary: str, output_summary: str, diagnostics_payload: dict[str, Any] | None = None, failure: dict[str, Any] | None = None) -> None:
        node = nodes[NODE_SEQUENCE.index(node_id)]
        node["status"] = status
        node["input_summary"] = input_summary
        node["action_summary"] = action_summary
        node["output_summary"] = output_summary
        node["duration_ms"] = node_durations[node_id] if status != "pending" else None
        node["diagnostics"] = diagnostics_payload or {}
        node["failure"] = failure

    if not is_valid_url(url):
        invalid_failure = failure_payload("NOT_PRODUCT_PAGE")
        set_node(
            "url_validation",
            status="failed",
            input_summary=url,
            action_summary="校验输入链接格式和域名信息",
            output_summary="当前 URL 不是有效的 http(s) 商品页链接",
            diagnostics_payload={"provider_mode": provider_mode},
            failure=invalid_failure,
        )
        for node_id in NODE_SEQUENCE[1:]:
            set_node(node_id, status="pending", input_summary="", action_summary="", output_summary="未执行")
        task = {
            "task_id": task_id,
            "site_id": site_id,
            "url": url,
            "domain": domain,
            "status": "failed",
            "collection_mode": collection_mode,
            "max_reviews": max_reviews,
            "pagination_mode": pagination_mode,
            "render_mode": render_mode,
            "debug_level": debug_level,
            "time_range_label": time_range_label,
            "request": deepcopy(payload),
            "created_at": created_at or iso_now(),
            "primary_failure_type": "NOT_PRODUCT_PAGE",
            "primary_failed_node_id": "url_validation",
            "provider_mode": provider_mode,
            "config_hash": config_hash,
            "history": history_summary,
            "nodes": nodes,
            "product": product,
            "product_evidence": product_evidence,
            "discovery": {
                "review_system": "unknown",
                "review_access_path_label": "无效 URL，未进入评论探测。",
                "url_has_reviews_directly": False,
                "requires_click_to_open_reviews": False,
                "requires_scroll_to_load_reviews": False,
                "uses_review_system_api": False,
                "review_iframe_detected": False,
                "review_entry_selector": None,
                "review_entry_labels": [],
                "review_iframe_count": 0,
                "has_jsonld_reviews": False,
                "has_embedded_script_data": False,
                "has_rating_only": False,
                "brand_review_risk": False,
            },
            "completeness": {
                **review_completeness,
                "stop_reason": "invalid_url",
                "stop_reason_label": _stop_reason_label("invalid_url"),
                "stop_reason_detail": failure_meta("NOT_PRODUCT_PAGE")["summary"],
                "task_result_status": "failed",
            },
            "review_completeness": {
                **review_completeness,
                "stop_reason": "invalid_url",
                "stop_reason_label": _stop_reason_label("invalid_url"),
                "stop_reason_detail": failure_meta("NOT_PRODUCT_PAGE")["summary"],
                "task_result_status": "failed",
            },
            "task_result_status": "failed",
            "strategy": strategy,
            "strategy_used": None,
            "review_system": "unknown",
            "reviews": [],
            "request_fulfillment": {
                **request_fulfillment,
                "task_result_status": "failed",
            },
            "raw_errors": {},
            "failure_record": _build_failure_record(
                failure_type="NOT_PRODUCT_PAGE",
                failure_node_id="url_validation",
                stop_reason="invalid_url",
                comment_count=0,
                strategy_level=str(payload.get("strategy_level") or "auto"),
                created_at=created_at or iso_now(),
            ),
            "node_diagnostics": {},
            "comments_preview": [],
            "comments": [],
        }
        return task, build_events_from_task(task)

    set_node(
        "url_validation",
        status="success",
        input_summary="商品详情页 URL",
        action_summary="校验协议、域名和商品页特征",
        output_summary=f"识别为 {domain} 商品详情页",
        diagnostics_payload={"normalized_domain": domain, "path": urlparse(url).path or "/"},
    )
    set_node(
        "task_bootstrap",
        status="success",
        input_summary=f"{collection_mode} / {max_reviews} 条 / {debug_level}",
        action_summary="冻结任务配置，初始化 8 节点和 Docker provider 执行上下文",
        output_summary="任务配置已锁定，已准备调用独立 Docker 爬虫 provider",
        diagnostics_payload={**provider_details, "collection_mode": collection_mode, "pagination_mode": pagination_mode, "render_mode": render_mode},
    )
    set_node(
        "history_lookup",
        status="success",
        input_summary=f"配置 hash {config_hash or 'unknown'}",
        action_summary="检查是否存在可复用历史任务",
        output_summary=(
            f"同配置历史 {history_summary.get('matched_config_runs', 0)} 次，同站点近况 {history_summary.get('same_site_recent_runs', 0)} 次；本次直接实时抓取"
        ),
        diagnostics_payload=history_summary or {"cache_hit": False},
    )

    page_fetch_status = "failed" if failure_node_id == "page_fetch" else "success"
    set_node(
        "page_fetch",
        status=page_fetch_status,
        input_summary="商品详情页",
        action_summary="通过 Docker provider 请求页面并准备评论探测",
        output_summary=(
            "页面抓取失败，未拿到稳定页面结果"
            if page_fetch_status == "failed"
            else (
                f"页面可访问，抓取策略 {response.get('strategy_used') or 'unknown'}，耗时 {response.get('elapsed_ms', 0)} ms"
                + (
                    f"，页面加载 {diagnostics.get('page_load_ms')} ms，浏览器等待 {diagnostics.get('browser_wait_ms')} ms"
                    if diagnostics.get("page_load_ms") is not None or diagnostics.get("browser_wait_ms") is not None
                    else ""
                )
            )
        ),
        diagnostics_payload={
            "provider_mode": provider_mode,
            "strategy_used": response.get("strategy_used"),
            "elapsed_ms": response.get("elapsed_ms", 0),
            "provider_error": diagnostics.get("provider_error"),
            "raw_error_type": response.get("raw_error_type"),
            "raw_error_message": response.get("raw_error_message"),
            "block_signals_present": diagnostics.get("block_signals_present"),
            "page_load_ms": diagnostics.get("page_load_ms"),
            "browser_wait_ms": diagnostics.get("browser_wait_ms"),
            "dns_ms": diagnostics.get("dns_ms"),
            "http_first_byte_ms": diagnostics.get("http_first_byte_ms"),
            "suspected_source_file": suspected_source_file,
            "advisory_failure_type": advisory_failure_type,
        },
        failure=failure_payload(current_failure_type) if page_fetch_status == "failed" else None,
    )

    if failure_index is not None and failure_index <= NODE_SEQUENCE.index("page_fetch"):
        for node_id in NODE_SEQUENCE[NODE_SEQUENCE.index("product_data_extraction"):]:
            set_node(node_id, status="pending", input_summary="", action_summary="", output_summary="未执行")
    else:
        set_node(
            "product_data_extraction",
            status="failed" if failure_node_id == "product_data_extraction" else "success",
            input_summary="商品详情页 DOM + provider 页面上下文",
            action_summary="抽取标题、品牌、价格、SKU 和商品结构化字段，并记录字段来源证据",
            output_summary=(
                current_failure_meta["summary"]
                if failure_node_id == "product_data_extraction"
                else (
                    f"已抽取商品字段 {len([field for field in PRODUCT_CORE_FIELDS if product.get(field) not in (None, '', [], {})])} 项"
                    + (f"，缺失 {', '.join(product_evidence['missing_fields'])}" if product_evidence["missing_fields"] else "")
                )
            ),
            diagnostics_payload={
                "product_url": response.get("product_url") or url,
                "has_product_payload": bool(response.get("product")),
                "field_sources": product_evidence["field_sources"],
                "missing_fields": product_evidence["missing_fields"],
                "product_detail_image_only": product_evidence["product_detail_image_only"],
                "advisory_failure_type": advisory_failure_type,
            },
            failure=failure_payload(current_failure_type) if failure_node_id == "product_data_extraction" else None,
        )
        if failure_index is not None and failure_index <= NODE_SEQUENCE.index("product_data_extraction"):
            for node_id in NODE_SEQUENCE[NODE_SEQUENCE.index("review_activation"):]:
                set_node(node_id, status="pending", input_summary="", action_summary="", output_summary="未执行")
        else:
            detection_status = "failed" if failure_node_id == "review_activation" else "success"
            set_node(
                "review_activation",
                status=detection_status,
                input_summary="HTML + network hints + script tags",
                action_summary="识别评论系统、评论入口和加载方式",
                output_summary=(
                    "未识别出稳定评论系统，无法进入评论提取"
                    if detection_status == "failed"
                    else (
                        f"识别为 {review_system}"
                        + (("；" + "；".join(discovery_detail_lines)) if discovery_detail_lines else "")
                    )
                ),
                diagnostics_payload={
                    "review_system": review_system,
                    "requires_click": bool(diagnostics.get("clicked_review_entry")),
                    "requires_scroll": bool(diagnostics.get("scroll_required") or diagnostics.get("waterfall_scroll_required")),
                    "uses_review_api": bool(diagnostics.get("intercepted_api_urls")),
                    "review_container_selector": diagnostics.get("review_container_selector"),
                    "review_container_candidates": diagnostics.get("review_container_candidates"),
                    "iframe_review_hints": diagnostics.get("iframe_review_hints"),
                    "review_click_trace": diagnostics.get("review_click_trace"),
                    "click_entry_labels": diagnostics.get("click_entry_labels"),
                    "review_entry_selectors": diagnostics.get("review_entry_selectors"),
                    "review_target_selectors": diagnostics.get("review_target_selectors"),
                    "config_source": diagnostics.get("config_source"),
                    "config_fields": diagnostics.get("config_fields"),
                    "review_iframe_detected": diagnostics.get("review_iframe_detected"),
                    "review_iframe_count": diagnostics.get("review_iframe_count"),
                    "field_sources": diagnostics.get("field_sources"),
                    "suspected_source_file": suspected_source_file,
                    "advisory_failure_type": advisory_failure_type,
                },
                failure=failure_payload(current_failure_type) if detection_status == "failed" else None,
            )
            if failure_index is not None and failure_index <= NODE_SEQUENCE.index("review_activation"):
                for node_id in NODE_SEQUENCE[NODE_SEQUENCE.index("review_continuation"):]:
                    set_node(node_id, status="pending", input_summary="", action_summary="", output_summary="未执行")
            else:
                extraction_status = "failed" if failure_node_id == "review_continuation" else "success"
                extraction_output = (
                "当前商品没有可提取的真实评论正文"
                if current_failure_type == "NO_PRODUCT_REVIEWS_AVAILABLE"
                else f"抓到 {comment_count} 条评论"
                if extraction_status == "success"
                else current_failure_meta["summary"]
                )
                set_node(
                    "review_continuation",
                    status=extraction_status,
                    input_summary=f"{review_system} + 当前商品上下文",
                    action_summary="提取评论正文、评分、时间、分页增量和商品级过滤结果",
                    output_summary=extraction_output,
                    diagnostics_payload={
                        "api_used": bool(diagnostics.get("intercepted_api_urls")),
                        "pagination_detected": bool(diagnostics.get("pagination_detected") or diagnostics.get("next_page_selector")),
                        "next_page_url": diagnostics.get("next_page_url"),
                        "pagination_error": diagnostics.get("pagination_error"),
                        "load_more_selector": diagnostics.get("load_more_selector"),
                        "load_more_error": diagnostics.get("load_more_error"),
                        "cursor_error": diagnostics.get("cursor_error"),
                        "captured_reviews": comment_count,
                        "time_range_label": time_range_label,
                        "collection_mode_explanation": collection_mode_explanation,
                        "review_count_hint": diagnostics.get("review_count_hint"),
                        "stop_reason": diagnostics.get("stop_reason"),
                        "intercepted_api_urls": diagnostics.get("intercepted_api_urls"),
                        "intercepted_review_response_count": diagnostics.get("intercepted_review_response_count"),
                        "scroll_trace": diagnostics.get("scroll_trace"),
                        "scroll_depth_attempts": diagnostics.get("scroll_depth_attempts"),
                        "scroll_wait_total_ms": diagnostics.get("scroll_wait_total_ms"),
                        "last_scroll_ratio": diagnostics.get("last_scroll_ratio"),
                        "review_click_attempts": diagnostics.get("review_click_attempts"),
                        "review_click_actions": diagnostics.get("review_click_actions"),
                        "pagination_param_keys": diagnostics.get("pagination_param_keys"),
                        "observed_page_numbers": diagnostics.get("observed_page_numbers"),
                        "observed_offsets": diagnostics.get("observed_offsets"),
                        "observed_limits": diagnostics.get("observed_limits"),
                        "pagination_depth_observed": diagnostics.get("pagination_depth_observed"),
                        "cursor_pagination_detected": diagnostics.get("cursor_pagination_detected"),
                        "cursor_param_keys": diagnostics.get("cursor_param_keys"),
                        "pagination_param_samples": diagnostics.get("pagination_param_samples"),
                        "filtered_non_product_reviews": diagnostics.get("filtered_non_product_reviews"),
                        "config_source": diagnostics.get("config_source"),
                        "config_fields": diagnostics.get("config_fields"),
                        "field_sources": diagnostics.get("field_sources"),
                        "suspected_source_file": suspected_source_file,
                        "advisory_failure_type": advisory_failure_type,
                        **_source_params(diagnostics),
                    },
                    failure=failure_payload(current_failure_type) if extraction_status == "failed" else None,
                )
                if extraction_detail_lines:
                    node = nodes[NODE_SEQUENCE.index("review_continuation")]
                    node["output_summary"] = extraction_output + "；" + "；".join(extraction_detail_lines)
                if failure_index is not None and failure_index <= NODE_SEQUENCE.index("review_continuation"):
                    for node_id in NODE_SEQUENCE[NODE_SEQUENCE.index("result_normalization"):]:
                        set_node(node_id, status="pending", input_summary="", action_summary="", output_summary="未执行")
                else:
                    normalization_status = "failed" if failure_node_id == "result_normalization" else "success"
                    set_node(
                        "result_normalization",
                        status=normalization_status,
                        input_summary="原始评论 payload",
                        action_summary="去重、字段映射、正文有效性和商品级归属判定",
                        output_summary=(
                            current_failure_meta["summary"]
                            if normalization_status == "failed"
                            else f"保留 {comment_count} 条可分析评论"
                        ),
                        diagnostics_payload={
                            "deduped_reviews": comment_count,
                            "capture_success": bool(response.get("success")),
                            "advisory_failure_type": advisory_failure_type,
                        },
                        failure=failure_payload(current_failure_type) if normalization_status == "failed" else None,
                    )
                    analysis_status = "failed" if failure_node_id == "completeness_check" else "success"
                    analysis_output = _analysis_ready_summary(
                        task_status=task_status,
                        collection_mode=collection_mode,
                        target_reached=target_reached,
                        captured_reviews=comment_count,
                        target_reviews=max_reviews,
                        estimated_visible_reviews=estimated_visible_reviews,
                        page_claimed_reviews=page_claimed_reviews,
                        current_failure_meta=current_failure_meta,
                    )
                    set_node(
                        "completeness_check",
                        status=analysis_status,
                        input_summary=f"已抓评论 + 当前目标 {max_reviews} 条",
                        action_summary="判断是否抓全、是否达到当前任务目标、是否可进入分析",
                        output_summary=analysis_output,
                        diagnostics_payload={
                            "captured_reviews": comment_count,
                            "target_reviews": max_reviews,
                            "target_reached": target_reached,
                            "stop_reason": stop_reason,
                            "collection_mode": collection_mode,
                            "collection_mode_explanation": collection_mode_explanation,
                            "estimated_visible_reviews": estimated_visible_reviews,
                            "page_claimed_reviews": page_claimed_reviews,
                            "advisory_failure_type": advisory_failure_type,
                        },
                        failure=failure_payload(current_failure_type) if analysis_status == "failed" else None,
                    )

    task = {
        "task_id": task_id,
        "site_id": site_id,
        "url": url,
        "domain": domain,
        "status": task_status,
        "collection_mode": collection_mode,
        "max_reviews": max_reviews,
        "pagination_mode": pagination_mode,
        "render_mode": render_mode,
        "debug_level": debug_level,
        "time_range_label": time_range_label,
        "request": deepcopy(payload),
        "created_at": created_at or iso_now(),
        "primary_failure_type": current_failure_type,
        "primary_failed_node_id": failure_node_id,
        "provider_mode": provider_mode,
        "config_hash": config_hash,
        "provider_details": provider_details,
        "history": history_summary,
        "nodes": nodes,
        "product": product,
        "product_evidence": product_evidence,
        "discovery": {
            "review_system": review_system,
            "review_access_path_label": _review_access_label(diagnostics),
            "url_has_reviews_directly": bool(diagnostics.get("review_container_selector")),
            "requires_click_to_open_reviews": bool(diagnostics.get("clicked_review_entry")),
            "requires_scroll_to_load_reviews": bool(diagnostics.get("scroll_required") or diagnostics.get("waterfall_scroll_required")),
            "uses_review_system_api": bool(diagnostics.get("intercepted_api_urls")),
            "review_iframe_detected": bool(diagnostics.get("review_iframe_detected")),
            "review_iframe_count": diagnostics.get("review_iframe_count") or 0,
            "review_entry_selector": _review_entry_selector(diagnostics),
            "review_entry_labels": diagnostics.get("click_entry_labels") or [],
            "has_jsonld_reviews": _has_json_ld_reviews(diagnostics),
            "has_embedded_script_data": _has_embedded_script_data(diagnostics),
            "has_rating_only": current_failure_type == "RATING_ONLY",
            "brand_review_risk": _brand_review_risk(diagnostics) or current_failure_type == "BRAND_REVIEWS_ONLY",
        },
        "completeness": review_completeness,
        "review_completeness": review_completeness,
        "task_result_status": task_result_status,
        "strategy": strategy,
        "strategy_used": response.get("strategy_used"),
        "review_system": review_system,
        "reviews": preview_comments,
        "request_fulfillment": request_fulfillment,
        "raw_errors": raw_errors,
        "failure_record": failure_record,
        "node_diagnostics": deepcopy(diagnostics.get("node_diagnostics") or {}),
        "comments_preview": preview_comments,
        "comments": preview_comments,
    }
    return task, build_events_from_task(task)


def build_events_from_task(task: dict[str, Any]) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = [
        {
            "type": "task_started",
            "task_id": task["task_id"],
            "status": "running",
            "created_at": task["created_at"],
        }
    ]
    started_at = datetime.now(timezone.utc)
    elapsed_cursor = 0
    for node in task["nodes"]:
        if node["status"] == "pending":
            break
        node_started = (started_at + timedelta(milliseconds=elapsed_cursor)).replace(microsecond=0).isoformat() + "Z"
        base = {
            "task_id": task["task_id"],
            "node_id": node["node_id"],
            "started_at": node_started,
            "input_summary": node["input_summary"],
            "action_summary": node["action_summary"],
        }
        events.append({"type": "node_started", "status": "running", **base})
        duration_ms = int(node.get("duration_ms") or 0)
        elapsed_cursor += max(duration_ms, 1)
        ended_at = (started_at + timedelta(milliseconds=elapsed_cursor)).replace(microsecond=0).isoformat() + "Z"
        events.append(
            {
                "type": "node_failed" if node["status"] == "failed" else "node_completed",
                "status": node["status"],
                "ended_at": ended_at,
                "duration_ms": node.get("duration_ms"),
                "output_summary": node["output_summary"],
                "failure": node.get("failure"),
                "diagnostics": node.get("diagnostics"),
                **base,
            }
        )
        if node["status"] == "failed":
            break
    events.append(
        {
            "type": "task_completed" if task["status"] in {"success", "partial_success", "no_reviews"} else "task_failed",
            "task_id": task["task_id"],
            "status": task["status"],
            "primary_failure_type": task.get("primary_failure_type"),
            "primary_failed_node_id": task.get("primary_failed_node_id"),
            "completed_at": iso_now(),
        }
    )
    return events
