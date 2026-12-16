"""How the loader opens the files of a package: names are checked before any data file is opened,
a file is never read past the size limit even when it grows after the check, and both ways of
opening (by descriptor where the platform has it, by a link check from the folder down where it
does not) give the same answers."""

import dataclasses
import json
import os
import shutil
import stat
import threading
from pathlib import Path, PurePath, PurePosixPath, PureWindowsPath
from typing import Any

import pytest

import mra.core.loader as loader
from mra.core.loader import DatasetError, load_dataset
from mra.core.params import DEFAULT_PARAMS
from tests.core.package_copy import MANIFEST
from tests.core.test_loader_input_rules import (
    MINI,
    OUTSIDE,
    package_with_manifest_entry,
    readable_outside,
    refusal,
)

MERCHANTS = ("MCH-A", "MCH-B", "MCH-C")


def limit_above_manifest(root: Path) -> int:
    """A size limit low enough for a small file to pass and a grown one to fail, and above the
    manifest itself (which is read under the same limit)."""
    return (root / MANIFEST).stat().st_size + 1_000


def with_limit(monkeypatch: pytest.MonkeyPatch, value: int) -> None:
    """The size limit the loader reads, lowered to `value`."""
    old = DEFAULT_PARAMS.package_file_max_bytes
    small = dataclasses.replace(
        DEFAULT_PARAMS, package_file_max_bytes=dataclasses.replace(old, value=value)
    )
    monkeypatch.setattr(loader, "DEFAULT_PARAMS", small)


# --- a bad name anywhere in the manifest is refused before any file is opened ------------------


@pytest.mark.parametrize("bad", ["data/my file.csv", "data//x.csv", "../x.csv", "data/" + "a" * 65])
def test_a_bad_name_listed_last_is_refused_before_any_data_file_is_opened(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bad: str
) -> None:
    root = tmp_path / "package"
    shutil.copytree(MINI, root)
    manifest = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    manifest["files"][bad] = {"rows": 1, "md5": "0" * 32}  # after every real file
    (root / MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
    opened: list[str] = []
    real_open = os.open

    def spy(path: Any, *args: Any, **kwargs: Any) -> int:
        opened.append(str(path))
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(os, "open", spy)
    assert refusal(root) == OUTSIDE
    data_files = [p for p in opened if p.endswith(".csv")]
    assert data_files == [], f"{len(data_files)} data files were opened first"


# --- a file that grows after its size check is not read past the limit --------------------------


def test_a_file_that_grows_after_the_size_check_is_refused_and_not_read_past_the_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    message, limit, grown, read = grow_after_check(tmp_path, monkeypatch)
    assert message == f"data package invalid: data/g.csv is larger than {limit} bytes"
    assert grown >= 1_000_000, "the file was never checked, so the test did not exercise the race"
    assert read <= limit + 1, f"{read} bytes were read of a limit of {limit}"


class CountingStream:
    """A file object that counts the bytes its reads return, once `after` is not empty."""

    def __init__(self, stream: Any, counter: list[int], after: list[int]) -> None:
        self.stream, self.counter, self.after = stream, counter, after

    def read(self, *args: Any) -> bytes:
        data: bytes = self.stream.read(*args)
        if self.after:
            self.counter.append(len(data))
        return data

    def __enter__(self) -> "CountingStream":
        self.stream.__enter__()
        return self

    def __exit__(self, *args: Any) -> None:
        self.stream.__exit__(*args)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.stream, name)


