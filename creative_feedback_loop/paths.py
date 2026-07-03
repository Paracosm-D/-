from __future__ import annotations

from datetime import datetime
from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parent
DEFAULT_DB = Path.home() / ".creative_loop" / "creative_loop.sqlite"
DEFAULT_RULES = PACKAGE_ROOT / "rules" / "v0.1.yaml"
FIXTURES_DIR = PACKAGE_ROOT / "fixtures"


def timestamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def make_batch_id(input_path: str | Path) -> str:
    path = Path(input_path)
    stem = path.name or "batch"
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in stem)
    return f"{safe}_{timestamp()}"


def ensure_parent(path: str | Path) -> Path:
    resolved = Path(path).expanduser().resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    return resolved
