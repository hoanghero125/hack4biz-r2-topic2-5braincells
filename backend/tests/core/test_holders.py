"""Who holds the money not yet received: the holder of an order, the grouping of the receivables
by holder and the split of the overdue money by the ageing buckets.

Figures are literals worked out by hand from the rows written in each test. The ageing buckets are
the parameter `ageing_bucket_upper_days` (30, 60, 90): 0 to 30, 31 to 60, 61 to 90, over 90.
"""

import pytest

from mra.core.holders import HolderKind, Receivable, group_by_holder, holder_kind
from mra.core.params import DEFAULT_PARAMS as P


@pytest.mark.parametrize(
    ("methods", "kind"),
    [
        (["COD"], HolderKind.CARRIER),
        (["ESCROW"], HolderKind.MARKETPLACE),
        (["EWALLET"], HolderKind.WALLET),
        (["CARD"], HolderKind.GATEWAY),
        (["QR_GATEWAY", "QR_GATEWAY"], HolderKind.GATEWAY),
        (["VIETQR"], HolderKind.GATEWAY),
        (["TRANSFER"], HolderKind.GATEWAY),
        ([], HolderKind.UNKNOWN),
        (["CASH"], HolderKind.UNKNOWN),
        (["COD", "CARD"], HolderKind.UNKNOWN),
        (["EWALLET", "CARD"], HolderKind.UNKNOWN),
    ],
)
def test_holder_kind_follows_the_method_groups(methods: list[str], kind: HolderKind) -> None:
    assert holder_kind(methods, P) is kind


def row(
    order: str, kind: HolderKind, provider: str | None, amount: int, age: int | None
) -> Receivable:
    return Receivable(order, kind, provider, age is not None, amount, age)


ROWS = (
    row("a", HolderKind.CARRIER, "GHN", 700, 30),  # last day of the first bucket
    row("b", HolderKind.CARRIER, "GHN", 200, 31),  # first day of the second
    row("c", HolderKind.CARRIER, "JNT", 50, 90),  # last day of the third
    row("d", HolderKind.CARRIER, "JNT", 40, 91),  # over 90
    row("e", HolderKind.WALLET, "MOMO", 300, None),  # not yet due
    row("f", HolderKind.WALLET, "MOMO", 20, None),
    row("g", HolderKind.WALLET, "MOMO", 10, 0),
    row("h", HolderKind.UNKNOWN, None, 5, 12),
)


def test_groups_sum_each_holder_and_split_the_overdue_by_age() -> None:
    summary = group_by_holder(ROWS, P)
    by_key = {(g.kind, g.provider): g for g in summary.holders}
    assert set(by_key) == {
        (HolderKind.CARRIER, "GHN"),
        (HolderKind.CARRIER, "JNT"),
        (HolderKind.WALLET, "MOMO"),
        (HolderKind.UNKNOWN, None),
    }
    ghn = by_key[(HolderKind.CARRIER, "GHN")]
    assert (ghn.overdue_vnd, ghn.overdue_count, ghn.not_due_vnd, ghn.not_due_count) == (
        900,
        2,
        0,
        0,
    )
    assert ghn.overdue_by_age == (700, 200, 0, 0)
    jnt = by_key[(HolderKind.CARRIER, "JNT")]
    assert jnt.overdue_by_age == (0, 0, 50, 40) and jnt.overdue_vnd == 90
    momo = by_key[(HolderKind.WALLET, "MOMO")]
    assert (momo.not_due_vnd, momo.not_due_count) == (320, 2)
    assert (momo.overdue_vnd, momo.overdue_count) == (10, 1)
    assert momo.overdue_by_age == (10, 0, 0, 0)


def test_totals_are_the_sum_of_the_rows_and_of_the_holders() -> None:
    summary = group_by_holder(ROWS, P)
    assert (summary.overdue_vnd, summary.overdue_count) == (900 + 90 + 10 + 5, 6)
    assert (summary.not_due_vnd, summary.not_due_count) == (320, 2)
    assert summary.overdue_by_age == (700 + 10 + 5, 200, 50, 40)
    assert sum(g.overdue_vnd for g in summary.holders) == summary.overdue_vnd
    assert sum(g.not_due_vnd for g in summary.holders) == summary.not_due_vnd
    assert sum(summary.overdue_by_age) == summary.overdue_vnd


def test_buckets_come_from_the_parameter() -> None:
    summary = group_by_holder(ROWS, P)
    assert [(b.from_days, b.to_days) for b in summary.buckets] == [
        (0, 30),
        (31, 60),
        (61, 90),
        (91, None),
    ]


def test_holders_are_listed_largest_overdue_first_then_largest_not_due() -> None:
    summary = group_by_holder(ROWS, P)
    assert [(g.kind, g.provider) for g in summary.holders] == [
        (HolderKind.CARRIER, "GHN"),  # 900 overdue
        (HolderKind.CARRIER, "JNT"),  # 90
        (HolderKind.WALLET, "MOMO"),  # 10
        (HolderKind.UNKNOWN, None),  # 5
    ]


def test_a_holder_with_only_money_not_yet_due_is_listed_after_those_with_overdue() -> None:
    rows = (
        row("a", HolderKind.GATEWAY, "VNPAY", 900, None),
        row("b", HolderKind.WALLET, "MOMO", 1, 5),
    )
    summary = group_by_holder(rows, P)
    assert [g.provider for g in summary.holders] == ["MOMO", "VNPAY"]


def test_no_rows_give_no_holders_and_zero_totals() -> None:
    summary = group_by_holder((), P)
    assert summary.holders == ()
    assert (summary.overdue_vnd, summary.not_due_vnd) == (0, 0)
    assert summary.overdue_by_age == (0, 0, 0, 0)
