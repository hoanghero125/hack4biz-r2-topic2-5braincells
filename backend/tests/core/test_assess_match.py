"""assess AC-2: the links of design 3.3, on hand-built records and on the data package."""

import tomllib
from dataclasses import replace
from pathlib import Path

import pytest

from mra.core.match import match_scope
from mra.core.records import (
    MerchantId,
    OrderId,
    PaymentId,
    Refund,
    RefundId,
    SettlementId,
    SettlementLineId,
)
from tests.core.assess_builders import (
    DataRun,
    World,
    gate_payment,
    load_data_run,
    mislinked_pairs,
)
from tests.core.test_ac_forecast import MID, at

EXPECTATIONS = Path(__file__).resolve().parents[1] / "data_expectations.toml"


def expectations() -> dict[str, dict[str, int]]:
    return tomllib.loads(EXPECTATIONS.read_text(encoding="utf-8"))


# --- hand-built records -------------------------------------------------------------------------


def test_assess_ac2_the_gateway_reference_is_trimmed_and_the_oms_link_is_kept_beside_it() -> None:
    w = World()
    order = w.add_order("O-A1", "REF-A", channel_order_ref_raw=" REF-A ")
    other = w.add_order("O-B1", "REF-B")
    pay = w.add_payment("P-1", other.order_id, " REF-A ", provider_order_ref="REF-A")
    links = match_scope(w.scope())
    assert links.order_of_payment[pay.payment_id] == order.order_id
    assert links.oms_order_of_payment[pay.payment_id] == other.order_id
    assert [p.payment_id for p in links.payments_by_order[order.order_id]] == [pay.payment_id]
    assert [p.payment_id for p in links.payments_by_oms_order[other.order_id]] == [pay.payment_id]


def test_assess_ac2_a_payment_of_another_merchant_is_not_attached_by_reference() -> None:
    w = World()
    order = w.add_order("O-A1", "REF-A")
    foreign = w.add_payment("P-1", order.order_id, "REF-A", merchant_id=MerchantId("M-OTHER"))
    links = match_scope(w.scope())
    assert foreign.payment_id not in links.order_of_payment
    assert order.order_id not in links.payments_by_order


def test_assess_ac2_a_conflict_is_flagged_on_both_orders_when_the_two_links_differ() -> None:
    w = World()
    oms_side = w.add_order("O-K92", "REF-K")
    gateway_side = w.add_order("O-3QX", "REF-Q")
    pay = w.add_payment("P-1", oms_side.order_id, "REF-Q")
    links = match_scope(w.scope())
    conflict = links.link_conflicts[pay.payment_id]
    assert conflict.payment_id == pay.payment_id
    assert conflict.gateway_order_id == gateway_side.order_id
    assert conflict.oms_order_id == oms_side.order_id
    assert links.conflicts_by_order[oms_side.order_id] == (conflict,)
    assert links.conflicts_by_order[gateway_side.order_id] == (conflict,)
    assert links.order_of_payment[pay.payment_id] == gateway_side.order_id


def test_assess_ac2_no_conflict_when_the_two_links_agree() -> None:
    w = World()
    order = w.add_order("O-K92", "REF-K")
    w.add_payment("P-1", order.order_id, "REF-K")
    links = match_scope(w.scope())
    assert not links.link_conflicts
    assert not links.conflicts_by_order


def test_assess_ac2_a_payout_line_reaches_its_payment_by_transaction_id() -> None:
    w = World()
    order = w.add_order("O-A1", "REF-A")
    pay = gate_payment(w, "p1", order)
    w.payout("S-1", [(pay, 100_000, 1_500)], at(2026, 9, 8).date())
    links = match_scope(w.scope())
    ids = [line.line_id for line in w.lines]
    assert len(ids) == 2
    assert all(links.payment_of_line[i] == pay.payment_id for i in ids)
    assert {line.line_id for line in links.lines_by_payment[pay.payment_id]} == set(ids)


def test_assess_ac2_a_keyed_line_that_reaches_no_payment_is_listed_and_a_keyless_one_is_not() -> (
    None
):
    w = World()
    order = w.add_order("O-A1", "REF-A")
    pay = gate_payment(w, "p1", order)
    w.payout("S-1", [(pay, 100_000, 1_500)], at(2026, 9, 8).date())
    template = w.lines[0]
    orphan = replace(template, line_id=SettlementLineId("L-orphan"), provider_txn_id="NOWHERE")
    keyless = replace(template, line_id=SettlementLineId("L-keyless"), provider_txn_id=None)
    w.lines.extend([orphan, keyless])
    links = match_scope(w.scope())
    assert [line.line_id for line in links.lines_without_payment] == [orphan.line_id]
    assert orphan.line_id not in links.payment_of_line
    assert keyless.line_id not in links.payment_of_line


