import os
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def data_root() -> Path:
    """The organisers' data package; the test is skipped when it is not available."""
    value = os.environ.get("MRA_DATA_DIR")
    if not value:
        pytest.skip("data package not found: set MRA_DATA_DIR to the package folder")
    root = Path(value)
    if not root.is_dir():
        pytest.skip(f"data package not found: MRA_DATA_DIR points to a missing folder ({root})")
    return root
