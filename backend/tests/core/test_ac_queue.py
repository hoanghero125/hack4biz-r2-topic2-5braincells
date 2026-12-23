"""AC-152, AC-181, AC-183, AC-192 and AC-160: the action queue in `mra.core.queue` and the run
identity in `mra.core.pipeline`.

The queue turns a merchant's run and the policy's decisions into entries (one per order finding,
one per cause-pending order, one per merchant-level record), each with its deciding order, its
figures, its state and its rank. Everything runs on the mini data set; the expectations are
literals worked out from its README (`tests/fixtures/mini/README.md`) and from the levels of the
queue's design (BRD R-26), never computed by the code under test. `mra.core.queue` is looked up
inside each test, so each test fails on its own while the module does not exist.
"""

import functools
import importlib
import re
from dataclasses import replace
from datetime import date
from typing import Any, cast

import pytest

from mra.core.params import DEFAULT_PARAMS as P
from mra.core.params import Kind, Param
from mra.core.pipeline import MerchantRun, run_all, run_merchant
from mra.core.policy import NoAction, ProposalPlan, Wait, decide
from mra.core.records import MerchantId, OrderId
from tests.core.causes_support import mini_dataset
from tests.core.policy_support import synthetic_pair

# BRD R-26 levels by code, as the design of the queue states them (customer money 1, a chargeback
# 2, overdue COD 3, money at risk with a provider 4, owed by a customer or missing 5, book
# corrections 6, in transit 7).
LEVELS = {
    "DUPLICATE_CAPTURE": 1,
    "CANCEL_NOT_REFUNDED": 1,
    "CHARGEBACK": 2,
    "COD_NOT_REMITTED": 3,
    "SETTLEMENT_LATE": 4,
    "PROVIDER_HOLD": 4,
    "FEE_OVERCHARGE": 4,
    "SHIPPING_OMITTED": 4,
    "PAYOUT_NETTING": 4,
    "PARTIAL_PAYMENT": 5,
    "FALSE_PAYMENT_SUCCESS": 5,
    "CASH_DRAWER_SHORT": 5,
    "ORDER_MAPPING_ERROR": 5,
    "CAUSE_PENDING": 5,
    "SHORT_CASH_DAY": 5,
    "FEE_NOT_ACCRUED": 6,
    "COMMISSION_NOT_ACCRUED": 6,
    "WITHHOLDING_NOT_ACCRUED": 6,
    "PLATFORM_SUBSIDY_MISSING": 6,
    "STALE_FEE_SCHEDULE": 6,
    "REFUND_NOT_SYNCED": 6,
    "TRANSFER_UNMATCHED": 6,
    "PERIOD_COST_ADJUSTMENT": 6,
    "BANK_INTEREST": 6,
    "BANK_FEE": 6,
    "OWNER_TOPUP": 6,
    "UNEXPLAINED": 6,
    "IN_TRANSIT": 7,
}
PRIORITY = {1: "HIGH", 2: "HIGH", 3: "MEDIUM", 4: "MEDIUM", 5: "MEDIUM", 6: "LOW", 7: "LOW"}
STATES = ("WATCHING", "AWAITING_DETERMINATION", "OPEN", "PROPOSED", "CLOSED")


def queue() -> Any:
    """`mra.core.queue`, looked up when the test runs."""
    return importlib.import_module("mra.core.queue")


@functools.cache
def mini(merchant_id: str) -> tuple[MerchantRun, dict[OrderId, Any], tuple[Any, ...]]:
    """The run of a mini merchant, the policy's decision for each of its orders with no answer,
    and the queue's entries."""
    run = run_merchant(mini_dataset().scope(MerchantId(merchant_id)), P)
    decisions = {oid: decide(run, oid, P) for oid in run.assessments}
    return run, decisions, queue().queue_entries(run, decisions, P)


def entry(merchant_id: str, key: str) -> Any:
    entries = [e for e in mini(merchant_id)[2] if e.key == key]
    assert len(entries) == 1, f"{len(entries)} entries with key {key}"
    return entries[0]


def entry_of(merchant_id: str, order_id: str, code: str | None = None) -> Any:
    """The one entry whose deciding order is `order_id` and that is the order's primary (or the
    one of that code)."""
    found = [
        e
        for e in mini(merchant_id)[2]
        if e.deciding_order_id == order_id and (e.code == code if code else e.is_primary)
    ]
    assert len(found) == 1, f"{len(found)} entries for {order_id} {code}"
    return found[0]


