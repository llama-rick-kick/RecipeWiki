"""Shared access to reviewed repository configuration."""
from pathlib import Path

from .security import mapping

ROOT = Path(__file__).resolve().parents[1]


def config(name: str) -> dict:
    if name not in ("categories", "settings"):
        raise ValueError("Unknown configuration file")
    return mapping((ROOT / "config" / f"{name}.yaml").read_text("utf8"))
