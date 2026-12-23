"""No answer of any merchant route, over all merchants of the organisers' data package, before and
after the writes, holds a clear value of a personal or free-text column of the package.

The same columns and the same length rule as the test over the mini data set
(`test_ac_personal_data_package.py`); this one needs the package and is skipped without it.

A failure prints only where the value was found: the route, the JSON path and the column name. The
value itself is never printed, and the failure carries no traceback that could show it.
"""

import csv
import json
import re
import time
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.api.proposal_support import build_app, run_create
from tests.api.support import Json, demo_users
from tests.api.test_ac_personal_data_package import MIN_LENGTH, SENSITIVE_COLUMNS, Walk

PLAIN_WORD = re.compile(r"[^\W\d]+")  # letters of any script and underscores, nothing else
PREFIX = MIN_LENGTH  # every value looked for is at least this long, so its first PREFIX characters
# are enough to find where it could start


def sensitive_values(root: Path) -> dict[str, set[str]]:
    """Each value of a personal or free-text column that is long enough and is not one plain
    word, with the `file:column` names it is found under. A plain word here is letters and
    underscores only: the package's own provider code `BANK_TRANSFER` is also a bank line's
    counterparty, and a provider code is shown on purpose."""
    found: dict[str, set[str]] = defaultdict(set)
    for name, columns in SENSITIVE_COLUMNS.items():
        with (root / "data" / name).open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                for column in columns:
                    value = (row.get(column) or "").strip()
                    if len(value) >= MIN_LENGTH and not PLAIN_WORD.fullmatch(value):
                        found[value].add(f"{name}:{column}")
    return found


def index_of(values: dict[str, set[str]]) -> dict[str, list[str]]:
    index: dict[str, list[str]] = defaultdict(list)
    for value in values:
        index[value[:PREFIX]].append(value)
    return index


def strings_in(value: Any, path: str = "$") -> Iterator[tuple[str, str]]:
    """Every string inside a JSON value, with its path (keys excluded)."""
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for key, inner in value.items():
            yield from strings_in(inner, f"{path}.{key}")
    elif isinstance(value, list):
        for position, inner in enumerate(value):
            yield from strings_in(inner, f"{path}[{position}]")


def leaks_in(
    route: str, body: Any, values: dict[str, set[str]], index: dict[str, list[str]]
) -> list[str]:
    """One line per place where a sensitive value is found in an answer: route, path, column. Never
    the value."""
    lines: set[str] = set()
    for path, text in strings_in(body):
        if len(text) < PREFIX:
            continue
        for start in range(len(text) - PREFIX + 1):
            for value in index.get(text[start : start + PREFIX], ()):
                if text.startswith(value, start):
                    lines.update(f"{route} {path} column {c}" for c in values[value])
    return sorted(lines)


class RecordingWalk(Walk):
    """The mini test's walk, keeping the route of each answer next to its text."""

    def __init__(self) -> None:
        super().__init__()
        self.routes: list[str] = []

    def get(self, client: TestClient, url: str, **params: str | int) -> Json:
        body = super().get(client, url, **params)
        self.routes.append(f"GET {url}")
        return body

    def post(self, client: TestClient, url: str, body: Json, ok: int) -> None:
        super().post(client, url, body, ok)
        self.routes.append(f"POST {url}")


def merchants_of(app: FastAPI) -> tuple[list[Json], list[str]]:
    users = demo_users(app)
    return users, sorted({u["merchantId"] for u in users if u["merchantId"]})


def all_leaks(walk: RecordingWalk, values: dict[str, set[str]]) -> list[str]:
    index = index_of(values)
    lines: set[str] = set()
    for route, text in zip(walk.routes, walk.texts, strict=True):
        try:
            body = json.loads(text)
        except ValueError:
            body = text
        lines.update(leaks_in(route, body, values, index))
    return sorted(lines)


# --- the finder itself: it needs no package ----------------------------------------------------


def test_the_finder_reports_the_route_the_path_and_the_column_and_never_the_value() -> None:
    value = "made-up personal text 4417"
    values = {value: {"payments.csv:description"}}
    body = {"data": [{"id": "x"}, {"detail": {"note": f"before {value} after"}}]}

    lines = leaks_in("GET /api/merchants/M/orders", body, values, index_of(values))

    assert lines == [
        "GET /api/merchants/M/orders $.data[1].detail.note column payments.csv:description"
    ]
    assert all(value not in line for line in lines)


def test_the_finder_ignores_a_text_that_only_looks_like_the_start_of_a_value() -> None:
    values = {"made-up personal text 4417": {"payments.csv:description"}}
    body = {"a": "made-up personal text 4418", "b": "short", "c": ["made-up"]}
    assert leaks_in("GET /x", body, values, index_of(values)) == []


def test_the_finder_names_every_column_a_value_is_found_under() -> None:
    values = {"made-up personal text 4417": {"a.csv:x", "b.csv:y"}}
    lines = leaks_in("GET /x", {"k": "made-up personal text 4417"}, values, index_of(values))
    assert lines == ["GET /x $.k column a.csv:x", "GET /x $.k column b.csv:y"]


# --- the package ------------------------------------------------------------------------------


@pytest.mark.data
def test_no_answer_for_any_merchant_before_or_after_the_writes_holds_a_personal_value(
    data_root: Path, tmp_path: Path
) -> None:
    values = sensitive_values(data_root)
    # Every assertion below is on plain numbers: pytest prints what an assertion compares, and the
    # personal values and the answers' texts must never reach the output.
    value_count = len(values)
    assert value_count >= 100, f"{value_count} personal values: too few to look for"
    app = build_app(data_root, tmp_path / "workflow.sqlite3")
    users, merchants = merchants_of(app)
    merchant_count = len(merchants)
    assert merchant_count == 40, f"{merchant_count} merchants"
    walk = RecordingWalk()

    started = time.perf_counter()
    for merchant in merchants:
        walk.walk_merchant(app, users, merchant)  # before the command: nothing stored
    exit_code = run_create(data_root, tmp_path / "workflow.sqlite3").code
    assert exit_code == 0, f"the creation command exited {exit_code}"
    for merchant in merchants:
        walk.walk_merchant(app, users, merchant)  # after it, with the writes of the walk
    elapsed = time.perf_counter() - started

    answer_count, write_count = len(walk.texts), walk.writes
    assert answer_count > 5000, f"{answer_count} answers walked"
    assert write_count > 100, f"{write_count} writes made"
    leaks = all_leaks(walk, values)
    if leaks:
        pytest.fail(
            f"{len(leaks)} places hold a value of a personal column (route, path, column):\n"
            + "\n".join(leaks[:50]),
            pytrace=False,
        )
    assert elapsed < 600
