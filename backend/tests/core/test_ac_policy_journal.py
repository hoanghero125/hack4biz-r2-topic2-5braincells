"""Journal lines (design 4.7): for every cause whose action changes the books, the
lines of the proposed correction, worked out by hand on the mini orders. The sub-ledger rows below
are the mini data set's `ar_subledger.csv` rows for each order; `apply_lines` posts the lines on
them and each case states what must hold afterwards."""

from dataclasses import fields, replace
from datetime import datetime

import pytest

from mra.core.params import DEFAULT_PARAMS
from mra.core.policy import Action, Determination, JournalLine
from mra.core.records import OrderId, Refund, RefundId, SettlementLineId
from mra.core.scope import MerchantScope
from tests.core.causes_support import scope_of
from tests.core.policy_support import (
    apply_lines,
    assessment_in,
    line_tuples,
    plan_in,
    plan_of,
    synthetic_pair,
)

COLUMNS = (
    "revenue_511_vnd",
    "vat_amount_vnd",
    "fee_booked_vnd",
    "commission_booked_vnd",
    "withholding_booked_vnd",
    "bank_booked_vnd",
    "cash_booked_vnd",
    "open_ar_vnd",
    "liability_3387_vnd",
)
CHART = {"111", "112", "131", "138", "3331", "3387", "511", "642", "6422", "811"}


def ledger(**booked: int) -> dict[str, int]:
    """A sub-ledger row: the columns not named are 0."""
    row = dict.fromkeys(COLUMNS, 0)
    row.update(booked)
    return row


