from __future__ import annotations

from copy import deepcopy
from typing import Any


ACTIVE_ROLLOUT = {
    "rollout_id": "activation-hard-core-3",
    "title": "评论区激活 / 商品级参数补全攻坚",
    "subtitle": "第一批难站子集，先收紧评论入口识别、商品级参数来源、误判无评论的问题。",
    "source_subset_file": "docs/testsets/hard-site-rollout.md",
    "source_baseline_file": "docs/testsets/active-testset-derived.md",
    "status_rule": "不到最后不跑 45 站全量；先闭环当前 3 个代表样本，再扩到同策略剩余样本。",
    "strategy_summary": {
        "strategy_id": "site_browser_activation_and_config_probe",
        "goal": "确认评论是否需要点击/iframe/滚动后才出现，并区分真正无评论与评论入口未识别。",
        "backend_focus": [
            "把评论入口未识别、非评论接口噪音、商品级参数缺失拆开，不再一律落成无评论。",
            "保留 click/scroll/iframe/api/config 证据链，让失败原因能落到源码层。",
            "优先让 Citysports / Thuma / Inwerk 这类浏览器兜底难站先能解释清楚卡点。",
        ],
        "frontend_focus": [
            "把当前攻坚子集、样本级状态、预期 vs 实际、验收进度直接挂到主界面。",
            "每个样本都能看到当前 URL 是否直出评论、是否需要点击、是否有 iframe、是否截到评论接口。",
            "失败时直接显示当前更像是入口未识别、参数缺失、非评论接口干扰，还是站点真无评论。",
        ],
    },
    "acceptance_checklist": [
        {
            "id": "entry-evidence",
            "label": "评论入口证据链可见",
            "detail": "前端能看到是否直出评论、是否点击评论按钮、iframe 线索、滚动轨迹和评论目标 selector。",
        },
        {
            "id": "failure-split",
            "label": "无评论与激活失败拆开",
            "detail": "像 Thuma / Inwerk 这种当前没有评论证据的样本，不能只给“无评论”，要能看见缺的是入口识别还是商品级参数。",
        },
        {
            "id": "config-source",
            "label": "接口参数来源可追踪",
            "detail": "如果识别到评论系统，前端要显示 config_source、field_sources、接口参数键和值来源。",
        },
        {
            "id": "subset-lockstep",
            "label": "前后端同一子集同步推进",
            "detail": "当前 UI 显示的就是本轮后端实际攻坚子集，不再出现前端展示和后端执行脱节。",
        },
    ],
    "samples": [
        {
            "sample_id": "browser-thuma-001",
            "site_id": "chuang-thuma",
            "brand": "Thuma",
            "category": "床",
            "product_url": "https://www.thuma.co/en-CA/products/classic-nightstand-legs",
            "expected_group": "BROWSER_FALLBACK_FAILED",
            "priority": "P0",
            "stage": "core",
            "why_hard": "页面会滚动出很多非评论接口，但当前没有命中稳定评论容器，也没有拿到商品级评论参数。",
            "target_fix": "区分“真无评论”与“没有识别出评论系统/入口”，避免被误判成 NO_PRODUCT_REVIEWS_AVAILABLE。",
        },
        {
            "sample_id": "browser-citysports-001",
            "site_id": "zou-bu-ji-citysports",
            "brand": "CITYSPORTS",
            "category": "走步机",
            "product_url": "https://www.city-sports.eu/products/citysports-treadmill-wp8-cs-wp8",
            "expected_group": "BROWSER_FALLBACK_FAILED",
            "priority": "P0",
            "stage": "core",
            "why_hard": "站点能识别出 loox 线索，但当前只拦到 comment-config 之类接口，没有商品级评论接口参数。",
            "target_fix": "把“系统已识别但商品级参数没提出来”的情况前端直接展示出来，后端再补 config extraction。",
        },
        {
            "sample_id": "browser-inwerk-001",
            "site_id": "sheng-jiang-zhuo-inwerk",
            "brand": "Inwerk",
            "category": "升降桌",
            "product_url": "https://www.inwerk-bueromoebel.de/alle-bueromoebel/buerotische/arbeitsplatz/hoehenverstellbare-schreibtische/12633/hoehenverstellbarer-schreibtisch-ecolift-weiss",
            "expected_group": "BROWSER_FALLBACK_FAILED",
            "priority": "P0",
            "stage": "core",
            "why_hard": "当前没有评论接口、没有点击轨迹、没有评论容器，但浏览器兜底已经做了滚动尝试。",
            "target_fix": "把“滚动已尝试但仍无评论证据”的状态独立展示，不和站点真无评论混在一起。",
        },
        {
            "sample_id": "browser-thuma-002",
            "site_id": "chuang-thuma",
            "brand": "Thuma",
            "category": "床",
            "product_url": "https://www.thuma.co/products/nest-nightstand",
            "expected_group": "SUCCESS_ALL",
            "priority": "P1",
            "stage": "followup",
            "why_hard": "同站对照样本，用来验证策略修复后是否能迁移到成功样本。",
            "target_fix": "修复核心链路后再回归，防止只对单 URL 打补丁。",
        },
        {
            "sample_id": "browser-thuma-003",
            "site_id": "chuang-thuma",
            "brand": "Thuma",
            "category": "床",
            "product_url": "https://www.thuma.co/en-CA/products/classic-nightstand",
            "expected_group": "SUCCESS_ALL",
            "priority": "P1",
            "stage": "followup",
            "why_hard": "同站第二个对照样本，用来验证入口识别/评论系统识别的泛化。",
            "target_fix": "避免只在单个页面路径上成功，保证同站同策略可复用。",
        },
        {
            "sample_id": "browser-citysports-002",
            "site_id": "zou-bu-ji-citysports",
            "brand": "CITYSPORTS",
            "category": "走步机",
            "product_url": "https://www.city-sports.eu/products/uk-only-citysports-treadmill-wp8-cs-wp8",
            "expected_group": "BROWSER_FALLBACK_FAILED",
            "priority": "P1",
            "stage": "followup",
            "why_hard": "同站地区/路径差异样本，用来验证是否存在地区化评论配置差异。",
            "target_fix": "修复后用来验证 comment-config 之外是否还能提取商品级评论参数。",
        },
        {
            "sample_id": "browser-citysports-003",
            "site_id": "zou-bu-ji-citysports",
            "brand": "CITYSPORTS",
            "category": "走步机",
            "product_url": "https://www.city-sports.eu/products/citysports-foldable-walking-treadmill-cs-wp3",
            "expected_group": "SUCCESS_ALL",
            "priority": "P1",
            "stage": "followup",
            "why_hard": "同站成功对照样本，用来验证策略修复后不会把可抓样本搞坏。",
            "target_fix": "作为回归控制样本，观察修复是否引入新误伤。",
        },
        {
            "sample_id": "browser-inwerk-002",
            "site_id": "sheng-jiang-zhuo-inwerk",
            "brand": "Inwerk",
            "category": "升降桌",
            "product_url": "https://www.inwerk-bueromoebel.de/alle-bueromoebel/buerotische/arbeitsplatz/hoehenverstellbare-schreibtische/12243/aktion-hoehenverstellbarer-schreibtisch-pro-300",
            "expected_group": "ANTI_BOT_OR_BLOCKED",
            "priority": "P1",
            "stage": "followup",
            "why_hard": "同站但历史上更偏反爬，验证浏览器激活修复完成后是否还有反爬问题单独存在。",
            "target_fix": "把激活问题和反爬问题拆成两个独立 failure bucket。",
        },
        {
            "sample_id": "browser-inwerk-003",
            "site_id": "sheng-jiang-zhuo-inwerk",
            "brand": "Inwerk",
            "category": "升降桌",
            "product_url": "https://www.inwerk-bueromoebel.de/alle-bueromoebel/buerotische/arbeitsplatz/hoehenverstellbare-schreibtische/12436/aktion-hoehenverstellbarer-schreibtisch-masterlift-2/weiss-mit-akustiktischplatte-1600-x-800",
            "expected_group": "ANTI_BOT_OR_BLOCKED",
            "priority": "P1",
            "stage": "followup",
            "why_hard": "同站第二个反爬对照样本，避免把不同难度混为一谈。",
            "target_fix": "待核心 3 样本闭环后，再进入反爬分支测试集。",
        },
    ],
}