def d0(merchant_id: str, order_id: str) -> Any:
    return mini(merchant_id)[1][OrderId(order_id)]


def now_of(merchant_id: str, e: Any, answer: str | None = None) -> Any:
    run, decisions, _ = mini(merchant_id)
    return queue().decision_now(run, e, decisions, answer, P)


# --- which entries exist -------------------------------------------------------------------------


@pytest.mark.parametrize("merchant_id", ["MCH-A", "MCH-B", "MCH-C"])
def test_ac152_one_entry_per_finding_per_cause_pending_order_and_per_merchant_record(
    merchant_id: str,
) -> None:
    run, _, entries = mini(merchant_id)
    by_kind: dict[str, int] = {}
    for e in entries:
        by_kind[e.kind] = by_kind.get(e.kind, 0) + 1
    pending = [o for o, a in run.assessments.items() if a.primary == "CAUSE_PENDING"]
    assert by_kind.get("ORDER_FINDING", 0) == len(run.findings)
    assert by_kind.get("CAUSE_PENDING", 0) == len(pending)
    assert by_kind.get("MERCHANT_LEVEL", 0) == len(run.merchant_findings)
    assert len({e.key for e in entries}) == len(entries)
    assert set(by_kind) <= {"ORDER_FINDING", "CAUSE_PENDING", "MERCHANT_LEVEL"}


def test_ac152_a_matched_order_and_a_waiting_only_order_have_no_cause_pending_entry() -> None:
    _, _, entries = mini("MCH-A")
    assert not [e for e in entries if e.deciding_order_id == "ORD-0001"]  # matched
    pending_keys = {e.key for e in entries if e.kind == "CAUSE_PENDING"}
    assert pending_keys == {"ORD-0012"}  # the one cause-pending order of MCH-A


def test_ac152_a_cause_pending_entry_is_keyed_by_the_order_id() -> None:
    e = entry("MCH-A", "ORD-0012")
    assert (e.kind, e.code, e.deciding_order_id, e.order_ids) == (
        "CAUSE_PENDING",
        "CAUSE_PENDING",
        "ORD-0012",
        ("ORD-0012",),
    )
    assert e.is_primary
    assert e.tie == "NONE"
    assert e.explained_amount_vnd is None
    assert e.difference_type == "BOOKKEEPING"
    assert e.exposure_vnd == 0  # README: ORD-0012 exposure 0
    # ORD-0052: exposure 150,000 (README), a LOSS
    c = entry("MCH-C", "ORD-0052")
    assert (c.exposure_vnd, c.difference_type, c.amount_vnd) == (150_000, "LOSS", 150_000)


def test_ac152_the_merchant_level_entries_by_kind_over_the_three_merchants() -> None:
    # README, "Merchant level": kind -> (lines, sum of the amounts with the statement's sign)
    want = {
        "PERIOD_COST_ADJUSTMENT": (1, -50_000),
        "BANK_INTEREST": (7, 435_000),
        "BANK_FEE": (3, -33_000),
        "OWNER_TOPUP": (1, 5_000_000),
        "UNEXPLAINED": (3, -427_000),
    }
    got: dict[str, list[int]] = {}
    for merchant_id in ("MCH-A", "MCH-B", "MCH-C"):
        for e in mini(merchant_id)[2]:
            if e.kind == "MERCHANT_LEVEL":
                got.setdefault(e.code, []).append(e.explained_amount_vnd)
    assert {k: (len(v), sum(v)) for k, v in got.items()} == want


def test_ac152_a_merchant_level_entry_has_no_order_no_tie_and_no_labels() -> None:
    interest = [e for e in mini("MCH-A")[2] if e.code == "BANK_INTEREST"]
    assert interest
    for e in interest:
        assert e.deciding_order_id is None
        assert e.order_ids == ()
        assert (e.tie, e.difference_type, e.exposure_vnd, e.labels) == (
            "NONE",
            "BOOKKEEPING",
            0,
            (),
        )
        assert e.book_gap_vnd is None
        assert re.fullmatch(r"BANK_INTEREST:[a-z_]+:\S+", e.key), e.key  # <kind>:<table>:<id>
        assert e.first_reference_day is None


