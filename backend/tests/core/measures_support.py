"""Shared helpers for the Analyze measures tests: the mini data set's scopes and runs, a run with
one record replaced, a sum of totals written from the structure of the type, a reader for the
tables of the generated figures file, and the comparison rules for the study's printed figures.

Nothing here calls the measures to work out an expectation. The sum of totals walks the fields of a
dataclass and adds them by the rule each field states; it is the statement of the sum invariant, not
a second implementation of a measure."""

import dataclasses
import functools
import re
from collections.abc import Sequence
from pathlib import Path
from types import MappingProxyType
from typing import Any

from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import MerchantRun, run_merchant
from mra.core.records import MerchantId, OrderId
from mra.core.scope import MerchantScope
from tests.core.causes_support import mini_dataset

P = DEFAULT_PARAMS
MINI = Path(__file__).resolve().parents[1] / "fixtures" / "mini"
REPO = Path(__file__).resolve().parents[3]
GENERATED = REPO / "docs" / "generated"


# --- the mini data set --------------------------------------------------------------------------


def mini_scope(merchant: str) -> MerchantScope:
    return mini_dataset().scope(MerchantId(merchant))


@functools.cache
def mini_run(merchant: str) -> MerchantRun:
    return run_merchant(mini_scope(merchant), P)


# --- a run with one record replaced ---------------------------------------------------------------


def with_assessment(run: MerchantRun, order_id: str, **changes: Any) -> MerchantRun:
    """The run with the order's assessment replaced by a copy that has `changes`."""
    key = OrderId(order_id)
    new = dataclasses.replace(run.assessments[key], **changes)
    return dataclasses.replace(run, assessments=MappingProxyType({**run.assessments, key: new}))


def with_evidence(run: MerchantRun, order_id: str, **changes: Any) -> MerchantRun:
    """The run with the order's evidence replaced by a copy that has `changes`."""
    key = OrderId(order_id)
    new = dataclasses.replace(run.evidence[key], **changes)
    return dataclasses.replace(run, evidence=MappingProxyType({**run.evidence, key: new}))


# --- a sum of totals, from the structure of the type ----------------------------------------------


def structural_sum(items: Sequence[Any]) -> Any:
    """The sum of dataclass values of one type: integers add, tuples of integers add place by
    place, nested dataclasses add field by field, the day histograms merge, the four counts by
    type add, and the two `oldest_*` fields take the largest part present."""
    first = items[0]
    values = {
        f.name: _sum_field(f.name, [getattr(item, f.name) for item in items])
        for f in dataclasses.fields(first)
    }
    return type(first)(**values)


def _sum_field(name: str, parts: list[Any]) -> Any:
    head = parts[0]
    if name.startswith("oldest_"):
        present = [part for part in parts if part is not None]
        return max(present) if present else None
    if name == "paid_days":
        merged: dict[int, int] = {}
        for histogram in parts:
            for days, count in histogram:
                merged[days] = merged.get(days, 0) + count
        return tuple(sorted(merged.items()))
    if name == "unresolved":
        return tuple((kind, sum(dict(part)[kind] for part in parts)) for kind, _ in head)
    if dataclasses.is_dataclass(head):
        return structural_sum(parts)
    if isinstance(head, tuple):
        return tuple(sum(column) for column in zip(*parts, strict=True))
    return sum(parts)


def field_differences(actual: Any, expected: Any) -> list[str]:
    """The names of the fields in which two dataclass values of one type differ."""
    return [
        f.name
        for f in dataclasses.fields(actual)
        if getattr(actual, f.name) != getattr(expected, f.name)
    ]


# --- the generated figures file -------------------------------------------------------------------


def split_row(line: str) -> list[str]:
    """The cells of one table line; a pipe written `\\|` stays inside its cell."""
    inner = line.strip()[1:-1]
    return [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", inner)]


def markdown_tables(text: str) -> dict[str, list[list[str]]]:
    """Heading line -> the rows of the table under it, header row first, separator row left out."""
    tables: dict[str, list[list[str]]] = {}
    heading = ""
    for line in text.split("\n"):
        if line.startswith("## "):
            heading = line
            tables[heading] = []
        elif heading and line.startswith("|"):
            cells = split_row(line)
            if not all(re.fullmatch(r":?-+:?", cell) for cell in cells):
                tables[heading].append(cells)
    return tables


# --- the comparison rules for the study's printed figures ---------------------------------------


def percent_agrees(printed: str, numerator: int, denominator: int) -> bool:
    """A percent printed with k decimals is read as the integer t = percent x 10^k, and it agrees
    with a rate of numerator n and denominator d when t == (2 * 10^(k+2) * n + d) // (2 * d): n/d
    x 100 rounded half up to k decimals, in integers, from n and d and never from the rate's
    bps."""
    decimals = len(printed.split(".")[1]) if "." in printed else 0
    t = int(printed.replace(".", ""))
    scale: int = 10 ** (decimals + 2)
    return t == (2 * scale * numerator + denominator) // (2 * denominator)


def median_agrees(printed: str, median_half_days: int | None) -> bool:
    """A median printed `x.y` (y is 0 or 5) agrees with twice the median, held in whole half days,
    when median_half_days == (2 * (10 * x + y)) // 10: `3.5` is 7 and `2.0` is 4."""
    whole, tenth = printed.split(".")
    return median_half_days == (2 * (10 * int(whole) + int(tenth))) // 10
