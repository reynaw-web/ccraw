from __future__ import annotations

from pathlib import Path


def _looks_like_app_root(path: Path) -> bool:
    return (
        (path / "package.json").exists()
        and (path / "frontend" / "package.json").exists()
        and (path / "backend" / "server.py").exists()
        and (path / "scraper_runtime" / "server.py").exists()
    )


def discover_repo_root(script_path: str | Path) -> Path:
    return Path(script_path).resolve().parents[1]


def discover_app_root(repo_root: str | Path) -> Path:
    root = Path(repo_root).resolve()
    if _looks_like_app_root(root):
        return root
    candidates = [child for child in root.iterdir() if child.is_dir() and _looks_like_app_root(child)]
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        raise RuntimeError(f"could not find app root under {root}")
    names = ", ".join(sorted(child.name for child in candidates))
    raise RuntimeError(f"found multiple app root candidates under {root}: {names}")