def test_assess_ac2_a_payout_reaches_its_bank_line_by_bank_reference() -> None:
    w = World()
    order = w.add_order("O-A1", "REF-A")
    pay = gate_payment(w, "p1", order)
    w.payout("S-1", [(pay, 100_000, 1_500)], at(2026, 9, 8).date())
    links = match_scope(w.scope())
    assert links.bank_line_of_settlement[SettlementId("S-1")] == w.bank[0]
    assert links.settlements_without_bank_line == ()


def test_assess_ac2_a_payout_without_a_bank_credit_is_listed() -> None:
    w = World()
    order = w.add_order("O-A1", "REF-A")
    pay = gate_payment(w, "p1", order)
    w.payout("S-1", [(pay, 100_000, 1_500)], at(2026, 9, 8).date())
    w.bank.clear()
    links = match_scope(w.scope())
    assert SettlementId("S-1") not in links.bank_line_of_settlement
    assert links.settlements_without_bank_line == (SettlementId("S-1"),)


def test_assess_ac2_a_refund_reaches_its_payment_by_payment_id() -> None:
    w = World()
    order = w.add_order("O-A1", "REF-A")
    pay = gate_payment(w, "p1", order)
    refund = Refund(
        refund_id=RefundId("F-1"),
        payment_id=pay.payment_id,
        order_id=order.order_id,
        merchant_id=MID,
        provider_refund_id="PF-1",
        requested_at=at(2026, 9, 7, 12),
        completed_at=at(2026, 9, 7, 13),
        status="completed",
        amount_vnd=100_000,
        reason_code="CUSTOMER_REQUEST",
    )
    lost = Refund(
        refund_id=RefundId("F-2"),
        payment_id=PaymentId("P-unknown"),
        order_id=OrderId("O-A1"),
        merchant_id=MID,
        provider_refund_id="PF-2",
        requested_at=at(2026, 9, 7, 12),
        completed_at=None,
        status="requested",
        amount_vnd=5_000,
        reason_code="CUSTOMER_REQUEST",
    )
    w.refunds.extend([refund, lost])
    links = match_scope(w.scope())
    assert links.refunds_by_payment[pay.payment_id] == (refund,)
    assert links.refunds_without_payment == (lost,)


# --- the data package ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def data(data_root: Path) -> DataRun:
    return load_data_run(data_root)


@pytest.mark.data
def test_assess_ac2_every_payout_reaches_a_bank_line(data: DataRun) -> None:
    expected = expectations()["join_counts"]
    reached = sum(len(m.bank_line_of_settlement) for m in data.links.values())
    missing = sum(len(m.settlements_without_bank_line) for m in data.links.values())
    assert reached == expected["payouts"] == expected["payouts_reaching_bank_line"]
    assert missing == 0


@pytest.mark.data
def test_assess_ac2_payout_lines_with_a_transaction_id_reach_a_payment(data: DataRun) -> None:
    expected = expectations()["join_counts"]
    reached = sum(len(m.payment_of_line) for m in data.links.values())
    orphans = sum(len(m.lines_without_payment) for m in data.links.values())
    assert reached == expected["payout_lines_reaching_payment"]
    assert (
        orphans == expected["payout_lines_with_txn_id"] - expected["payout_lines_reaching_payment"]
    )


@pytest.mark.data
def test_assess_ac2_every_refund_reaches_its_payment(data: DataRun) -> None:
    expected = expectations()["join_counts"]
    reached = sum(len(rows) for m in data.links.values() for rows in m.refunds_by_payment.values())
    orphans = sum(len(m.refunds_without_payment) for m in data.links.values())
    assert reached == expected["refunds_reaching_payment"]
    assert orphans == expected["refunds"] - expected["refunds_reaching_payment"]


@pytest.mark.data
def test_assess_ac2_eight_payments_have_an_oms_link_that_differs_from_the_gateway(
    data: DataRun, data_root: Path
) -> None:
    expected = expectations()["join_counts"]
    conflicts = [c for m in data.links.values() for c in m.link_conflicts.values()]
    pairs = mislinked_pairs(data_root)
    assert len(conflicts) == expected["payments_oms_link_differs"] == len(pairs)
    assert {(c.oms_order_id, c.gateway_order_id) for c in conflicts} == set(pairs)
    unattached = sum(len(m.unattached) for m in data.links.values())
    assert unattached == expected["payments_unattached"]
    kept = sum(len(m.oms_order_of_payment) for m in data.links.values())
    assert kept == expected["payments"]
