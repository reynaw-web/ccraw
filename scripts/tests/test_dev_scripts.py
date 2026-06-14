from __future__ import annotations

from pathlib import Path
import unittest


class DevScriptsTests(unittest.TestCase):
    def test_dev_start_sh_discovers_app_root_instead_of_hardcoded_path(self) -> None:
        repo_root = Path(__file__).resolve().parents[2]
        script = (repo_root / "scripts" / "dev-start.sh").read_text(encoding="utf-8")

        self.assertIn("discover_app_root()", script)
        self.assertIn('APP_ROOT="$(discover_app_root "$REPO_ROOT")"', script)
        self.assertNotIn('APP_ROOT="$REPO_ROOT/爬虫"', script)


if __name__ == "__main__":
    unittest.main()
