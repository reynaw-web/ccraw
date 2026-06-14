from __future__ import annotations

from pathlib import Path
import sys
import unittest


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import rollout


class RolloutTaskIndexTests(unittest.TestCase):
    def test_active_rollout_builds_latest_task_index_from_one_task_scan(self) -> None:
        sample_url = rollout.ACTIVE_ROLLOUT["samples"][0]["product_url"]
        repository = BulkTaskRepository(
            [
                {
                    "task_id": "task-0001",
                    "url": sample_url,
                    "status": "failed",
                    "primary_failure_type": "BROWSER_FALLBACK_FAILED",
                    "primary_failed_node_id": "review_continuation",
                    "created_at": "2026-06-14T00:00:00Z",
                    "completeness": {"captured_reviews": 0},
                    "nodes": [],
                }
            ]
        )

        payload = rollout.build_active_rollout(repository)

        self.assertEqual(repository.list_calls, 1)
        self.assertEqual(repository.find_calls, 0)
        self.assertEqual(payload["samples"][0]["latest_task"]["task_id"], "task-0001")
        self.assertEqual(payload["summary"]["executed_samples"], 1)


class BulkTaskRepository:
    def __init__(self, tasks: list[dict[str, object]]) -> None:
        self.tasks = tasks
        self.list_calls = 0
        self.find_calls = 0

    def list_tasks(self, *, limit: int = 20) -> list[dict[str, object]]:
        self.list_calls += 1
        return self.tasks[:limit]

    def find_latest_task_for_url(self, url: str) -> None:
        self.find_calls += 1
        raise AssertionError("build_active_rollout should bulk-index tasks instead of per-sample lookups")


if __name__ == "__main__":
    unittest.main()
