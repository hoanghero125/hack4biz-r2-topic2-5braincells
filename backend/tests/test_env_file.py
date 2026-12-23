"""Front end AC-9: the `mra` commands and the API read a `.env` file at the repository root.

Only made-up names and values are used here, written to a temporary file. No real `.env` is read.
"""

import logging
import os
from pathlib import Path

import pytest

import mra.env
from mra.api.app import app_from_env, create_app
from mra.cli import main

# The real function, kept before any test replaces it with a path that does not exist.
REAL_ENV_FILE_PATH = mra.env.env_file_path
SECRET = "made-up-value-7f3a91"
OTHER = "another-made-up-value-2c8e"


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Made-up variable names are unset now and are put back as they were after the test."""
    for name in ("MRA_TEST_ONE", "MRA_TEST_TWO", "MRA_TEST_THREE", "MRA_TEST_FOUR"):
        monkeypatch.setenv(name, "x")
        monkeypatch.delenv(name)
    # Set and removed, so the variable is unset again after the test even if the code sets it.
    monkeypatch.setenv("MRA_DATA_DIR", "x")
    monkeypatch.delenv("MRA_DATA_DIR")
    return monkeypatch


def env_value(name: str) -> str | None:
    """One variable's value. An assertion on it never shows the process environment, which pytest
    renders in full when it explains `os.environ.get(...)` or `name in os.environ`."""
    return os.environ.get(name)


def write_env(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def test_env_file_path_is_the_env_file_in_the_folder_that_holds_backend() -> None:
    path = REAL_ENV_FILE_PATH()
    assert path.name == ".env"
    assert (path.parent / "backend").is_dir()
    assert path.is_absolute()


def test_load_reads_key_value_lines(tmp_path: Path, clean_env: pytest.MonkeyPatch) -> None:
    file = write_env(tmp_path / ".env", f"MRA_TEST_ONE={SECRET}\nMRA_TEST_TWO=plain\n")
    mra.env.load_env_file(file)
    assert os.environ["MRA_TEST_ONE"] == SECRET
    assert os.environ["MRA_TEST_TWO"] == "plain"


def test_load_ignores_blank_lines_and_comments(
    tmp_path: Path, clean_env: pytest.MonkeyPatch
) -> None:
    file = write_env(
        tmp_path / ".env",
        f"\n# MRA_TEST_ONE={SECRET}\n   \n  # MRA_TEST_TWO=x\nMRA_TEST_THREE=kept\n",
    )
    mra.env.load_env_file(file)
    assert env_value("MRA_TEST_ONE") is None
    assert env_value("MRA_TEST_TWO") is None
    assert os.environ["MRA_TEST_THREE"] == "kept"


def test_load_strips_whitespace_around_key_and_value(
    tmp_path: Path, clean_env: pytest.MonkeyPatch
) -> None:
    file = write_env(tmp_path / ".env", f"  MRA_TEST_ONE  =   {SECRET}   \n")
    mra.env.load_env_file(file)
    assert os.environ["MRA_TEST_ONE"] == SECRET


def test_load_removes_one_pair_of_matching_quotes(
    tmp_path: Path, clean_env: pytest.MonkeyPatch
) -> None:
    text = (
        f'MRA_TEST_ONE="{SECRET}"\n'
        f"MRA_TEST_TWO='{OTHER}'\n"
        "MRA_TEST_THREE=\"'inner'\"\n"
        "MRA_TEST_FOUR=\"unbalanced'\n"
    )
    mra.env.load_env_file(write_env(tmp_path / ".env", text))
    assert os.environ["MRA_TEST_ONE"] == SECRET
    assert os.environ["MRA_TEST_TWO"] == OTHER
    assert os.environ["MRA_TEST_THREE"] == "'inner'"
    assert os.environ["MRA_TEST_FOUR"] == "\"unbalanced'"


def test_load_keeps_an_equals_sign_inside_the_value(
    tmp_path: Path, clean_env: pytest.MonkeyPatch
) -> None:
    mra.env.load_env_file(write_env(tmp_path / ".env", "MRA_TEST_ONE=a=b=c\n"))
    assert os.environ["MRA_TEST_ONE"] == "a=b=c"


@pytest.mark.parametrize(
    "line",
    [
        "MRA_TEST_ONE=",
        "MRA_TEST_ONE=   ",
        'MRA_TEST_ONE=""',
        "MRA_TEST_ONE=''",
        'MRA_TEST_ONE=" "',
        "MRA_TEST_ONE='  '",
        'MRA_TEST_ONE=  "\t"  ',
    ],
    ids=[
        "nothing",
        "spaces",
        "double quotes",
        "single quotes",
        "quoted space",
        "quoted spaces",
        "quoted tab",
    ],
)
def test_load_leaves_a_variable_unset_when_its_value_is_empty(
    tmp_path: Path, clean_env: pytest.MonkeyPatch, line: str
) -> None:
    mra.env.load_env_file(write_env(tmp_path / ".env", f"{line}\nMRA_TEST_TWO=kept\n"))
    assert env_value("MRA_TEST_ONE") is None
    assert os.environ["MRA_TEST_TWO"] == "kept"


@pytest.mark.parametrize(
    "value",
    ["", "   ", '""', "''", '" "', "'  '"],
    ids=["nothing", "spaces", "dq", "sq", "quoted space", "quoted spaces"],
)
def test_load_leaves_the_api_key_unset_when_its_value_is_empty(
    tmp_path: Path, clean_env: pytest.MonkeyPatch, value: str
) -> None:
    clean_env.setenv("ANTHROPIC_API_KEY", "x")
    clean_env.delenv("ANTHROPIC_API_KEY")  # unset now, and put back as it was after the test
    mra.env.load_env_file(write_env(tmp_path / ".env", f"ANTHROPIC_API_KEY={value}\n"))
    assert env_value("ANTHROPIC_API_KEY") is None


def test_load_still_sets_the_api_key_when_it_has_a_value(
    tmp_path: Path, clean_env: pytest.MonkeyPatch
) -> None:
    clean_env.setenv("ANTHROPIC_API_KEY", "x")
    clean_env.delenv("ANTHROPIC_API_KEY")
    mra.env.load_env_file(write_env(tmp_path / ".env", f"ANTHROPIC_API_KEY={SECRET}\n"))
    assert os.environ["ANTHROPIC_API_KEY"] == SECRET


def test_an_empty_line_does_not_replace_a_value_already_in_the_environment(
    tmp_path: Path, clean_env: pytest.MonkeyPatch
) -> None:
    clean_env.setenv("MRA_TEST_ONE", "from-the-environment")
    mra.env.load_env_file(write_env(tmp_path / ".env", "MRA_TEST_ONE=\n"))
    assert os.environ["MRA_TEST_ONE"] == "from-the-environment"


def test_a_later_line_with_a_value_sets_a_variable_an_earlier_empty_line_left_unset(
    tmp_path: Path, clean_env: pytest.MonkeyPatch
) -> None:
    mra.env.load_env_file(write_env(tmp_path / ".env", f"MRA_TEST_ONE=\nMRA_TEST_ONE={SECRET}\n"))
    assert os.environ["MRA_TEST_ONE"] == SECRET


def test_an_empty_value_is_not_printed_or_logged(
    tmp_path: Path,
    clean_env: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.DEBUG):
        mra.env.load_env_file(write_env(tmp_path / ".env", "MRA_TEST_ONE=\n"))
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == ""
    assert caplog.text == ""


def test_a_variable_already_in_the_environment_wins(
    tmp_path: Path, clean_env: pytest.MonkeyPatch
) -> None:
    clean_env.setenv("MRA_TEST_ONE", "from-the-environment")
    mra.env.load_env_file(
        write_env(tmp_path / ".env", f"MRA_TEST_ONE={SECRET}\nMRA_TEST_TWO={OTHER}\n")
    )
    assert os.environ["MRA_TEST_ONE"] == "from-the-environment"
    assert os.environ["MRA_TEST_TWO"] == OTHER


def test_an_empty_variable_in_the_environment_still_wins(
    tmp_path: Path, clean_env: pytest.MonkeyPatch
) -> None:
    clean_env.setenv("MRA_TEST_ONE", "")
    mra.env.load_env_file(write_env(tmp_path / ".env", f"MRA_TEST_ONE={SECRET}\n"))
    assert os.environ["MRA_TEST_ONE"] == ""


def test_a_missing_file_does_nothing(tmp_path: Path, clean_env: pytest.MonkeyPatch) -> None:
    before = dict(os.environ)
    mra.env.load_env_file(tmp_path / "no-such.env")
    changed = {k for k in before.keys() | os.environ.keys() if os.environ.get(k) != before.get(k)}
    assert changed == set()  # names only: a failure never shows a value


def test_lines_without_an_equals_sign_are_skipped(
    tmp_path: Path, clean_env: pytest.MonkeyPatch
) -> None:
    mra.env.load_env_file(write_env(tmp_path / ".env", f"just some words\nMRA_TEST_ONE={SECRET}\n"))
    assert os.environ["MRA_TEST_ONE"] == SECRET


def test_no_path_means_the_repository_env_file_looked_up_when_called(
    tmp_path: Path, clean_env: pytest.MonkeyPatch
) -> None:
    file = write_env(tmp_path / ".env", f"MRA_TEST_ONE={SECRET}\n")
    clean_env.setattr(mra.env, "env_file_path", lambda: file)
    mra.env.load_env_file()
    assert os.environ["MRA_TEST_ONE"] == SECRET


def test_loading_never_prints_or_logs_a_value(
    tmp_path: Path,
    clean_env: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    file = write_env(tmp_path / ".env", f"MRA_TEST_ONE={SECRET}\nbroken {SECRET}\n")
    with caplog.at_level(logging.DEBUG):
        mra.env.load_env_file(file)
        mra.env.load_env_file(file)
    captured = capsys.readouterr()
    assert SECRET not in captured.out
    assert SECRET not in captured.err
    assert SECRET not in caplog.text


def test_main_reads_the_env_file_before_it_parses_anything(
    tmp_path: Path, clean_env: pytest.MonkeyPatch
) -> None:
    file = write_env(tmp_path / ".env", f"MRA_TEST_ONE={SECRET}\n")
    clean_env.setattr(mra.env, "env_file_path", lambda: file)
    with pytest.raises(SystemExit):
        main(["serve", "--help"])
    assert env_value("MRA_TEST_ONE") == SECRET


def test_main_uses_a_data_folder_that_only_the_env_file_names(
    tmp_path: Path, clean_env: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "no-such-package-folder"
    file = write_env(tmp_path / ".env", f"MRA_DATA_DIR={missing}\n")
    clean_env.setattr(mra.env, "env_file_path", lambda: file)
    assert main(["check"]) == 2
    err = capsys.readouterr().err
    assert "folder does not exist" in err
    assert "set MRA_DATA_DIR" not in err


def test_the_api_started_from_the_environment_reads_the_env_file(
    tmp_path: Path, clean_env: pytest.MonkeyPatch
) -> None:
    file = write_env(tmp_path / ".env", f"MRA_TEST_ONE={SECRET}\n")
    clean_env.setattr(mra.env, "env_file_path", lambda: file)
    app_from_env()
    assert env_value("MRA_TEST_ONE") == SECRET


def test_create_app_does_not_read_the_env_file(
    tmp_path: Path, clean_env: pytest.MonkeyPatch
) -> None:
    file = write_env(tmp_path / ".env", f"MRA_TEST_ONE={SECRET}\n")
    clean_env.setattr(mra.env, "env_file_path", lambda: file)
    create_app(None)
    assert env_value("MRA_TEST_ONE") is None


def test_the_api_started_from_the_environment_sees_a_data_folder_that_only_the_env_file_names(
    tmp_path: Path, clean_env: pytest.MonkeyPatch
) -> None:
    file = write_env(tmp_path / ".env", f"MRA_DATA_DIR={tmp_path / 'no-such-package-folder'}\n")
    clean_env.setattr(mra.env, "env_file_path", lambda: file)
    with pytest.raises(Exception):  # noqa: B017 - an invalid folder stops the start; the kind is the loader's
        app_from_env()


def test_the_environment_beats_the_env_file_for_the_api_too(
    tmp_path: Path, clean_env: pytest.MonkeyPatch
) -> None:
    clean_env.setenv("MRA_TEST_ONE", "from-the-environment")
    file = write_env(tmp_path / ".env", f"MRA_TEST_ONE={SECRET}\n")
    clean_env.setattr(mra.env, "env_file_path", lambda: file)
    app_from_env()
    assert os.environ["MRA_TEST_ONE"] == "from-the-environment"