# order, expected lines (order, account, debit, credit), the row before, the columns that must
# change and what they must be afterwards
CASES: list[tuple[str, list[tuple[str, str, int, int]], dict[str, int], dict[str, int]]] = [
    # STALE_FEE_SCHEDULE: Dr 642 gap, Cr 131 gap. 400,000 x 150 bps = 6,000 charged, 4,400 booked
    (
        "ORD-0009",
        [("ORD-0009", "131", 0, 1_600), ("ORD-0009", "642", 1_600, 0)],
        ledger(
            revenue_511_vnd=400_000,
            fee_booked_vnd=4_400,
            bank_booked_vnd=394_000,
            open_ar_vnd=1_600,
        ),
        {"open_ar_vnd": 0, "fee_booked_vnd": 6_000},  # the receivable falls by the gap
    ),
    # FEE_NOT_ACCRUED: the fee line 2,200 is paid and not booked
    (
        "ORD-0010",
        [("ORD-0010", "131", 0, 2_200), ("ORD-0010", "642", 2_200, 0)],
        ledger(revenue_511_vnd=250_000, bank_booked_vnd=247_800, open_ar_vnd=2_200),
        {"open_ar_vnd": 0, "fee_booked_vnd": 2_200},
    ),
    # COMMISSION_NOT_ACCRUED: Dr 6422 gap, Cr 131 gap; 500,000 x 950 bps = 47,500
    (
        "ORD-0040",
        [("ORD-0040", "131", 0, 47_500), ("ORD-0040", "6422", 47_500, 0)],
        ledger(
            revenue_511_vnd=454_546,
            vat_amount_vnd=45_454,
            fee_booked_vnd=10_000,
            bank_booked_vnd=442_500,
            open_ar_vnd=47_500,
        ),
        {"open_ar_vnd": 0, "commission_booked_vnd": 47_500},
    ),
    # WITHHOLDING_NOT_ACCRUED: Dr 811 gap, Cr 131 gap; 200,000 x 150 bps = 3,000
    (
        "ORD-0018",
        [("ORD-0018", "131", 0, 3_000), ("ORD-0018", "811", 3_000, 0)],
        ledger(
            revenue_511_vnd=200_000,
            fee_booked_vnd=3_000,
            commission_booked_vnd=16_000,
            bank_booked_vnd=178_000,
            open_ar_vnd=3_000,
        ),
        {"open_ar_vnd": 0, "withholding_booked_vnd": 3_000},
    ),
    # PLATFORM_SUBSIDY_MISSING: Dr 3387 gap, Cr 511 gap; the subsidy line is 40,000
    (
        "ORD-0049",
        [("ORD-0049", "3387", 40_000, 0), ("ORD-0049", "511", 0, 40_000)],
        ledger(
            revenue_511_vnd=400_000,
            fee_booked_vnd=5_400,
            commission_booked_vnd=32_000,
            bank_booked_vnd=402_600,
            liability_3387_vnd=40_000,
        ),
        {"liability_3387_vnd": 0},  # the 3387 balance is 0
    ),
    # REFUND_NOT_SYNCED: the completed refund 120,000 equals the revenue booked (no VAT): Dr 511,
    # Cr 112 for the part deducted by the payout's refund line
    (
        "ORD-0011",
        [("ORD-0011", "112", 0, 120_000), ("ORD-0011", "511", 120_000, 0)],
        ledger(revenue_511_vnd=120_000, bank_booked_vnd=120_000),
        # the money received is 120,000 sale - 120,000 refund = 0: the bank booked equals it
        {"bank_booked_vnd": 0, "cash_booked_vnd": 0},
    ),
    # DUPLICATE_CAPTURE: X = 594,720 received - 297,360 bank booked; F = 5,280 charged - 2,640
    # booked; Cr 3387 X + F (what is owed back for the extra capture)
    (
        "ORD-0008",
        [
            ("ORD-0008", "112", 297_360, 0),
            ("ORD-0008", "3387", 0, 300_000),
            ("ORD-0008", "642", 2_640, 0),
        ],
        ledger(revenue_511_vnd=300_000, fee_booked_vnd=2_640, bank_booked_vnd=297_360),
        {"bank_booked_vnd": 594_720, "fee_booked_vnd": 5_280, "liability_3387_vnd": 300_000},
    ),
    # CHARGEBACK: D = 350,000 tied debit, H = 100,000 handling (the parameter);
    # Dr 138 D - H, Dr 642 H, Cr 112 D. Account 138 has no column in the sub-ledger.
    (
        "ORD-0046",
        [
            ("ORD-0046", "112", 0, 350_000),
            ("ORD-0046", "138", 250_000, 0),
            ("ORD-0046", "642", 100_000, 0),
        ],
        ledger(revenue_511_vnd=250_000, fee_booked_vnd=4_400, bank_booked_vnd=245_600),
        # money received 245,600 - 350,000 = -104,400; the fee booked is the charge plus the 100,000
        {"bank_booked_vnd": -104_400, "fee_booked_vnd": 104_400},
    ),
    # TRANSFER_UNMATCHED (APPLY_BANK_CREDIT): Dr 112 C, Cr 131 C, C = the matched credit 200,000
    (
        "ORD-0051",
        [("ORD-0051", "112", 200_000, 0), ("ORD-0051", "131", 0, 200_000)],
        ledger(revenue_511_vnd=200_000, open_ar_vnd=200_000),
        {"bank_booked_vnd": 200_000, "open_ar_vnd": 0},  # received 200,000, nothing open
    ),
]


@pytest.mark.parametrize(("order_id", "lines", "before", "after"), CASES, ids=[c[0] for c in CASES])
def test_ac6_the_lines_of_each_cause(
    order_id: str,
    lines: list[tuple[str, str, int, int]],
    before: dict[str, int],
    after: dict[str, int],
) -> None:
    plan = plan_of(order_id)
    assert line_tuples(plan.journal_lines) == lines


@pytest.mark.parametrize(("order_id", "lines", "before", "after"), CASES, ids=[c[0] for c in CASES])
def test_ac6_after_the_entry_the_books_say_what_the_design_states(
    order_id: str,
    lines: list[tuple[str, str, int, int]],
    before: dict[str, int],
    after: dict[str, int],
) -> None:
    plan = plan_of(order_id)
    posted = apply_lines(before, order_id, plan.journal_lines)
    for column, value in after.items():
        assert posted[column] == value, column


# --- ORD-0017: the same shape on a cancelled order -----------------------------------------------