# --- the order a finding is decided on -------------------------------------------


def test_ac183_a_pair_is_decided_on_the_order_that_carries_its_exposure() -> None:
    run, _, _ = mini("MCH-B")
    (pair,) = [f for f in run.findings.values() if len(f.orders) == 2]
    assert sorted(str(o) for o in pair.orders) == ["ORD-0036", "ORD-0037"]
    # README: ORD-0036 exposure 150,000, ORD-0037 exposure 0
    assert queue().deciding_order(run, pair.finding_id, P) == "ORD-0036"
    e = entry("MCH-B", pair.finding_id)
    assert e.deciding_order_id == "ORD-0036"
    assert set(e.order_ids) == {"ORD-0036", "ORD-0037"}
    assert e.exposure_vnd == 150_000  # 150,000 + 0
    assert e.difference_type == "LOSS"  # the deciding order's
    assert "CONFLICTING_EVIDENCE" in e.labels
    assert e.tie == "CONFLICTING"


def test_ac183_the_deciding_order_does_not_come_from_the_order_of_identifiers() -> None:
    """The synthetic pair links the order system to `O-K92` and the gateway reference to `O-3QX`:
    the order that decides is the linked one, which sorts after the other."""
    scope, oms_order, gateway_order = synthetic_pair()
    assert gateway_order < oms_order
    run = run_merchant(scope, P)
    (pair,) = [f for f in run.findings.values() if len(f.orders) == 2]
    assert queue().deciding_order(run, pair.finding_id, P) == oms_order


def test_ac183_each_other_kind_of_key() -> None:
    run, _, _ = mini("MCH-A")
    assert queue().deciding_order(run, "ORD-0012", P) == "ORD-0012"  # a cause-pending order
    single = run.assessments[OrderId("ORD-0008")].findings[0].finding_id
    assert queue().deciding_order(run, single, P) == "ORD-0008"  # a finding on one order
    assert queue().deciding_order(run, "ORD-9999", P) is None  # not in the run
    assert queue().deciding_order(run, "BANK_INTEREST:bank_statement:BNK-NONE", P) is None
    assert queue().deciding_order(run, "NO-SUCH-FINDING", P) is None


def test_ac183_a_matched_order_is_not_a_key() -> None:
    run, _, _ = mini("MCH-A")
    assert queue().deciding_order(run, "ORD-0001", P) is None


# --- figures, levels, priority --------------------------------------------------------------------


@pytest.mark.parametrize("merchant_id", ["MCH-A", "MCH-B", "MCH-C"])
def test_ac151_every_entry_has_the_level_of_its_code_and_a_wait_has_level_7(
    merchant_id: str,
) -> None:
    _, decisions, entries = mini(merchant_id)
    for e in entries:
        waits = e.deciding_order_id is not None and isinstance(decisions[e.deciding_order_id], Wait)
        level = 7 if waits else LEVELS[e.code]
        assert e.level == level, (e.key, e.code)
        assert e.priority == PRIORITY[e.level], (e.key, e.level)


def test_ac150_the_priorities_of_the_examples() -> None:
    assert entry_of("MCH-C", "ORD-0046").priority == "HIGH"  # CHARGEBACK, level 2
    assert entry_of("MCH-A", "ORD-0017", "DUPLICATE_CAPTURE").priority == "HIGH"  # level 1
    assert entry("MCH-A", "ORD-0012").priority == "MEDIUM"  # CAUSE_PENDING, level 5
    assert entry_of("MCH-C", "ORD-0043").priority == "MEDIUM"  # COD_NOT_REMITTED, level 3
    assert entry_of("MCH-A", "ORD-0009").priority == "LOW"  # STALE_FEE_SCHEDULE, level 6
    assert all(e.priority == "LOW" for e in mini("MCH-A")[2] if e.code == "BANK_INTEREST")


