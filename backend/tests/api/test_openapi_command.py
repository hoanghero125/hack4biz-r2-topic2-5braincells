import json
from pathlib import Path

import pytest

from mra.cli import main
from mra.core.loader import DatasetError


def test_the_openapi_command_ignores_a_missing_data_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MRA_DATA_DIR", str(tmp_path / "no-such-folder"))
    out = tmp_path / "spec.json"
    assert main(["openapi", "--out", str(out)]) == 0
    assert "/api/meta" in json.loads(out.read_text(encoding="utf-8"))["paths"]


def test_importing_the_app_module_reads_no_data(monkeypatch: pytest.MonkeyPatch) -> None:
    import importlib

    import mra.api.app as app_module

    monkeypatch.setenv("MRA_DATA_DIR", "/no/such/folder")
    importlib.reload(app_module)
    with pytest.raises(DatasetError):
        app_module.app_from_env()
