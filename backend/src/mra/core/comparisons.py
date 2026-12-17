"""The comparisons of one order, computed once in the core (design 3.5): each difference is
`None` exactly when one of its two sides is. Reads the evidence and the forecast, no verdict."""

from dataclasses import dataclass

from mra.core.bank_lines import SALE_LINE
from mra.core.evidence import OrderEvidence
from mra.core.forecast import PAYMENT_FEE_LINE

# Line types of the data dictionary; no module that holds a verdict is imported for them.
COMMISSION_LINE = "commission"
WITHHOLDING_LINE = "withholding"

# The three booked deductions and the payout line type each is compared with, in this order.
_DEDUCTIONS = (
    ("payment_fee", PAYMENT_FEE_LINE),
    ("commission", COMMISSION_LINE),
    ("withholding", WITHHOLDING_LINE),
)


@dataclass(frozen=True, slots=True)
class BookedAgainstPayout:
    kind: str  # "payment_fee", "commission", "withholding"
    booked_vnd: int | None  # from the sub-ledger row; None when the order has none
    on_payout_vnd: int | None  # the deduction on the payout as a positive amount; None: no line
    difference_vnd: int | None  # booked - on payout; None when either side is None


@dataclass(frozen=True, slots=True)
class OrderComparisons:
    money_received_vnd: int
    charged_fee_vnd: int | None
    contract_fee_vnd: int | None  # the forecast's processing fee
    charged_minus_contract_fee_vnd: int | None
    sale_line_vnd: int | None  # total of the order's "sale" payout lines; None when it has none
    customer_payable_vnd: int
    sale_line_minus_payable_vnd: int | None
    booked_against_payout: tuple[BookedAgainstPayout, ...]  # the three kinds, in that order
    delivered_after_promise: bool | None
    capture_count: int
    unrefunded_capture_count: int


def _difference(left: int | None, right: int | None) -> int | None:
    return None if left is None or right is None else left - right


def order_comparisons(ev: OrderEvidence) -> OrderComparisons:
    booked = {
        "payment_fee": ev.booked_fee_vnd,
        "commission": ev.booked_commission_vnd,
        "withholding": ev.booked_withholding_vnd,
    }
    against: list[BookedAgainstPayout] = []
    for kind, line_type in _DEDUCTIONS:
        total = ev.payout_line_totals.get(line_type)
        on_payout = None if total is None else -total
        against.append(
            BookedAgainstPayout(kind, booked[kind], on_payout, _difference(booked[kind], on_payout))
        )
    contract_fee = ev.forecast.fees.processing_fee_vnd if ev.forecast.fees is not None else None
    sale = ev.payout_line_totals.get(SALE_LINE)
    return OrderComparisons(
        money_received_vnd=ev.money_received_vnd,
        charged_fee_vnd=ev.charged_fee_vnd,
        contract_fee_vnd=contract_fee,
        charged_minus_contract_fee_vnd=_difference(ev.charged_fee_vnd, contract_fee),
        sale_line_vnd=sale,
        customer_payable_vnd=ev.order.customer_payable_vnd,
        sale_line_minus_payable_vnd=_difference(sale, ev.order.customer_payable_vnd),
        booked_against_payout=tuple(against),
        delivered_after_promise=ev.delivered_after_promise,
        capture_count=len(ev.captures),
        unrefunded_capture_count=len(ev.unrefunded_captures),
    )