def test_ac6_a_duplicate_capture_on_a_cancelled_order() -> None:
    # X = 396,480 received - 198,240 booked; F = 3,520 charged - 1,760 booked
    plan = plan_of("ORD-0017")
    assert line_tuples(plan.journal_lines) == [
        ("ORD-0017", "112", 198_240, 0),
        ("ORD-0017", "3387", 0, 200_000),
        ("ORD-0017", "642", 1_760, 0),
    ]
    row = ledger(revenue_511_vnd=200_000, fee_booked_vnd=1_760, bank_booked_vnd=198_240)
    posted = apply_lines(row, "ORD-0017", plan.journal_lines)
    assert posted["bank_booked_vnd"] == 396_480
    assert posted["fee_booked_vnd"] == 3_520


# --- the mis-linked pair -------------------------------------------------------------------------


def test_ac6_the_gateway_answer_on_the_mini_pair_leaves_each_order_with_the_right_receivable() -> (
    None
):
    plan = plan_of("ORD-0036", determination=Determination.ACCEPT_GATEWAY_LINK)
    unpaid = ledger(revenue_511_vnd=136_364, vat_amount_vnd=13_636, bank_booked_vnd=150_000)
    holder = ledger(revenue_511_vnd=136_364, vat_amount_vnd=13_636, open_ar_vnd=150_000)
    # U = ORD-0036: its open receivable becomes its payable; G = ORD-0037: it falls by the receipt
    assert apply_lines(unpaid, "ORD-0036", plan.journal_lines)["open_ar_vnd"] == 150_000
    assert apply_lines(holder, "ORD-0037", plan.journal_lines)["open_ar_vnd"] == 0


def test_ac6_the_gateway_answer_with_a_booked_fee_leaves_u_with_its_payable_and_g_with_none() -> (
    None
):
    scope, oms, gateway = synthetic_pair()
    plan = plan_in(scope, oms, determination=Determination.ACCEPT_GATEWAY_LINK)
    u_row = ledger(revenue_511_vnd=100_000, fee_booked_vnd=1_500, bank_booked_vnd=98_500)
    g_row = ledger(revenue_511_vnd=100_000, fee_booked_vnd=1_500, open_ar_vnd=98_500)
    u_after = apply_lines(u_row, oms, plan.journal_lines)
    g_after = apply_lines(g_row, gateway, plan.journal_lines)
    assert u_after["open_ar_vnd"] == 100_000  # U's open receivable is its payable
    assert u_after["fee_booked_vnd"] == 0
    assert g_after["open_ar_vnd"] == 0  # G's falls by the receipt


def test_ac6_the_oms_answer_with_a_booked_fee_changes_only_the_unpaid_order() -> None:
    scope, oms, gateway = synthetic_pair()
    plan = plan_in(scope, oms, determination=Determination.ACCEPT_OMS_LINK)
    u_row = ledger(revenue_511_vnd=100_000, fee_booked_vnd=1_500, bank_booked_vnd=98_500)
    g_row = ledger(revenue_511_vnd=100_000, fee_booked_vnd=1_500, open_ar_vnd=98_500)
    assert apply_lines(u_row, oms, plan.journal_lines) == u_row  # U's books are unchanged
    g_after = apply_lines(g_row, gateway, plan.journal_lines)
    assert g_after["open_ar_vnd"] == 100_000  # G's open receivable is its payable
    assert g_after["fee_booked_vnd"] == 0


# --- a refund not in the books: the three branches of the rule -----------------------------------


def refund_scope(*, revenue: int, vat: int, refund: int | None = None) -> MerchantScope:
    """ORD-0011 (returned, refunded 120,000, revenue and receipt still booked) with the books'
    revenue and VAT, and optionally a smaller refund, changed in memory."""
    scope = scope_of("ORD-0011")
    order = OrderId("ORD-0011")
    row = scope.receivables[order]
    changed = replace(
        scope,
        receivables={
            **scope.receivables,
            order: replace(row, revenue_511_vnd=revenue, vat_amount_vnd=vat),
        },
    )
    if refund is None:
        return changed
    pay = next(p for p in scope.payments if p.order_id == order)
    return replace(
        changed,
        settlement_lines=tuple(
            replace(ln, amount_vnd=-refund)
            if ln.provider_txn_id == pay.provider_txn_id and ln.line_type == "refund"
            else ln
            for ln in changed.settlement_lines
        ),
        refunds=tuple(
            replace(r, amount_vnd=refund) if r.order_id == order else r for r in changed.refunds
        ),
    )


