from __future__ import annotations

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock
import sys
import unittest


BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from provider import DockerReviewCrawlerProvider, ProviderConfig
from rollout import ACTIVE_ROLLOUT
from server import default_provider_config
from task_contract import _suspected_source_file


class Phase8ProviderPathTests(unittest.TestCase):
    def test_default_provider_config_uses_repo_local_scraper_runtime_defaults(self) -> None:
        with mock.patch.dict(
            os.environ,
            {
                "REVIEW_CRAWLER_PROVIDER_MODE": "docker",
                "REVIEW_CRAWLER_DOCKER_API_BASE": "http://127.0.0.1:8765",
            },
            clear=True,
        ):
            config = default_provider_config()

        self.assertEqual(config.scraper_compose_file, str(PROJECT_ROOT / "scraper_runtime" / "docker-compose.yml"))
        self.assertEqual(config.scraper_working_dir, str(PROJECT_ROOT))

    def test_default_provider_config_reads_scraper_paths_from_env(self) -> None:
        with mock.patch.dict(
            os.environ,
            {
                "REVIEW_CRAWLER_PROVIDER_MODE": "docker",
                "REVIEW_CRAWLER_DOCKER_API_BASE": "http://127.0.0.1:9000",
                "REVIEW_CRAWLER_SCRAPER_COMPOSE_FILE": r"D:\crawler\docker-compose.yml",
                "REVIEW_CRAWLER_SCRAPER_WORKING_DIR": r"D:\crawler",
            },
            clear=True,
        ):
            config = default_provider_config()

        self.assertEqual(config.api_base, "http://127.0.0.1:9000")
        self.assertEqual(config.scraper_compose_file, r"D:\crawler\docker-compose.yml")
        self.assertEqual(config.scraper_working_dir, r"D:\crawler")

    def test_provider_start_uses_configured_scraper_paths(self) -> None:
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            compose_file = temp_path / "docker-compose.yml"
            compose_file.write_text("services: {}", encoding="utf-8")
            working_dir = temp_path / "stack"
            working_dir.mkdir()

            provider = DockerReviewCrawlerProvider(
                ProviderConfig(
                    mode="docker",
                    api_base="http://127.0.0.1:8765",
                    auto_start_docker_api=True,
                    scraper_compose_file=str(compose_file),
                    scraper_working_dir=str(working_dir),
                )
            )

            with mock.patch("provider.subprocess.run") as run_mock:
                provider._start_docker_api()

        run_mock.assert_called_once()
        args, kwargs = run_mock.call_args
        self.assertEqual(
            args[0],
            [
                "docker",
                "compose",
                "-f",
                str(compose_file),
                "up",
                "-d",
                "scraper-api",
            ],
        )
        self.assertEqual(kwargs["cwd"], str(working_dir))
        self.assertTrue(kwargs["check"])

    def test_provider_start_reports_missing_scraper_path_as_config_error(self) -> None:
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            missing_compose = temp_path / "missing-compose.yml"

            provider = DockerReviewCrawlerProvider(
                ProviderConfig(
                    mode="docker",
                    api_base="http://127.0.0.1:8765",
                    auto_start_docker_api=True,
                    scraper_compose_file=str(missing_compose),
                    scraper_working_dir=str(temp_path),
                )
            )

            with self.assertRaises(RuntimeError) as ctx:
                provider._start_docker_api()

        message = str(ctx.exception)
        self.assertIn("REVIEW_CRAWLER_SCRAPER_COMPOSE_FILE", message)
        self.assertIn("REVIEW_CRAWLER_SCRAPER_WORKING_DIR", message)
        self.assertNotIn("legacy external project", message)

    def test_provider_run_reports_missing_scraper_path_as_config_error(self) -> None:
        provider = DockerReviewCrawlerProvider(
            ProviderConfig(
                mode="docker",
                api_base="http://127.0.0.1:8765",
                auto_start_docker_api=True,
            )
        )

        response = provider.run(
            {
                "url": "https://example.com/products/desk-pro",
                "crawl_target": "product_and_reviews",
                "strategy_level": "L2",
                "review_mode": "count",
                "debug_level": "standard",
            }
        )

        self.assertEqual(response["failure_type"], "DOCKER_PROVIDER_CONFIG_ERROR")
        self.assertEqual(response["raw_errors"]["exception_type"], "ProviderConfigurationError")
        self.assertIn("REVIEW_CRAWLER_SCRAPER_COMPOSE_FILE", response["raw_errors"]["exception_message"])

    def test_rollout_and_suspected_source_paths_do_not_reference_old_os_project(self) -> None:
        self.assertTrue(str(ACTIVE_ROLLOUT["source_subset_file"]).startswith("docs/testsets/"))
        self.assertTrue(str(ACTIVE_ROLLOUT["source_baseline_file"]).startswith("docs/testsets/"))

        product_mapping_source = _suspected_source_file("PRODUCT_DATA_EXTRACTION_FAILED", {})
        review_mapping_source = _suspected_source_file("SCROLL_TRIGGER_MISSING", {})

        self.assertNotIn("legacy external project", product_mapping_source)
        self.assertNotIn("legacy external project", review_mapping_source)


if __name__ == "__main__":
    unittest.main()