def test_ac181_a_wait_ranks_at_level_7_whatever_its_code() -> None:
    """A run in which a wait's primary is not `IN_TRANSIT`: every wait of the mini data set is
    in transit, so the decision of ORD-0038 (a fee overcharge, level 4) is replaced by the wait
    of ORD-0028 with another code, and its entry is at level 7."""
    run, decisions, _ = mini("MCH-B")
    wait = decisions[OrderId("ORD-0028")]
    assert isinstance(wait, Wait)
    assert wait.cause_code == "IN_TRANSIT"
    assert isinstance(decisions[OrderId("ORD-0038")], ProposalPlan)
    changed = dict(decisions)
    changed[OrderId("ORD-0038")] = replace(
        wait, order_id=OrderId("ORD-0038"), cause_code="FEE_OVERCHARGE"
    )
    entries = queue().queue_entries(run, changed, P)
    fee = [e for e in entries if e.deciding_order_id == "ORD-0038" and e.is_primary]
    assert len(fee) == 1
    assert fee[0].code == "FEE_OVERCHARGE"
    assert (fee[0].level, fee[0].priority) == (7, "LOW")
    untouched = [e for e in mini("MCH-B")[2] if e.deciding_order_id == "ORD-0038"]
    assert untouched[0].level == 4  # without the substitution the code's own level


def test_ac181_the_waiting_entries_of_the_mini_data_set_are_at_level_7() -> None:
    waiting = {
        "MCH-A": ["ORD-0015"],
        "MCH-B": ["ORD-0028", "ORD-0029", "ORD-0030", "ORD-0031"],
        "MCH-C": ["ORD-0045", "ORD-0054"],
    }
    for merchant_id, orders in waiting.items():
        for order_id in orders:
            e = entry_of(merchant_id, order_id)
            assert (e.code, e.level, e.priority) == ("IN_TRANSIT", 7, "LOW"), order_id


def test_ac152_a_further_finding_is_its_own_open_entry_with_no_exposure() -> None:
    plan = d0("MCH-C", "ORD-0050")
    assert isinstance(plan, ProposalPlan)
    (uncovered,) = plan.uncovered
    assert uncovered.code == "PLATFORM_SUBSIDY_MISSING"
    e = entry("MCH-C", uncovered.finding_id)
    assert not e.is_primary
    assert e.deciding_order_id == "ORD-0050"
    assert e.exposure_vnd == 0  # an order is sized once
    assert e.level == 6


def test_ac152_the_amount_the_queue_ranks_by_is_never_negative() -> None:
    e = entry_of("MCH-A", "ORD-0017", "DUPLICATE_CAPTURE")
    assert e.exposure_vnd == -396_480  # README: 198,240 x 2 held, entitlement 0
    assert e.amount_vnd == 396_480
    assert entry_of("MCH-A", "ORD-0008").amount_vnd == 297_360  # README: 297,360 - 594,720
    assert entry_of("MCH-A", "ORD-0016").amount_vnd == 148_680
    assert all(e.amount_vnd >= 0 for m in ("MCH-A", "MCH-B", "MCH-C") for e in mini(m)[2])


# --- the order of the queue --------------------------------------------------------------------


@pytest.mark.parametrize("merchant_id", ["MCH-A", "MCH-B", "MCH-C"])
def test_ac152_the_entries_come_in_the_order_of_the_rule(merchant_id: str) -> None:
    """Level, then the larger amount, then the older, then the earlier reference date (none after
    every date), then the key."""

    def rank(e: Any) -> tuple[Any, ...]:
        first = (1, date.max) if e.first_reference_day is None else (0, e.first_reference_day)
        return (e.level, -e.amount_vnd, e.since, first, e.key)

    entries = mini(merchant_id)[2]
    assert list(entries) == sorted(entries, key=rank)


def test_ac152_customer_money_comes_first_and_the_larger_amount_first() -> None:
    entries = mini("MCH-A")[2]
    assert entries[0].level == 1
    level_1 = [e for e in entries if e.level == 1]
    assert [e.amount_vnd for e in level_1] == sorted((e.amount_vnd for e in level_1), reverse=True)
    assert entries[0].deciding_order_id == "ORD-0017"  # 396,480 is the largest held
    assert entries[-1].level == 6 or entries[-1].level == 7


def test_ac152_the_same_input_gives_the_same_entries() -> None:
    run, decisions, entries = mini("MCH-A")
    assert queue().queue_entries(run, decisions, P) == entries


# --- the current decision and the state of an entry ----------------------------------------------


