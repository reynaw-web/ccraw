from __future__ import annotations

import os
from pathlib import Path
import sys
import unittest


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from storage import RedisTaskRepository
from task_contract import build_running_task, normalize_task_create_payload


REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/15")


class RequestPersistenceTests(unittest.TestCase):
    def test_request_is_persisted_and_restored(self) -> None:
        normalized = normalize_task_create_payload(
            {
                "url": "https://example.com/products/desk-pro",
                "crawl_target": "product_and_reviews",
                "strategy_level": "L2",
                "review_mode": "count",
                "review_limit": 9,
            }
        )
        task, events = build_running_task(normalized, task_id="task-0001", provider_mode="docker")

        repo = RedisTaskRepository(REDIS_URL)
        repo.client.flushdb()
        repo.persist_task_bundle(task, events)
        restored = repo.get_task("task-0001")

        self.assertEqual(restored["request"], normalized)


if __name__ == "__main__":
    unittest.main()
