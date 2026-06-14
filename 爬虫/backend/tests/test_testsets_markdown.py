from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
import os
import sys
import unittest
from unittest.mock import patch


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import testsets
import server as backend_server


class MarkdownTestsetTests(unittest.TestCase):
    def test_load_active_testset_from_markdown_table(self) -> None:
        markdown = """# Active Testset Derived

| row_id | site_id | brand | category | url | domain | estimated_review_count | source_status | notes |
| --- | --- | --- | --- | --- | --- | ---: | --- | --- |
| sheng-jiang-zhuo-desktronic:1 | sheng-jiang-zhuo-desktronic | Desktronic | 升降桌 | https://desktronic.de/products/hohenverstellbarer-schreibtisch | desktronic.de |  | derived | |
"""

        with TemporaryDirectory() as tmp_dir:
            derived_path = Path(tmp_dir) / "active-testset-derived.md"
            derived_path.write_text(markdown, encoding="utf-8")
            with patch.object(testsets, "ACTIVE_TESTSET_PATH", derived_path):
                rows = testsets.load_active_testset()

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].row_id, "sheng-jiang-zhuo-desktronic:1")
        self.assertEqual(rows[0].site_id, "sheng-jiang-zhuo-desktronic")
        self.assertEqual(rows[0].brand, "Desktronic")
        self.assertEqual(rows[0].category, "升降桌")
        self.assertEqual(rows[0].url, "https://desktronic.de/products/hohenverstellbarer-schreibtisch")
        self.assertEqual(rows[0].domain, "desktronic.de")

    def test_load_active_testset_reads_path_from_environment(self) -> None:
        markdown = """# Active Testset Derived

| row_id | site_id | brand | category | url | domain | estimated_review_count | source_status | notes |
| --- | --- | --- | --- | --- | --- | ---: | --- | --- |
| env-site:1 | env-site | Env Brand | Desk | https://env.example/products/one | env.example | 7 | derived | |
"""

        with TemporaryDirectory() as tmp_dir:
            active_path = Path(tmp_dir) / "configured-active.md"
            active_path.write_text(markdown, encoding="utf-8")
            with patch.dict(os.environ, {"REVIEW_CRAWLER_ACTIVE_TESTSET_PATH": str(active_path)}, clear=True):
                rows = testsets.load_active_testset()

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].row_id, "env-site:1")
        self.assertEqual(rows[0].estimated_review_count, 7)

    def test_missing_active_testset_returns_configuration_error_payload(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            missing_path = Path(tmp_dir) / "missing-active.md"
            with patch.dict(os.environ, {"REVIEW_CRAWLER_ACTIVE_TESTSET_PATH": str(missing_path)}, clear=True):
                payload = testsets.build_active_testset_payload(repository=EmptyRepository())

        self.assertEqual(payload["status"], "configuration_error")
        self.assertEqual(payload["error"]["type"], "ACTIVE_TESTSET_CONFIG_ERROR")
        self.assertIn("REVIEW_CRAWLER_ACTIVE_TESTSET_PATH", payload["error"]["message"])
        self.assertEqual(payload["summary"]["total_urls"], 0)
        self.assertEqual(payload["items"], [])

    def test_archive_validated_testset_count_reads_path_from_environment(self) -> None:
        active_markdown = """# Active Testset Derived

| row_id | site_id | brand | category | url | domain | estimated_review_count | source_status | notes |
| --- | --- | --- | --- | --- | --- | ---: | --- | --- |
| active-site:1 | active-site | Active Brand | Desk | https://active.example/products/one | active.example |  | derived | |
"""
        archive_markdown = """# Archive

| row_id | site_id | brand | category | url | domain | estimated_review_count | source_status | notes |
| --- | --- | --- | --- | --- | --- | ---: | --- | --- |
| archive-a:1 | archive-a | Archive A | Desk | https://archive-a.example/products/one | archive-a.example |  | archived | |
| archive-b:1 | archive-b | Archive B | Desk | https://archive-b.example/products/one | archive-b.example |  | archived | |
"""

        with TemporaryDirectory() as tmp_dir:
            active_path = Path(tmp_dir) / "active.md"
            archive_path = Path(tmp_dir) / "archive.md"
            active_path.write_text(active_markdown, encoding="utf-8")
            archive_path.write_text(archive_markdown, encoding="utf-8")
            with patch.dict(
                os.environ,
                {
                    "REVIEW_CRAWLER_ACTIVE_TESTSET_PATH": str(active_path),
                    "REVIEW_CRAWLER_ARCHIVE_VALIDATED_TESTSET_PATH": str(archive_path),
                },
                clear=True,
            ):
                payload = testsets.build_active_testset_payload(repository=EmptyRepository())

        self.assertEqual(payload["archive_validated_site_count"], 2)

    def test_active_testset_builds_latest_task_index_from_one_task_scan(self) -> None:
        markdown = """# Active Testset Derived

| row_id | site_id | brand | category | url | domain | estimated_review_count | source_status | notes |
| --- | --- | --- | --- | --- | --- | ---: | --- | --- |
| desk-a:1 | desk-a | Desk A | Desk | https://example.com/products/desk-a/ | example.com |  | derived | |
| desk-b:1 | desk-b | Desk B | Desk | https://example.com/products/desk-b | example.com |  | derived | |
"""

        repository = BulkTaskRepository(
            [
                {
                    "task_id": "task-0002",
                    "url": "https://example.com/products/desk-b",
                    "status": "failed",
                    "primary_failure_type": "REVIEW_SYSTEM_NOT_DETECTED",
                    "primary_failed_node_id": "review_activation",
                    "created_at": "2026-06-14T01:00:00Z",
                    "completeness": {"captured_reviews": 0, "target_reviews": 20, "target_reached": False},
                    "discovery": {"review_system": "unknown"},
                },
                {
                    "task_id": "task-0001",
                    "url": "https://example.com/products/desk-a",
                    "status": "success",
                    "created_at": "2026-06-14T00:00:00Z",
                    "completeness": {"captured_reviews": 10, "target_reviews": 20, "target_reached": False},
                    "discovery": {"review_system": "reviews.io"},
                },
            ]
        )

        with TemporaryDirectory() as tmp_dir:
            active_path = Path(tmp_dir) / "active.md"
            active_path.write_text(markdown, encoding="utf-8")
            with patch.dict(os.environ, {"REVIEW_CRAWLER_ACTIVE_TESTSET_PATH": str(active_path)}, clear=True):
                payload = testsets.build_active_testset_payload(repository=repository)

        self.assertEqual(repository.list_calls, 1)
        self.assertEqual(repository.find_calls, 0)
        self.assertEqual(payload["summary"]["success_urls"], 1)
        self.assertEqual(payload["summary"]["failed_urls"], 1)
        self.assertEqual(payload["items"][0]["latest_task"]["task_id"], "task-0001")
        self.assertEqual(payload["items"][1]["latest_task"]["primary_failure_type"], "REVIEW_SYSTEM_NOT_DETECTED")

    def test_active_testset_counts_partial_success_separately_from_failed(self) -> None:
        markdown = """# Active Testset Derived

| row_id | site_id | brand | category | url | domain | estimated_review_count | source_status | notes |
| --- | --- | --- | --- | --- | --- | ---: | --- | --- |
| desk-a:1 | desk-a | Desk A | Desk | https://example.com/products/desk-a | example.com |  | derived | |
| desk-b:1 | desk-b | Desk B | Desk | https://example.com/products/desk-b | example.com |  | derived | |
| desk-c:1 | desk-c | Desk C | Desk | https://example.com/products/desk-c | example.com |  | derived | |
"""

        repository = BulkTaskRepository(
            [
                {
                    "task_id": "task-0003",
                    "url": "https://example.com/products/desk-c",
                    "status": "failed",
                    "primary_failure_type": "REVIEW_SYSTEM_NOT_DETECTED",
                    "created_at": "2026-06-14T02:00:00Z",
                    "completeness": {"captured_reviews": 0},
                    "discovery": {"review_system": "unknown"},
                },
                {
                    "task_id": "task-0002",
                    "url": "https://example.com/products/desk-b",
                    "status": "partial_success",
                    "created_at": "2026-06-14T01:00:00Z",
                    "completeness": {"captured_reviews": 12, "target_reviews": 20},
                    "discovery": {"review_system": "Reviews.io"},
                },
                {
                    "task_id": "task-0001",
                    "url": "https://example.com/products/desk-a",
                    "status": "success",
                    "created_at": "2026-06-14T00:00:00Z",
                    "completeness": {"captured_reviews": 20, "target_reviews": 20},
                    "discovery": {"review_system": "Reviews.io"},
                },
            ]
        )

        with TemporaryDirectory() as tmp_dir:
            active_path = Path(tmp_dir) / "active.md"
            active_path.write_text(markdown, encoding="utf-8")
            with patch.dict(os.environ, {"REVIEW_CRAWLER_ACTIVE_TESTSET_PATH": str(active_path)}, clear=True):
                payload = testsets.build_active_testset_payload(repository=repository)

        self.assertEqual(payload["summary"]["success_urls"], 1)
        self.assertEqual(payload["summary"]["partial_success_urls"], 1)
        self.assertEqual(payload["summary"]["failed_urls"], 1)
        self.assertEqual(payload["summary"]["usable_sites"], 2)
        self.assertEqual(payload["site_rollup"][1]["partial_success_urls"], 1)
        self.assertEqual(payload["items"][1]["run_status"], "partial_success")

    def test_run_next_testset_url_reports_missing_active_testset_configuration(self) -> None:
        store = object.__new__(backend_server.TaskStore)
        store.repository = EmptyRepository()

        with TemporaryDirectory() as tmp_dir:
            missing_path = Path(tmp_dir) / "missing-active.md"
            with patch.dict(os.environ, {"REVIEW_CRAWLER_ACTIVE_TESTSET_PATH": str(missing_path)}, clear=True):
                result = store.run_next_testset_url()

        self.assertEqual(result["status"], "configuration_error")
        self.assertEqual(result["error"]["type"], "ACTIVE_TESTSET_CONFIG_ERROR")
        self.assertIn("REVIEW_CRAWLER_ACTIVE_TESTSET_PATH", result["error"]["message"])


class EmptyRepository:
    def find_latest_task_for_url(self, url: str) -> None:
        return None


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
        raise AssertionError("build_active_testset_payload should bulk-index tasks instead of per-row lookups")


if __name__ == "__main__":
    unittest.main()