def test_ac152_decision_now_is_the_deciding_orders_decision_until_an_answer_is_stored() -> None:
    e = entry("MCH-A", "ORD-0012")
    now = now_of("MCH-A", e)
    assert isinstance(now, ProposalPlan)
    assert now.needs_person
    assert now == d0("MCH-A", "ORD-0012")


def test_ac152_decision_now_with_a_stored_answer_decides_again_with_it() -> None:
    e = entry("MCH-A", "ORD-0012")
    released = now_of("MCH-A", e, "ACCEPT_RULES")
    assert isinstance(released, ProposalPlan)
    assert not released.needs_person
    assert released.action_amount_vnd == 0

    run, _, _ = mini("MCH-B")
    (pair,) = [f for f in run.findings.values() if len(f.orders) == 2]
    pair_entry = entry("MCH-B", pair.finding_id)
    linked = now_of("MCH-B", pair_entry, "ACCEPT_GATEWAY_LINK")
    assert isinstance(linked, ProposalPlan)
    assert [str(c.kind) for c in linked.components] == ["LINK_CORRECTION", "BOOK_CORRECTION"]
    deferred = now_of("MCH-B", pair_entry, "DEFER")
    assert isinstance(deferred, NoAction)
    assert str(deferred.reason) == "DEFERRED"


def test_ac152_decision_now_is_none_for_a_merchant_record_and_a_refused_answer() -> None:
    interest = next(e for e in mini("MCH-A")[2] if e.code == "BANK_INTEREST")
    assert now_of("MCH-A", interest) is None
    assert now_of("MCH-A", entry("MCH-A", "ORD-0012"), "ACCEPT_AGENT") is None


def test_ac152_an_answer_is_ignored_for_an_order_that_is_not_sent_to_a_person() -> None:
    e = entry_of("MCH-C", "ORD-0043")
    assert now_of("MCH-C", e, "ACCEPT_RULES") == d0("MCH-C", "ORD-0043")


def state(e: Any, now: Any, proposal_state: str | None, determined: bool = False) -> str:
    result: str = queue().entry_state(e, now, proposal_state, determined)
    return result


def test_ac40_row_1_a_merchant_level_record_is_open() -> None:
    interest = next(e for e in mini("MCH-A")[2] if e.code == "BANK_INTEREST")
    assert state(interest, None, None) == "OPEN"
    assert state(interest, None, "PROPOSED") == "OPEN"


def test_ac40_row_2_a_further_finding_is_open_whatever_the_orders_proposal_says() -> None:
    plan = d0("MCH-C", "ORD-0050")
    further = entry("MCH-C", plan.uncovered[0].finding_id)
    for proposal_state in (None, "NEEDS_DETERMINATION", "PROPOSED", "REJECTED"):
        assert state(further, plan, proposal_state) == "OPEN"


@pytest.mark.parametrize("proposal_state", ["NEEDS_DETERMINATION", "DEFERRED"])
def test_ac40_row_3_a_held_or_deferred_proposal_awaits_a_determination(
    proposal_state: str,
) -> None:
    e = entry("MCH-A", "ORD-0012")
    assert state(e, d0("MCH-A", "ORD-0012"), proposal_state) == "AWAITING_DETERMINATION"


@pytest.mark.parametrize(
    "proposal_state", ["PROPOSED", "AWAITING_SECOND", "APPROVED", "EXPORTED", "SENT", "REJECTED"]
)
def test_ac40_row_4_a_proposal_not_yet_closed_reads_proposed(proposal_state: str) -> None:
    """F20: an approved, exported or sent case is followed until it is closed, so its finding
    stays in hand; exporting or sending is not closing. F11: a returned proposal goes back to
    drafting, so its case still waits for a person."""
    e = entry_of("MCH-C", "ORD-0043")
    assert state(e, d0("MCH-C", "ORD-0043"), proposal_state) == "PROPOSED"


def test_ac40_row_5_a_proposal_a_person_closed_reads_closed() -> None:
    e = entry_of("MCH-C", "ORD-0043")
    assert state(e, d0("MCH-C", "ORD-0043"), "CLOSED") == "CLOSED"


def test_ac40_row_6_no_proposal_and_a_wait_is_watching() -> None:
    e = entry_of("MCH-B", "ORD-0028")
    assert state(e, d0("MCH-B", "ORD-0028"), None) == "WATCHING"


