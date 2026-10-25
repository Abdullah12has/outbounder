import json
import os
import shutil
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
DATA = Path(os.environ.get("CAREER_DATA_DIR", ROOT / "data"))
ARTIFACTS = Path(os.environ.get("CAREER_ARTIFACTS_DIR", ROOT / "applications"))


def profile():
    return json.loads((ROOT / "career/profile.json").read_text())


def preferences():
    return json.loads((ROOT / "config/preferences.json").read_text())


def sources():
    return json.loads((ROOT / "config/sources.json").read_text())


def initialize_workspace():
    """Copy fictional starter files once; preserve all existing candidate data."""
    for source in sorted((ROOT / "examples").rglob("*")):
        relative = source.relative_to(ROOT / "examples")
        if source.is_file() and relative.parts[0] in {"career", "config", "docs"}:
            target = ROOT / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                shutil.copy2(source, target)
