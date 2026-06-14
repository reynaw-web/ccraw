from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.dev_paths import discover_app_root


class DevPathsTests(unittest.TestCase):
    def test_discover_app_root_finds_single_matching_child_with_unicode_name(self) -> None:
        with TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            target = repo_root / "爬虫"
            (target / "frontend").mkdir(parents=True)
            (target / "backend").mkdir(parents=True)
            (target / "scraper_runtime").mkdir(parents=True)
            (target / "package.json").write_text("{}", encoding="utf-8")
            (target / "frontend" / "package.json").write_text("{}", encoding="utf-8")
            (target / "backend" / "server.py").write_text("", encoding="utf-8")
            (target / "scraper_runtime" / "server.py").write_text("", encoding="utf-8")

            (repo_root / "scripts").mkdir()
            (repo_root / "docs").mkdir()

            self.assertEqual(discover_app_root(repo_root), target)


if __name__ == "__main__":
    unittest.main()
