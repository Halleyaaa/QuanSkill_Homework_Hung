import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from copilot.factory import build_service  # noqa: E402


@pytest.fixture
def service(tmp_path):
    return build_service(memory_path=tmp_path / "memory.json")