def test_ac6_a_refund_equal_to_the_revenue_and_vat_reverses_both_as_booked() -> None:
    scope = refund_scope(revenue=109_091, vat=10_909)  # 120,000 booked in all
    assert assessment_in(scope, "ORD-0011").primary == "REFUND_NOT_SYNCED"
    plan = plan_in(scope, "ORD-0011")
    assert line_tuples(plan.journal_lines) == [
        ("ORD-0011", "112", 0, 120_000),
        ("ORD-0011", "3331", 10_909, 0),
        ("ORD-0011", "511", 109_091, 0),
    ]
    assert plan.components[0].amount_vnd == 120_000
    assert plan.uncovered == ()


# Added (demo wording): the sentence under the entry names VAT only when the entry reverses some.
def test_ac6_the_refund_entry_sentence_names_vat_only_when_the_entry_has_a_vat_line() -> None:
    with_vat = plan_in(refund_scope(revenue=109_091, vat=10_909), "ORD-0011")
    assert "reverses revenue and VAT" in with_vat.draft_en
    assert "doanh thu và thuế GTGT" in with_vat.draft_vi
    no_vat = plan_in(scope_of("ORD-0011"), "ORD-0011")  # 120,000 of revenue booked, no VAT
    assert sorted(line.account_code for line in no_vat.journal_lines) == ["112", "511"]
    assert "reverses revenue for the refund" in no_vat.draft_en
    assert "VAT" not in no_vat.draft_en.replace("no VAT on this order, so there is no VAT line", "")
    assert "the books carry no VAT on this order, so there is no VAT line" in no_vat.draft_en
    assert "Bút toán đảo doanh thu cho khoản hoàn tiền" in no_vat.draft_vi
    assert "nên không có dòng thuế" in no_vat.draft_vi


def test_ac6_a_smaller_refund_takes_its_share_of_the_vat_rounded_half_up() -> None:
    scope = refund_scope(revenue=109_091, vat=10_909, refund=60_000)
    a = assessment_in(scope, "ORD-0011")
    assert a.primary == "REFUND_NOT_SYNCED"  # precondition
    assert [m.value for m in a.labels] == ["CAUSE_PENDING"]  # a refund that is part of the sale
    plan = plan_in(scope, "ORD-0011")
    # VAT part: 60,000 of the 120,000 booked, 10,909 x 60,000 / 120,000 = 5,454.5, half up 5,455;
    # revenue takes the rest, 54,545; the refund line deducted all of it: Cr 112
    assert line_tuples(plan.journal_lines) == [
        ("ORD-0011", "112", 0, 60_000),
        ("ORD-0011", "3331", 5_455, 0),
        ("ORD-0011", "511", 54_545, 0),
    ]
    # the assessment carries the cause-pending label beside the catalogue primary: that part is
    # listed, and the order goes to a person
    assert [(u.finding_id, u.code) for u in plan.uncovered] == [("ORD-0011", "CAUSE_PENDING")]
    assert plan.needs_person is True


def test_ac6_a_refund_above_the_books_reverses_what_they_carry_and_goes_to_a_person() -> None:
    scope = refund_scope(revenue=100_000, vat=0)  # the refund is 120,000
    assert assessment_in(scope, "ORD-0011").primary == "REFUND_NOT_SYNCED"
    plan = plan_in(scope, "ORD-0011")
    # never more than the revenue and VAT the books carry; the credit goes to the bank first
    assert line_tuples(plan.journal_lines) == [
        ("ORD-0011", "112", 0, 100_000),
        ("ORD-0011", "511", 100_000, 0),
    ]
    # the part the books cannot absorb is a part for a person, listed once
    assert [(u.finding_id, u.code) for u in plan.uncovered] == [("ORD-0011", "CAUSE_PENDING")]
    assert plan.needs_person is True


