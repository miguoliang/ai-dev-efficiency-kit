"""Repository and data-path helpers."""

from __future__ import annotations

from pathlib import Path


def repo_root() -> Path:
    """Walk upward from this file until pyproject.toml is found."""
    here = Path(__file__).resolve()
    for candidate in (here, *here.parents):
        if (candidate / "pyproject.toml").is_file():
            return candidate
    return Path.cwd()


def templates_dir() -> Path:
    return repo_root() / "templates"


def workflows_dir() -> Path:
    return repo_root() / "workflows"


def samples_dir() -> Path:
    return repo_root() / "samples"
