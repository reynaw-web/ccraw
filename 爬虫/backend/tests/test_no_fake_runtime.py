from __future__ import annotations

from pathlib import Path
import sys
import unittest


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import task_contract
import storage
from provider import ProviderConfig, build_provider


class NoFakeRuntimeTests(unittest.TestCase):
    def test_fake_provider_mode_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            build_provider(ProviderConfig(mode="fake"))

    def test_task_contract_no_longer_exports_simulated_scraper_response(self) -> None:
        self.assertFalse(hasattr(task_contract, "simulate_scraper_response"))

    def test_runtime_storage_no_longer_exports_sql_repository(self) -> None:
        self.assertFalse(hasattr(storage, "SqliteTaskRepository"))
        storage_source = (BACKEND_DIR / "storage.py").read_text(encoding="utf-8")
        server_source = (BACKEND_DIR / "server.py").read_text(encoding="utf-8")
        forbidden = [
            "sqlite",
            "sqlite3",
            "crawler_task",
            "review_crawler_debug.db",
            "CREATE TABLE",
        ]
        for token in forbidden:
            with self.subTest(token=token):
                self.assertNotIn(token, storage_source)
                self.assertNotIn(token, server_source)


if __name__ == "__main__":
    unittest.main()