def test_ac6_both_reasons_for_a_cause_pending_part_list_it_once() -> None:
    # a refund of 60,000 that is part of the sale (the label) and above the 50,000 the books carry
    scope = refund_scope(revenue=50_000, vat=0, refund=60_000)
    a = assessment_in(scope, "ORD-0011")
    assert a.primary == "REFUND_NOT_SYNCED"  # preconditions
    assert [m.value for m in a.labels] == ["CAUSE_PENDING"]
    assert a.findings and len(a.findings) == 1
    plan = plan_in(scope, "ORD-0011")
    assert line_tuples(plan.journal_lines) == [
        ("ORD-0011", "112", 0, 50_000),
        ("ORD-0011", "511", 50_000, 0),
    ]
    assert [(u.finding_id, u.code) for u in plan.uncovered] == [("ORD-0011", "CAUSE_PENDING")]
    assert plan.needs_person is True


def test_ac6_the_cause_pending_part_comes_last_after_the_real_findings() -> None:
    scope = refund_scope(revenue=50_000, vat=0, refund=60_000)
    order = OrderId("ORD-0011")
    pay = next(p for p in scope.payments if p.order_id == order)
    sale = next(
        ln
        for ln in scope.settlement_lines
        if ln.provider_txn_id == pay.provider_txn_id and ln.line_type == "sale"
    )
    fee = replace(
        sale, line_id=SettlementLineId("X-FEE-LINE"), line_type="payment_fee", amount_vnd=-1_000
    )
    scope = replace(scope, settlement_lines=(*scope.settlement_lines, fee))
    a = assessment_in(scope, "ORD-0011")
    # preconditions: the refund is primary, two real findings follow, and the label is there
    assert [f.code for f in a.findings] == [
        "REFUND_NOT_SYNCED",
        "FEE_OVERCHARGE",
        "FEE_NOT_ACCRUED",
    ]
    assert [m.value for m in a.labels] == ["CAUSE_PENDING"]
    plan = plan_in(scope, "ORD-0011")
    assert [(u.finding_id, u.code) for u in plan.uncovered] == [
        (a.findings[1].finding_id, "FEE_OVERCHARGE"),
        (a.findings[2].finding_id, "FEE_NOT_ACCRUED"),
        ("ORD-0011", "CAUSE_PENDING"),
    ]
    assert plan.needs_person is True
    assert plan.finding_ids == (a.findings[0].finding_id,)


def test_ac6_a_refund_paid_back_in_cash_is_credited_to_the_cash_account() -> None:
    # ORD-0025 is a cash order of an exact day; made a returned order with a completed refund on
    # its cash payment, and the revenue and the cash receipt still booked
    scope = scope_of("ORD-0025")
    order = OrderId("ORD-0025")
    pay = next(p for p in scope.payments if p.order_id == order)
    refund = Refund(
        refund_id=RefundId("X-CASH-REFUND"),
        payment_id=pay.payment_id,
        order_id=order,
        merchant_id=pay.merchant_id,
        provider_refund_id="X-CASH-PROVIDER-REFUND",
        requested_at=datetime(2026, 9, 10, 10, tzinfo=pay.initiated_at.tzinfo),
        completed_at=datetime(2026, 9, 10, 11, tzinfo=pay.initiated_at.tzinfo),
        status="completed",
        amount_vnd=50_000,
        reason_code="CUSTOMER_RETURN",
    )
    scope = replace(
        scope,
        orders={**scope.orders, order: replace(scope.orders[order], fulfillment_status="returned")},
        refunds=(*scope.refunds, refund),
    )
    a = assessment_in(scope, "ORD-0025")
    assert (a.primary, a.difference_type.value) == ("REFUND_NOT_SYNCED", "BOOKKEEPING")
    plan = plan_in(scope, "ORD-0025")
    # no payout refund line: all of the 50,000 was paid back in cash. Dr 511, Cr 111.
    assert line_tuples(plan.journal_lines) == [
        ("ORD-0025", "111", 0, 50_000),
        ("ORD-0025", "511", 50_000, 0),
    ]
    row = ledger(revenue_511_vnd=50_000, cash_booked_vnd=50_000)
    posted = apply_lines(row, "ORD-0025", plan.journal_lines)
    assert posted["cash_booked_vnd"] == 0  # the cash received 50,000 less the refund 50,000
    assert posted["revenue_511_vnd"] == 0