def _normalize_url(url: str) -> str:
    return (url or "").strip().rstrip("/")


def _latest_tasks_by_url(repository: Any, urls: list[str]) -> dict[str, dict[str, Any]]:
    if not hasattr(repository, "list_tasks"):
        return {}
    lookup_urls = {_normalize_url(url) for url in urls}
    limit = max(200, min(1000, len(lookup_urls) * 5))
    tasks = repository.list_tasks(limit=limit)
    latest_by_url: dict[str, dict[str, Any]] = {}
    for task in tasks:
        normalized_url = _normalize_url(str(task.get("url") or ""))
        if normalized_url in lookup_urls and normalized_url not in latest_by_url:
            latest_by_url[normalized_url] = task
    return latest_by_url


def _latest_task_for_url(
    repository: Any,
    url: str,
    latest_by_url: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    normalized_url = _normalize_url(url)
    if normalized_url in latest_by_url:
        return latest_by_url[normalized_url]
    if hasattr(repository, "list_tasks"):
        return None
    return repository.find_latest_task_for_url(normalized_url)


def _sample_match(expected_group: str, latest_task: dict[str, Any] | None) -> bool:
    if not latest_task:
        return False
    if expected_group == "SUCCESS_ALL":
        return latest_task.get("status") == "success"
    return latest_task.get("primary_failure_type") == expected_group


def _sample_actual_label(latest_task: dict[str, Any] | None) -> str:
    if not latest_task:
        return "未验证"
    failure_type = latest_task.get("primary_failure_type")
    if failure_type:
        return str(failure_type)
    return str(latest_task.get("status") or "unknown")


def _rollout_checklist_status(samples: list[dict[str, Any]]) -> list[dict[str, Any]]:
    verified = sum(1 for item in samples if item["match_state"] == "matched")
    executed = sum(1 for item in samples if item["latest_task"] is not None)
    total = len([item for item in samples if item["stage"] == "core"])
    outputs = []
    for checklist in ACTIVE_ROLLOUT["acceptance_checklist"]:
        status = "pending"
        progress = f"{verified}/{total}"
        if checklist["id"] == "subset-lockstep" and executed > 0:
            status = "in_progress"
            progress = f"{executed}/{total}"
        if verified == total and total > 0:
            status = "completed"
            progress = f"{verified}/{total}"
        outputs.append({**checklist, "status": status, "progress": progress})
    return outputs


def build_active_rollout(repository: Any) -> dict[str, Any]:
    rollout = deepcopy(ACTIVE_ROLLOUT)
    samples: list[dict[str, Any]] = []
    matched = 0
    mismatched = 0
    executed = 0
    core_total = 0
    core_matched = 0
    latest_by_url = _latest_tasks_by_url(
        repository,
        [sample["product_url"] for sample in rollout["samples"]],
    )

    for sample in rollout["samples"]:
        latest_task = _latest_task_for_url(repository, sample["product_url"], latest_by_url)
        if latest_task:
            executed += 1
        if sample["stage"] == "core":
            core_total += 1
        match_state = "pending"
        if latest_task:
            if _sample_match(sample["expected_group"], latest_task):
                match_state = "matched"
                matched += 1
                if sample["stage"] == "core":
                    core_matched += 1
            else:
                match_state = "mismatched"
                mismatched += 1

        samples.append(
            {
                **sample,
                "expected_label": sample["expected_group"],
                "actual_label": _sample_actual_label(latest_task),
                "match_state": match_state,
                "latest_task": latest_task,
            }
        )

    rollout["samples"] = samples
    rollout["summary"] = {
        "total_samples": len(samples),
        "core_samples": core_total,
        "executed_samples": executed,
        "matched_samples": matched,
        "mismatched_samples": mismatched,
        "pending_samples": len(samples) - executed,
        "core_progress": f"{core_matched}/{core_total}" if core_total else "0/0",
    }
    rollout["acceptance_checklist"] = _rollout_checklist_status(samples)
    return rollout


def _frontend_rollout_status(sample: dict[str, Any], latest_task: dict[str, Any] | None) -> str:
    if not latest_task:
        return "pending"
    if sample["match_state"] == "matched":
        return "matched"
    if latest_task.get("status") == "failed":
        return "failed"
    return "mismatch"


def _build_sample_failures(latest_task: dict[str, Any] | None, expected_state: str) -> list[dict[str, Any]]:
    if not latest_task:
        return []
    failure = latest_task.get("primary_failure_type")
    if not failure:
        return []
    task_nodes = latest_task.get("nodes") or []
    failed_node = None
    for node in task_nodes:
        if node.get("node_id") == latest_task.get("primary_failed_node_id"):
            failed_node = node
            break
    failure_info = (failed_node or {}).get("failure") or {}
    return [
        {
            "failure_type": str(failure),
            "summary": str(failure_info.get("summary") or "当前结果与该样本预期不一致。"),
            "expected_state": expected_state,
            "actual_state": _sample_actual_label(latest_task),
            "node_id": latest_task.get("primary_failed_node_id"),
            "suggestion": failure_info.get("suggestion"),
        }
    ]


def build_task_rollout_payload(repository: Any) -> dict[str, Any]:
    rollout = build_active_rollout(repository)
    checklist_status_map = {
        "pending": "todo",
        "in_progress": "in_progress",
        "completed": "done",
    }
    samples = []
    for sample in rollout["samples"]:
        latest_task = sample.get("latest_task")
        samples.append(
            {
                "sample_id": sample["sample_id"],
                "site_label": f"{sample['brand']} / {sample['site_id']}",
                "url": sample["product_url"],
                "status": _frontend_rollout_status(sample, latest_task),
                "subset_bucket": sample["stage"],
                "strategy_label": rollout["strategy_summary"]["strategy_id"],
                "expected_state": sample["expected_label"],
                "actual_state": sample["actual_label"],
                "expected_reviews": None,
                "actual_reviews": ((latest_task or {}).get("completeness") or {}).get("captured_reviews"),
                "notes": sample["why_hard"],
                "failures": _build_sample_failures(latest_task, sample["expected_label"]),
            }
        )
    return {
        "subset_name": rollout["title"],
        "subset_version": rollout["rollout_id"],
        "strategy_summary": rollout["strategy_summary"]["goal"],
        "owner_note": rollout["status_rule"],
        "active_site_count": len({sample["site_id"] for sample in rollout["samples"]}),
        "samples_total": rollout["summary"]["total_samples"],
        "samples_passing": rollout["summary"]["matched_samples"],
        "samples_needing_review": rollout["summary"]["pending_samples"] + rollout["summary"]["mismatched_samples"],
        "acceptance_checklist": [
            {
                "item_id": item["id"],
                "label": item["label"],
                "status": checklist_status_map.get(item["status"], "blocked"),
                "detail": f"{item['detail']} 当前进度 {item['progress']}。",
            }
            for item in rollout["acceptance_checklist"]
        ],
        "samples": samples,
    }