def test_ac40_row_7_no_proposal_and_a_deferral_still_awaits_a_determination() -> None:
    e = entry("MCH-C", "ORD-0052")
    deferred = now_of("MCH-C", e, "DEFER")
    assert state(e, deferred, None, True) == "AWAITING_DETERMINATION"
    assert queue().put_off("AWAITING_DETERMINATION", "DEFER") is True
    assert queue().put_off("AWAITING_DETERMINATION", None) is False
    assert queue().put_off("OPEN", "DEFER") is False  # a further finding of the same order


def test_ac40_row_8_a_plan_sent_to_a_person_with_no_answer_awaits_one() -> None:
    run, _, _ = mini("MCH-B")
    (pair,) = [f for f in run.findings.values() if len(f.orders) == 2]
    pair_entry = entry("MCH-B", pair.finding_id)
    assert state(pair_entry, d0("MCH-B", "ORD-0036"), None, False) == "AWAITING_DETERMINATION"
    # a plan the store refuses to hold before an answer (a refund and a second finding)
    dup = entry_of("MCH-A", "ORD-0017", "DUPLICATE_CAPTURE")
    assert state(dup, d0("MCH-A", "ORD-0017"), None, False) == "AWAITING_DETERMINATION"


def test_ac40_row_9_otherwise_open() -> None:
    e = entry_of("MCH-C", "ORD-0043")
    assert state(e, d0("MCH-C", "ORD-0043"), None) == "OPEN"
    # a plan sent to a person whose answer is stored, with no proposal yet
    pending = entry("MCH-A", "ORD-0012")
    released = now_of("MCH-A", pending, "ACCEPT_RULES")
    assert state(pending, released, None, True) == "OPEN"


def test_ac40_every_state_the_function_returns_is_one_of_the_five() -> None:
    e = entry_of("MCH-C", "ORD-0043")
    plan = d0("MCH-C", "ORD-0043")
    for proposal_state in (
        None,
        "NEEDS_DETERMINATION",
        "PROPOSED",
        "AWAITING_SECOND",
        "APPROVED",
        "REJECTED",
        "EXPORTED",
        "SENT",
        "CLOSED",
        "DEFERRED",
    ):
        assert state(e, plan, proposal_state) in STATES


# --- awaitingMe ----------------------------------------------------------------------------------


@pytest.mark.parametrize("proposal_state", ["PROPOSED", "AWAITING_SECOND"])
def test_ac67_awaits_is_true_for_an_open_proposal_unchanged_and_not_yet_decided(
    proposal_state: str,
) -> None:
    assert queue().awaits(proposal_state, False, False) is True
    assert queue().awaits(proposal_state, True, False) is False  # the finding changed
    assert queue().awaits(proposal_state, False, True) is False  # this person has decided


@pytest.mark.parametrize(
    "proposal_state",
    [
        "NEEDS_DETERMINATION",
        "APPROVED",
        "REJECTED",
        "SUPERSEDED",
        "DEFERRED",
        "EXPORTED",
        "SENT",
        "CLOSED",
    ],
)
def test_ac67_awaits_is_false_for_every_other_state(proposal_state: str) -> None:
    assert queue().awaits(proposal_state, False, False) is False


def test_us26_a_second_approver_is_missing_only_when_everyone_who_may_approve_has_decided() -> None:
    lacks = queue().lacks_second_approver
    assert lacks("AWAITING_SECOND", {"owner"}, {"owner"}) is True
    assert lacks("AWAITING_SECOND", {"owner", "accountant"}, {"owner"}) is False
    assert lacks("PROPOSED", {"owner"}, set()) is False  # the first approval is still to come
    assert lacks("APPROVED", {"owner"}, {"owner"}) is False


# --- which entry takes an answer ------------------------------------------------------------------


def accepts(e: Any, decision: Any, st: str) -> bool:
    result: bool = queue().accepts_determination(e, decision, st)
    return result


