from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "examples" / "invoice" / "suite.yaml"


@pytest.fixture
def suite_path() -> Path:
    return SUITE
