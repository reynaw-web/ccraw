from __future__ import annotations

from pathlib import Path
import sys
import unittest


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from task_contract import build_running_task, build_task_from_scraper_response, normalize_task_create_payload


class TaskNodeContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.normalized = normalize_task_create_payload(
            {
                "url": "https://example.com/products/desk-pro",
                "review_mode": "count",
                "review_limit": 5,
            }
        )

    def test_running_task_uses_product_and_review_node_sequence(self) -> None:
        task, _events = build_running_task(
            self.normalized,
            task_id="task-0001",
            provider_mode="docker",
        )

        self.assertEqual(
            [node["node_id"] for node in task["nodes"]],
            [
                "url_validation",
                "task_bootstrap",
                "history_lookup",
                "page_fetch",
                "product_data_extraction",
                "review_activation",
                "review_continuation",
                "result_normalization",
                "completeness_check",
            ],
        )

    def test_review_activation_failures_map_to_new_node_id(self) -> None:
        task, _events = build_task_from_scraper_response(
            self.normalized,
            task_id="task-0001",
            response={
                "success": False,
                "failure_type": "REVIEW_SYSTEM_NOT_DETECTED",
                "strategy_used": "browser_render",
                "review_system": "unknown",
                "elapsed_ms": 1200,
                "product_url": self.normalized["url"],
                "comments_count": 0,
                "comments": [],
                "diagnostics": {"stop_reason": "review_system_not_detected"},
            },
            provider_mode="docker",
        )

        self.assertEqual(task["primary_failed_node_id"], "review_activation")
        self.assertEqual(task["nodes"][-1]["node_id"], "completeness_check")


if __name__ == "__main__":
    unittest.main()