def test_ac192_a_subject_entry_awaiting_an_answer_accepts_one() -> None:
    run, _, _ = mini("MCH-B")
    (pair,) = [f for f in run.findings.values() if len(f.orders) == 2]
    assert accepts(
        entry("MCH-B", pair.finding_id), d0("MCH-B", "ORD-0036"), "AWAITING_DETERMINATION"
    )
    assert accepts(entry("MCH-A", "ORD-0012"), d0("MCH-A", "ORD-0012"), "AWAITING_DETERMINATION")
    assert accepts(entry("MCH-C", "ORD-0052"), d0("MCH-C", "ORD-0052"), "AWAITING_DETERMINATION")
    # a plan the store refuses to hold before an answer, and a primary with a second finding
    assert accepts(
        entry_of("MCH-A", "ORD-0017", "DUPLICATE_CAPTURE"),
        d0("MCH-A", "ORD-0017"),
        "AWAITING_DETERMINATION",
    )
    assert accepts(
        entry_of("MCH-C", "ORD-0050", "FEE_OVERCHARGE"),
        d0("MCH-C", "ORD-0050"),
        "AWAITING_DETERMINATION",
    )


@pytest.mark.parametrize("not_awaiting", ["OPEN", "PROPOSED", "CLOSED", "WATCHING"])
def test_ac192_a_subject_entry_already_determined_or_in_any_other_state_accepts_none(
    not_awaiting: str,
) -> None:
    e = entry("MCH-A", "ORD-0012")
    assert not accepts(e, d0("MCH-A", "ORD-0012"), not_awaiting)


def test_ac192_a_further_finding_accepts_none() -> None:
    plan = d0("MCH-C", "ORD-0050")
    further = entry("MCH-C", plan.uncovered[0].finding_id)
    assert not accepts(further, plan, "AWAITING_DETERMINATION")
    assert not accepts(further, plan, "OPEN")


def test_ac192_a_waiting_finding_accepts_none() -> None:
    e = entry_of("MCH-B", "ORD-0028")
    assert not accepts(e, d0("MCH-B", "ORD-0028"), "WATCHING")
    assert not accepts(e, d0("MCH-B", "ORD-0028"), "AWAITING_DETERMINATION")


def test_ac192_a_merchant_level_record_accepts_none() -> None:
    interest = next(e for e in mini("MCH-A")[2] if e.code == "BANK_INTEREST")
    assert not accepts(interest, None, "OPEN")
    assert not accepts(interest, None, "AWAITING_DETERMINATION")


def test_ac192_an_entry_whose_orders_decision_is_not_a_plan_accepts_none() -> None:
    matched = d0("MCH-A", "ORD-0001")
    assert isinstance(matched, NoAction)
    assert not accepts(entry("MCH-A", "ORD-0012"), matched, "AWAITING_DETERMINATION")


def test_ac192_a_plan_that_is_not_sent_to_a_person_accepts_no_answer() -> None:
    e = entry_of("MCH-C", "ORD-0043")
    assert not accepts(e, d0("MCH-C", "ORD-0043"), "AWAITING_DETERMINATION")
    assert not accepts(e, d0("MCH-C", "ORD-0043"), "OPEN")


# --- the run id ---------------------------------------------------------------------


def identity(digest: str, p: Any) -> str:
    """`pipeline.run_identity`, looked up when the test runs."""
    found: str = importlib.import_module("mra.core.pipeline").run_identity(digest, p)
    return found


def test_ac160_run_identity_is_the_run_id_of_run_all() -> None:
    dataset = mini_dataset()
    run_id = identity(dataset.manifest_digest, P)
    assert re.fullmatch(r"[0-9a-f]{16}", run_id)
    assert run_id == run_all(dataset, P).run_id


def test_ac160_a_different_manifest_gives_a_different_run_id() -> None:
    dataset = mini_dataset()
    assert identity("0" * 64, P) != identity(dataset.manifest_digest, P)


def test_ac160_the_same_inputs_give_the_same_run_id() -> None:
    digest = mini_dataset().manifest_digest
    assert identity(digest, P) == identity(digest, P)


def test_ac160_the_run_id_depends_on_the_rule_parameters_the_queue_adds() -> None:
    """The two parameters of the queue are part of the parameters, so they enter the run id."""
    digest = mini_dataset().manifest_digest
    assert hasattr(P, "queue_levels") and hasattr(P, "queue_priority_by_level")
    other_levels = Param((("IN_TRANSIT", 1),), Kind.OURS, "a level changed by the test")
    changed = cast(Any, replace)(P, queue_levels=other_levels)
    assert identity(digest, changed) != identity(digest, P)