def grow_after_check(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[str, int, int, int]:
    """Loads a package whose file is small when its size is checked and a megabyte longer right
    after. Returns the refusal, the limit, the bytes appended and the bytes the loader read."""
    root = package_with_manifest_entry(tmp_path, "data/g.csv", None)
    target = root / "data" / "g.csv"
    target.write_bytes(b"a\n" + b"1\n" * 200)  # 402 bytes: under the limit when it is checked
    limit = limit_above_manifest(root)
    with_limit(monkeypatch, limit)
    inode = target.stat().st_ino
    real_fstat, real_open = os.fstat, open
    appended: list[int] = []
    reads: list[int] = []

    def fstat_then_writer(descriptor: int) -> os.stat_result:
        status = real_fstat(descriptor)
        if status.st_ino == inode and not appended:
            with target.open("ab") as writer:  # a writer appends right after the check
                appended.append(writer.write(b"1\n" * 500_000))
        return status

    def counting_open(*args: Any, **kwargs: Any) -> CountingStream:
        # Only the file that grows is counted: the manifest is read before it.
        return CountingStream(real_open(*args, **kwargs), reads, appended)

    monkeypatch.setattr(os, "fstat", fstat_then_writer)
    monkeypatch.setattr(loader, "open", counting_open, raising=False)
    message = refusal(root)
    return message, limit, sum(appended), sum(reads)


# --- a value that cannot match is rejected in linear time --------------------------------------


def timed(call: Any) -> float:
    import time

    started = time.perf_counter()
    call()
    return time.perf_counter() - started


@pytest.mark.parametrize("attempt", [1, 2])
@pytest.mark.parametrize(
    "value",
    ["a" * 40_000 + "!", "." * 100_000 + "!", "a." * 20_000 + "!", "0-" * 20_000 + "‮"],
    ids=["letters", "marks", "letters and marks", "digits and marks"],
)
def test_a_long_value_that_does_not_match_is_checked_within_a_second(
    attempt: int, value: str
) -> None:
    from mra.core.identifier_rule import TOKEN
    from mra.core.policy_draft import check_token
    from mra.core.policy_table import PolicyError

    def through_check_token() -> None:
        with pytest.raises(PolicyError):
            check_token(value, "x")

    assert timed(lambda: TOKEN.fullmatch(value)) < 1.0
    assert timed(through_check_token) < 1.0


def test_a_long_run_of_marks_with_no_letter_or_digit_is_checked_within_a_second() -> None:
    from mra.core.identifier_rule import TOKEN

    assert timed(lambda: TOKEN.fullmatch("." * 100_000)) < 1.0
    assert TOKEN.fullmatch("." * 100_000 + "a" + "-" * 100_000) is not None


# --- both ways of opening a file give the same answers -----------------------------------------


@pytest.fixture(params=[True, False], ids=["by descriptor", "by link check"])
def way(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> bool:
    # raising=False: where the switch does not exist yet, the True case still runs as it is.
    monkeypatch.setattr(loader, "_DESCRIPTOR_OPEN", request.param, raising=False)
    return bool(request.param)


def test_the_switch_is_a_bool_that_follows_the_platform() -> None:
    expected = (
        os.open in os.supports_dir_fd and hasattr(os, "O_NOFOLLOW") and hasattr(os, "O_DIRECTORY")
    )
    assert loader._DESCRIPTOR_OPEN is expected


def test_a_package_loads(way: bool) -> None:
    assert load_dataset(MINI).merchant_ids() == MERCHANTS


def test_a_link_as_the_file_is_refused(way: bool, tmp_path: Path) -> None:
    _, content = readable_outside(tmp_path)
    root = package_with_manifest_entry(tmp_path / "pkg", "data/link.csv", content)
    (root / "data" / "one.csv").write_bytes(content)
    (root / "data" / "link.csv").symlink_to("one.csv")
    assert refusal(root) == OUTSIDE


def test_a_link_as_a_middle_folder_is_refused(way: bool, tmp_path: Path) -> None:
    _, content = readable_outside(tmp_path)
    root = package_with_manifest_entry(tmp_path / "pkg", "data/inner/x.csv", content)
    (root / "data" / "real").mkdir()
    (root / "data" / "real" / "x.csv").write_bytes(content)
    (root / "data" / "inner").symlink_to("real")
    assert refusal(root) == OUTSIDE


def test_a_link_to_an_outside_file_that_exists_or_not_is_refused(way: bool, tmp_path: Path) -> None:
    outside, content = readable_outside(tmp_path)
    existing = package_with_manifest_entry(tmp_path / "a", "data/link.csv", content)
    (existing / "data" / "link.csv").symlink_to(outside)
    missing = package_with_manifest_entry(tmp_path / "b", "data/link.csv", None)
    (missing / "data" / "link.csv").symlink_to(tmp_path / "no-such.csv")
    assert refusal(existing) == OUTSIDE
    assert refusal(missing) == OUTSIDE


def test_a_folder_used_as_a_file_is_missing_or_unreadable(way: bool, tmp_path: Path) -> None:
    root = package_with_manifest_entry(tmp_path, "data/folder.csv", None)
    (root / "data" / "folder.csv").mkdir()
    assert refusal(root) == "data package invalid: file missing or unreadable: data/folder.csv"


def test_a_missing_file_is_missing_or_unreadable(way: bool, tmp_path: Path) -> None:
    root = package_with_manifest_entry(tmp_path, "data/gone.csv", None)
    assert refusal(root) == "data package invalid: file missing or unreadable: data/gone.csv"


def test_a_pipe_is_missing_or_unreadable_and_does_not_block(way: bool, tmp_path: Path) -> None:
    root = package_with_manifest_entry(tmp_path, "data/pipe.csv", None)
    pipe = root / "data" / "pipe.csv"
    os.mkfifo(pipe)
    outcome: list[str] = []

    def load() -> None:
        try:
            load_dataset(root)
        except DatasetError as error:
            outcome.append(str(error))

    worker = threading.Thread(target=load, daemon=True)
    worker.start()
    worker.join(10)
    hung = worker.is_alive()
    if hung:  # let a reader that is still waiting go, so that the test run can end
        release = os.open(pipe, os.O_RDWR | os.O_NONBLOCK)
        worker.join(5)
        os.close(release)
    assert not hung, "reading a pipe blocked the load"
    assert outcome == ["data package invalid: file missing or unreadable: data/pipe.csv"]


def test_a_device_file_is_refused_before_it_is_opened_on_the_link_check_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(loader, "_DESCRIPTOR_OPEN", False, raising=False)
    root = tmp_path / "package"
    shutil.copytree(MINI, root)
    real_lstat, real_open = os.lstat, os.open
    opened: list[str] = []

    def lstat(path: Any, *args: Any, **kwargs: Any) -> os.stat_result:
        status = real_lstat(path, *args, **kwargs)
        if str(path).endswith("data/merchants.csv"):  # reported as a character device
            fields = list(status)
            fields[0] = stat.S_IFCHR | 0o666
            return os.stat_result(fields)
        return status

    def spy(path: Any, *args: Any, **kwargs: Any) -> int:
        opened.append(str(path))
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(os, "lstat", lstat)
    monkeypatch.setattr(os, "open", spy)
    message = refusal(root)
    assert message == "data package invalid: file missing or unreadable: data/merchants.csv"
    assert [p for p in opened if p.endswith("data/merchants.csv")] == []


def test_the_package_folder_reached_through_a_link_still_loads(way: bool, tmp_path: Path) -> None:
    real = tmp_path / "real"
    shutil.copytree(MINI, real)
    link = tmp_path / "link-to-package"
    link.symlink_to(real)
    assert load_dataset(link).merchant_ids() == MERCHANTS


def test_a_file_over_the_size_limit_is_refused_by_its_size(
    way: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = package_with_manifest_entry(tmp_path, "data/big.csv", None)
    limit = limit_above_manifest(root)
    with (root / "data" / "big.csv").open("wb") as handle:
        handle.truncate(limit + 1_000)
    with_limit(monkeypatch, limit)
    assert refusal(root) == f"data package invalid: data/big.csv is larger than {limit} bytes"


def test_a_file_that_grows_after_the_check_is_refused_on_either_way(
    way: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    message, limit, grown, read = grow_after_check(tmp_path, monkeypatch)
    assert message == f"data package invalid: data/g.csv is larger than {limit} bytes"
    assert grown >= 1_000_000
    assert read <= limit + 1, f"{read} bytes were read of a limit of {limit}"
    assert read > 0, "the file was never read, so the count proves nothing"


# --- a name part with a drive mark is outside, on both ways ------------------------------------


@pytest.mark.parametrize(
    "name",
    ["C:/x.csv", "data/C:/x.csv", "c:x.csv", "data/a:b.csv", "data/c:", "a:b/c.csv"],
)
def test_a_name_part_with_a_colon_is_outside_and_nothing_is_opened(
    way: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    root = package_with_manifest_entry(tmp_path, name, None)
    opened: list[str] = []
    real_open = os.open

    def spy(path: Any, *args: Any, **kwargs: Any) -> int:
        opened.append(str(path))
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(os, "open", spy)
    message = refusal(root)
    assert message == OUTSIDE
    assert name not in message
    data_files = [p for p in opened if p.endswith(".csv")]
    assert data_files == [], f"{len(data_files)} data files were opened first"


@pytest.mark.parametrize(
    "name", ["data/merchants.csv", "reference/root_causes.csv", "data/sales_orders.csv"]
)
def test_the_real_file_names_still_load(way: bool, name: str) -> None:
    listed = json.loads((MINI / MANIFEST).read_text(encoding="utf-8"))["files"]
    assert name in listed
    assert load_dataset(MINI).merchant_ids() == MERCHANTS


def test_a_name_with_a_dot_an_underscore_and_a_dash_loads(way: bool, tmp_path: Path) -> None:
    _, content = readable_outside(tmp_path)
    name = "data/a.b_c-d/extra_1.v2-x.csv"
    root = package_with_manifest_entry(tmp_path, name, content)
    (root / "data" / "a.b_c-d").mkdir()
    (root / name).write_bytes(content)
    assert load_dataset(root).merchant_ids() == MERCHANTS


# The second guard of the link-check path, tested for both kinds of path so that it runs here.


@pytest.mark.parametrize("kind", [PurePosixPath, PureWindowsPath], ids=["posix", "windows"])
def test_a_plain_part_is_joined_directly_under_its_parent(kind: type[PurePath]) -> None:
    parent = kind("D:/pkg") if kind is PureWindowsPath else kind("/pkg")
    assert loader._joined_inside(parent, "data") == parent / "data"
    assert loader._joined_inside(parent, "x.csv") == parent / "x.csv"
    assert loader._joined_inside(parent / "data", "x.csv") == parent / "data" / "x.csv"


@pytest.mark.parametrize("part", ["C:x.csv", "C:", "\\\\server\\share", "/abs", "..", "a/b"])
def test_a_part_with_a_drive_an_anchor_or_a_parent_is_not_joined_on_a_windows_path(
    part: str,
) -> None:
    assert loader._joined_inside(PureWindowsPath("D:/pkg"), part) is None


@pytest.mark.parametrize("part", ["/abs", "..", "a/b", "."])
def test_a_part_with_an_anchor_or_a_parent_is_not_joined_on_a_posix_path(part: str) -> None:
    assert loader._joined_inside(PurePosixPath("/pkg"), part) is None