# --- what every set of lines must satisfy --------------------------------------------------------

PLAN_ORDERS = [c[0] for c in CASES] + ["ORD-0017"]


@pytest.mark.parametrize("order_id", PLAN_ORDERS)
def test_ac6_debits_equal_credits(order_id: str) -> None:
    lines = plan_of(order_id).journal_lines
    assert lines
    assert sum(ln.debit_vnd for ln in lines) == sum(ln.credit_vnd for ln in lines)


@pytest.mark.parametrize("order_id", PLAN_ORDERS)
def test_ac6_every_line_is_whole_vnd_on_one_side_with_a_known_account(order_id: str) -> None:
    for ln in plan_of(order_id).journal_lines:
        assert type(ln.debit_vnd) is int and type(ln.credit_vnd) is int
        assert ln.debit_vnd >= 0 and ln.credit_vnd >= 0
        assert (ln.debit_vnd > 0) != (ln.credit_vnd > 0), "a line of 0, or on both sides"
        assert ln.account_code in CHART
        assert str(ln.order_id) == order_id


def test_ac6_a_line_has_an_order_an_account_and_two_amounts_and_no_text() -> None:
    assert [f.name for f in fields(JournalLine)] == [
        "order_id",
        "account_code",
        "debit_vnd",
        "credit_vnd",
    ]


def test_ac6_the_accounts_come_from_the_parameter() -> None:
    param = DEFAULT_PARAMS.ledger_accounts
    assert param.source
    codes = set(dict(param.value).values())
    assert codes == {"111", "112", "131", "138", "3331", "3387", "511", "642", "6422", "811"}
    assert codes >= CHART


def test_ac6_the_dispute_handling_charge_is_the_parameter_and_at_most_the_debit() -> None:
    charge = DEFAULT_PARAMS.dispute_handling_charge_vnd.value
    assert charge == 100_000
    moved = replace(
        DEFAULT_PARAMS,
        dispute_handling_charge_vnd=replace(
            DEFAULT_PARAMS.dispute_handling_charge_vnd, value=40_000
        ),
    )
    plan = plan_of("ORD-0046", p=moved)
    assert line_tuples(plan.journal_lines) == [
        ("ORD-0046", "112", 0, 350_000),
        ("ORD-0046", "138", 310_000, 0),
        ("ORD-0046", "642", 40_000, 0),
    ]


@pytest.mark.parametrize(
    ("order_id", "kind"),
    [
        ("ORD-0009", Action.BOOK_CORRECTION),
        ("ORD-0011", Action.BOOK_CORRECTION),
        ("ORD-0008", Action.BOOK_CORRECTION),
        ("ORD-0046", Action.BOOK_CORRECTION),
        ("ORD-0051", Action.APPLY_BANK_CREDIT),
    ],
)
def test_ac6_the_amount_of_the_component_is_the_sum_of_the_debits(
    order_id: str, kind: Action
) -> None:
    plan = plan_of(order_id)
    component = next(c for c in plan.components if c.kind is kind)
    assert component.amount_vnd == sum(ln.debit_vnd for ln in plan.journal_lines)


@pytest.mark.parametrize(
    "order_id", ["ORD-0043", "ORD-0014", "ORD-0013", "ORD-0041", "ORD-0016", "ORD-0050", "ORD-0036"]
)
def test_ac6_a_plan_with_no_component_that_changes_the_books_has_no_lines(order_id: str) -> None:
    plan = plan_of(order_id)
    assert not plan.changes_books
    assert plan.journal_lines == ()
