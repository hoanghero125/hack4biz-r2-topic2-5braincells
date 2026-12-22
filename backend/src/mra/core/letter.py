"""The letter of a proposal that leaves the company: a claim, a dispute with documents, a refund
notice or a request for the rest of a payment, with the references the recipient needs.

An AI draft is used only when its amounts are the proposal's (`usable_draft`); otherwise the letter
is written here, from the order's records, in the same layout. Every amount and date of the
reference block is the rules'. Nothing here sends anything.
"""

import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from mra.core.calendar import local_time
from mra.core.classify import (
    CANCEL_NOT_REFUNDED,
    CHARGEBACK,
    COD_NOT_REMITTED,
    DUPLICATE_CAPTURE,
    FEE_OVERCHARGE,
    PARTIAL_PAYMENT,
    PAYOUT_NETTING,
    PROVIDER_HOLD,
    SALE_LINE,
    SETTLEMENT_LATE,
    SHIPPING_OMITTED,
)
from mra.core.evidence import PARTIAL_STATUS, OrderEvidence
from mra.core.names import display_name
from mra.core.params import CaseFileParams
from mra.core.policy_draft import format_day, format_vnd
from mra.core.policy_table import Recipient
from mra.core.records import Payment, Settlement, SettlementId

EXTERNAL = frozenset(
    {Recipient.PROVIDER, Recipient.MARKETPLACE, Recipient.CARRIER, Recipient.CUSTOMER}
)


@dataclass(frozen=True, slots=True)
class Bilingual:
    vi: str
    en: str


class LetterDetailKind(StrEnum):
    """A row of the reference block."""

    ORDER = "ORDER"
    CHANNEL_ORDER = "CHANNEL_ORDER"
    WAYBILL = "WAYBILL"
    TRANSACTION = "TRANSACTION"
    REFUND_TRANSACTION = "REFUND_TRANSACTION"
    PAYOUT = "PAYOUT"
    CALCULATION = "CALCULATION"
    AMOUNT = "AMOUNT"
    DUE_DATE = "DUE_DATE"
    CONTRACT = "CONTRACT"


@dataclass(frozen=True, slots=True)
class LetterDetail:
    kind: LetterDetailKind
    text: Bilingual


# --- the AI's draft -------------------------------------------------------------------------------

_REFERENCE = re.compile(r"\{\{ *([^{} ]+) *\}\}")
# What is left of a sentence that says the letter waits for approval, in words no list holds.
_WAITS = {"vi": re.compile(r"\bduyệt\b", re.IGNORECASE), "en": re.compile(r"\bapprov", re.I)}


@dataclass(frozen=True, slots=True)
class UsableDraft:
    """An AI draft that may be sent: as it was written, and without its closing sentence, which
    says that it waits for approval and is no longer true once it is approved."""

    written: Bilingual
    approved: Bilingual


def _without_closing(text: str, closings: Collection[str]) -> str:
    text = text.strip()
    for closing in sorted(closings, key=len, reverse=True):
        if text.endswith(closing):
            return text[: -len(closing)].rstrip()
    return text


def _names_the_amount(
    text: str,
    money: Mapping[str, int],
    known: Collection[str],
    amount_vnd: int,
    allowed: Collection[int] | None,
) -> bool:
    cited = _REFERENCE.findall(text)
    amounts = {abs(money[key]) for key in cited if key in money}
    if any(key not in known for key in cited) or amount_vnd not in amounts:
        return False
    return allowed is None or amounts <= {amount_vnd, *allowed}


def usable_draft(
    draft: Bilingual,
    money: Mapping[str, int],
    known: Collection[str],
    amount_vnd: int,
    recipient: Recipient,
    paid_vnd: Collection[int],
    p: CaseFileParams,
) -> UsableDraft | None:
    """The AI's draft when it may be sent in the proposal's name, else `None`.

    In both languages: every reference is one the case file can fill, and at least one amount cited
    is the proposal's (a bank debit is stored negative, so signs are left out). A letter to the
    customer names no amount but the proposal's and what the customer paid. A draft that still
    speaks of approval once the listed closing sentences are taken off is not used either: what the
    approver reads is what will be sent."""
    allowed = paid_vnd if recipient is Recipient.CUSTOMER else None
    if not all(
        _names_the_amount(text, money, known, amount_vnd, allowed) for text in (draft.vi, draft.en)
    ):
        return None
    approved = Bilingual(
        _without_closing(draft.vi, p.letter_closings_vi.value),
        _without_closing(draft.en, p.letter_closings_en.value),
    )
    if _WAITS["vi"].search(approved.vi) or _WAITS["en"].search(approved.en):
        return None
    return UsableDraft(written=draft, approved=approved)


# --- the order's records, as a letter names them --------------------------------------------------


def paid_by_customer(ev: OrderEvidence) -> frozenset[int]:
    """The amounts the customer paid on the order, captured in full or in part."""
    partial = [pay.amount_vnd for pay in ev.payments if pay.status == PARTIAL_STATUS]
    return frozenset([*(pay.amount_vnd for pay in ev.captures), *partial])


def _payment(ev: OrderEvidence) -> Payment | None:
    """The payment a letter is about: for a double charge the later one, which is refunded."""
    if ev.captures:
        return ev.captures[-1]
    return ev.payments[0] if ev.payments else None


def _payouts(ev: OrderEvidence, payouts: Mapping[SettlementId, Settlement]) -> str | None:
    """The payouts the order's lines are on, by their number and the bank reference the provider
    gave them."""
    ids = dict.fromkeys(line.settlement_id for line in ev.payout_lines)
    return "; ".join(f"{i} ({payouts[i].bank_reference})" for i in ids) or None


def _day(moment: datetime) -> str:
    return format_day(local_time(moment).date())


def _clock(moment: datetime) -> str:
    return f"{local_time(moment):%H:%M} {_day(moment)}"


@dataclass(frozen=True, slots=True)
class _Term:
    amount_vnd: int
    name: Bilingual


def _terms(cause: str, ev: OrderEvidence, amount_vnd: int) -> tuple[_Term, ...]:
    """What the amount is made of, for the causes where it is worked out from more than one
    figure."""
    order, fees = ev.order, ev.forecast.fees
    if fees is None and ev.projection is not None:
        fees = ev.projection.fees
    payable = _Term(order.customer_payable_vnd, Bilingual("giá trị đơn hàng", "order total"))
    if cause in (COD_NOT_REMITTED, SETTLEMENT_LATE, PROVIDER_HOLD) and fees is not None:
        # What was paid less the fees. Where the merchant also bears the shipping, these do not add
        # up to the net, which only `net_under_contract` works out, and the line is left out.
        gross = order.seller_basis_vnd + order.discount_platform_vnd + order.shipping_customer_vnd
        if gross != order.customer_payable_vnd:
            name = Bilingual("giá trị đơn gồm trợ giá của sàn", "order total with platform subsidy")
        elif cause == COD_NOT_REMITTED:
            name = Bilingual("tiền thu hộ", "cash collected")
        else:
            name = Bilingual("khách thanh toán", "paid by the customer")
        return (
            _Term(gross, name),
            _Term(
                -fees.processing_fee_vnd,
                Bilingual("phí của hãng vận chuyển", "carrier fee")
                if cause == COD_NOT_REMITTED
                else Bilingual("phí thanh toán", "payment fee"),
            ),
            _Term(-fees.commission_vnd, Bilingual("hoa hồng", "commission")),
            _Term(-fees.payout_deduction_vnd, Bilingual("khấu trừ", "withholding")),
        )
    if cause == FEE_OVERCHARGE and ev.charged_fee_vnd is not None and fees is not None:
        return (
            _Term(ev.charged_fee_vnd, Bilingual("phí đã thu", "fee charged")),
            _Term(-fees.processing_fee_vnd, Bilingual("phí theo hợp đồng", "contract fee")),
        )
    if cause == SHIPPING_OMITTED:
        sale = ev.payout_line_totals.get(SALE_LINE, 0)
        return (payable, _Term(-sale, Bilingual("đã chi trả", "paid out")))
    if cause == DUPLICATE_CAPTURE:
        taken = sum(pay.amount_vnd for pay in ev.captures)
        name = Bilingual("tổng hai lần thu", "both payments")
        return (_Term(taken, name), _Term(-payable.amount_vnd, payable.name))
    if cause == PARTIAL_PAYMENT:
        paid = sum(pay.amount_vnd for pay in ev.payments if pay.status == PARTIAL_STATUS)
        return (payable, _Term(-paid, Bilingual("đã thanh toán", "paid")))
    if cause == CHARGEBACK:
        paid = sum(pay.amount_vnd for pay in ev.captures)
        return (
            _Term(paid, Bilingual("tiền giao dịch", "payment")),
            _Term(amount_vnd - paid, Bilingual("phí xử lý tranh chấp", "dispute handling fee")),
        )
    return ()


def _calculation(terms: tuple[_Term, ...], amount_vnd: int) -> Bilingual | None:
    """The amount worked out in one line. Left out when there is a single term, or when the terms
    do not add up to the amount the proposal was made with."""
    kept = [term for term in terms if term.amount_vnd]
    if len(kept) < 2 or sum(term.amount_vnd for term in kept) != amount_vnd:
        return None

    def written(lang: str) -> str:
        parts: list[str] = []
        for term in kept:
            sign = "−" if term.amount_vnd < 0 else "+"
            name = term.name.vi if lang == "vi" else term.name.en
            parts.append(f"{sign} {format_vnd(abs(term.amount_vnd), lang)} ({name})")
        line = " ".join(parts).removeprefix("+ ")
        return f"{line} = {format_vnd(amount_vnd, lang)}"

    return Bilingual(written("vi"), written("en"))


def letter_details(
    cause: str,
    recipient: Recipient,
    amount_vnd: int,
    ev: OrderEvidence,
    payouts: Mapping[SettlementId, Settlement],
) -> tuple[LetterDetail, ...]:
    """The reference block: what the recipient needs to find the case in their own records."""
    rows: list[LetterDetail] = []

    def add(kind: LetterDetailKind, value: str | Bilingual | None) -> None:
        if isinstance(value, str):
            value = Bilingual(value, value)
        if value is not None:
            rows.append(LetterDetail(kind, value))

    payment = _payment(ev)
    transaction = None if payment is None else payment.provider_txn_id
    add(LetterDetailKind.ORDER, str(ev.order_id))
    add(LetterDetailKind.CHANNEL_ORDER, ev.order.channel_order_ref or None)
    if recipient is Recipient.CARRIER and ev.shipment is not None:
        add(LetterDetailKind.WAYBILL, ev.shipment.tracking_no)
    elif cause == DUPLICATE_CAPTURE:
        add(LetterDetailKind.REFUND_TRANSACTION, transaction)
    else:
        add(LetterDetailKind.TRANSACTION, transaction)
    if recipient is not Recipient.CUSTOMER:
        add(LetterDetailKind.PAYOUT, _payouts(ev, payouts))
    add(LetterDetailKind.CALCULATION, _calculation(_terms(cause, ev, amount_vnd), amount_vnd))
    money = Bilingual(format_vnd(amount_vnd, "vi"), format_vnd(amount_vnd, "en"))
    add(LetterDetailKind.AMOUNT, money)
    due = _due(cause, ev)
    add(LetterDetailKind.DUE_DATE, None if due is None else format_day(due))
    if recipient is not Recipient.CUSTOMER and ev.forecast.contract_id is not None:
        add(LetterDetailKind.CONTRACT, str(ev.forecast.contract_id))
    return tuple(rows)


def _due(cause: str, ev: OrderEvidence) -> date | None:
    """The contract's date for money that has not come; no other letter speaks of a due date."""
    if cause not in (COD_NOT_REMITTED, SETTLEMENT_LATE):
        return None
    return ev.forecast.expected_payout_date


def recipient_name(recipient: Recipient, ref: str | None, order_id: str) -> Bilingual:
    """Who the letter goes to; a customer is only ever the customer of the order."""
    if recipient is Recipient.CUSTOMER:
        return Bilingual(f"khách hàng của đơn {order_id}", f"the customer of order {order_id}")
    if ref is None:
        return _UNNAMED[recipient]
    return Bilingual(display_name(ref, "vi"), display_name(ref, "en"))


_UNNAMED = {
    Recipient.PROVIDER: Bilingual("nhà cung cấp thanh toán", "the payment provider"),
    Recipient.MARKETPLACE: Bilingual("sàn thương mại điện tử", "the marketplace"),
    Recipient.CARRIER: Bilingual("đơn vị vận chuyển", "the carrier"),
}

# The addressee in the first line of a letter the AI wrote, up to its comma or colon.
_ADDRESSEE_VI = re.compile(r"^Kính gửi [^,:\n]+(?=[,:])")
_ADDRESSEE_EN = re.compile(r"^(To|Dear) [^,:\n]+(?=[,:])")


def addressed(body: Bilingual, name: Bilingual) -> Bilingual:
    """The letter with its first line naming the recipient. A first line in another form is left."""
    return Bilingual(
        _ADDRESSEE_VI.sub(lambda _: f"Kính gửi {name.vi}", body.vi),
        _ADDRESSEE_EN.sub(lambda found: f"{found[1]} {name.en}", body.en),
    )


# --- the letter written by the rules --------------------------------------------------------------


def rules_letter(
    cause: str,
    recipient: Recipient,
    name: Bilingual,
    amount_vnd: int,
    ev: OrderEvidence,
    as_of: date,
) -> Bilingual:
    """The letter from the order's records: what happened, then what is asked. `as_of` is the day
    the records go up to."""
    parts = _BODIES[cause](_Facts(amount_vnd, ev, format_day(as_of)))
    if recipient is Recipient.CUSTOMER:
        greeting = Bilingual("Kính gửi Quý khách,", "Dear customer,")
    else:
        greeting = Bilingual(f"Kính gửi {name.vi},", f"Dear {name.en},")
    return Bilingual(
        "\n\n".join([greeting.vi, *(part.vi for part in parts)]),
        "\n\n".join([greeting.en, *(part.en for part in parts)]),
    )


class _Facts:
    """The values a letter is written with, each as it is printed in both languages."""

    def __init__(self, amount_vnd: int, ev: OrderEvidence, as_of: str) -> None:
        self.ev = ev
        self.as_of = as_of
        self.amount = _money(amount_vnd)
        self.payable = _money(ev.order.customer_payable_vnd)
        self.order = ev.order.channel_order_ref or str(ev.order_id)
        self.payment = _payment(ev)
        self.paid = _money(0 if self.payment is None else self.payment.amount_vnd)

    def paid_and_subsidy(self) -> Bilingual:
        """What the customer paid, and the platform's subsidy where there is one: the net is
        worked out on both, and can be more than was paid."""
        if self.ev.order.discount_platform_vnd == 0:
            return Bilingual(self.paid, self.paid)
        subsidy = _money(self.ev.order.discount_platform_vnd)
        return Bilingual(
            f"{self.paid}, chưa gồm {subsidy} trợ giá của sàn",
            f"{self.paid}, before the platform subsidy of {subsidy}",
        )

    def transaction(self) -> Bilingual:
        """The payment by the partner's own number, else the order alone."""
        number = None if self.payment is None else self.payment.provider_txn_id
        if number is None:
            return Bilingual(f"Đơn hàng {self.order}", f"Order {self.order}")
        return Bilingual(
            f"Giao dịch {number} của đơn hàng {self.order}",
            f"Transaction {number} for order {self.order}",
        )

    def due(self) -> str:
        day = self.ev.forecast.expected_payout_date
        assert day is not None, "an overdue payment has its date"
        return format_day(day)

    def payout(self) -> str:
        return ", ".join(dict.fromkeys(str(x.settlement_id) for x in self.ev.payout_lines))


def _money(amount_vnd: int) -> str:
    return format_vnd(amount_vnd, "vi")  # the same in both languages


def _cod_not_remitted(f: _Facts) -> tuple[Bilingual, ...]:
    shipment = f.ev.shipment
    assert shipment is not None and shipment.delivered_at is not None, "a delivered COD order"
    collected, delivered = _money(shipment.cod_amount_vnd), _day(shipment.delivered_at)
    return (
        Bilingual(
            f"Vận đơn {shipment.tracking_no} của đơn hàng {f.order} đã giao thành công ngày "
            f"{delivered}, tiền thu hộ {collected}. Theo hợp đồng, số tiền sau phí là {f.amount} "
            f"và đến hạn chuyển về ngày {f.due()}. Đến ngày {f.as_of}, sao kê ngân hàng của chúng "
            "tôi chưa có khoản ghi có nào cho vận đơn này.",
            f"Waybill {shipment.tracking_no} for order {f.order} was delivered on {delivered} and "
            f"{collected} was collected in cash. Under the contract, {f.amount} after the fee was "
            f"due to us on {f.due()}. As of {f.as_of}, our bank statement shows no credit for this "
            "waybill.",
        ),
        Bilingual(
            f"Đề nghị quý công ty đối soát vận đơn và chuyển {f.amount} cho chúng tôi, hoặc trả "
            "lời bằng văn bản lý do chưa chuyển.",
            f"Please reconcile the waybill and remit {f.amount} to us, or tell us in writing why "
            "it has not been remitted.",
        ),
    )


def _settlement_late(f: _Facts) -> tuple[Bilingual, ...]:
    subject, paid = f.transaction(), f.paid_and_subsidy()
    return (
        Bilingual(
            f"{subject.vi} đã thanh toán thành công {paid.vi}. Theo hợp đồng, số tiền thực nhận "
            f"{f.amount} đến hạn chi trả ngày {f.due()}. Đến ngày {f.as_of}, sao kê ngân hàng của "
            "chúng tôi chưa có khoản ghi có nào cho giao dịch này.",
            f"{subject.en} was paid successfully at {paid.en}. Under the contract, the net amount "
            f"of {f.amount} was due to be paid out on {f.due()}. As of {f.as_of}, our bank "
            "statement shows no credit for it.",
        ),
        Bilingual(
            f"Đề nghị quý công ty đối soát giao dịch và chi trả {f.amount}, hoặc trả lời bằng văn "
            "bản lý do chưa chi trả.",
            f"Please reconcile the transaction and pay out {f.amount}, or tell us in writing why "
            "it has not been paid out.",
        ),
    )


def _provider_hold(f: _Facts) -> tuple[Bilingual, ...]:
    subject, delivered, paid = f.transaction(), _delivered(f), f.paid_and_subsidy()
    return (
        Bilingual(
            f"{subject.vi}, số tiền {paid.vi}, đang bị tạm giữ. {delivered.vi}Số tiền thực nhận "
            f"theo hợp đồng của giao dịch này là {f.amount}.",
            f"{subject.en}, for {paid.en}, is on hold. {delivered.en}The net amount due to us "
            f"under the contract is {f.amount}.",
        ),
        Bilingual(
            "Chúng tôi gửi kèm chứng từ bán hàng của đơn này. Đề nghị quý công ty xem xét chứng từ "
            f"và chi trả {f.amount}, hoặc cho biết chứng từ nào còn thiếu.",
            "We attach the sales documents of this order. Please review them and pay out "
            f"{f.amount}, or tell us which documents are still missing.",
        ),
    )


def _chargeback(f: _Facts) -> tuple[Bilingual, ...]:
    subject, delivered = f.transaction(), _delivered(f)
    days = ", ".join(format_day(debit.booking_date) for debit in f.ev.tied_bank_debits)
    return (
        Bilingual(
            f"Ngày {days}, tài khoản của chúng tôi bị ghi nợ {f.amount} do tranh chấp thẻ. "
            f"{subject.vi} đã thanh toán thành công {f.paid}. {delivered.vi}".rstrip(),
            f"On {days} our account was debited {f.amount} for a card dispute. {subject.en} was "
            f"paid successfully at {f.paid}. {delivered.en}".rstrip(),
        ),
        Bilingual(
            "Chúng tôi không đồng ý với khoản ghi nợ này và gửi kèm chứng từ bán hàng. Đề nghị quý "
            f"công ty xem xét lại tranh chấp và hoàn trả {f.amount}.",
            "We contest this debit and attach the sales documents. Please review the dispute and "
            f"return {f.amount}.",
        ),
    )


def _fee_overcharge(f: _Facts) -> tuple[Bilingual, ...]:
    subject, fees = f.transaction(), f.ev.forecast.fees
    assert fees is not None and f.ev.charged_fee_vnd is not None, "a fee to compare"
    charged, agreed = _money(f.ev.charged_fee_vnd), _money(fees.processing_fee_vnd)
    contract = f.ev.forecast.contract_id
    return (
        Bilingual(
            f"{subject.vi} bị thu phí thanh toán {charged}. Theo hợp đồng {contract}, phí của giao "
            f"dịch này là {agreed}.",
            f"{subject.en} was charged a payment fee of {charged}. Under contract {contract}, the "
            f"fee for this transaction is {agreed}.",
        ),
        Bilingual(
            f"Đề nghị quý công ty hoàn trả phần phí thu vượt {f.amount}.",
            f"Please refund the fee charged above the contract, {f.amount}.",
        ),
    )


def _shipping_omitted(f: _Facts) -> tuple[Bilingual, ...]:
    subject, sale = f.transaction(), _money(f.ev.payout_line_totals.get(SALE_LINE, 0))
    return (
        Bilingual(
            f"{subject.vi} đã thu của khách {f.payable}, gồm {f.amount} phí vận chuyển. Đợt chi "
            f"trả {f.payout()} chỉ có dòng bán hàng {sale}, thiếu phần phí vận chuyển.",
            f"{subject.en} collected {f.payable} from the customer, including {f.amount} for "
            f"shipping. Payout {f.payout()} carries a sale line of {sale} only and leaves the "
            "shipping out.",
        ),
        Bilingual(
            f"Đề nghị quý công ty đối soát và chi trả bổ sung {f.amount}.",
            f"Please reconcile the payout and pay the missing {f.amount}.",
        ),
    )


def _payout_netting(f: _Facts) -> tuple[Bilingual, ...]:
    delivered, promised = f.ev.order.delivered_at, f.ev.order.promise_deliver_by
    assert delivered is not None and promised is not None, "an order delivered on time"
    return (
        Bilingual(
            f"Đơn hàng {f.order} được giao lúc {_clock(delivered)}, trong giờ cam kết "
            f"{_clock(promised)}. Đợt chi trả {f.payout()} vẫn trừ khoản phạt {f.amount}.",
            f"Order {f.order} was delivered at {_clock(delivered)}, within the promised time of "
            f"{_clock(promised)}. Payout {f.payout()} still deducted a penalty of {f.amount}.",
        ),
        Bilingual(
            f"Đề nghị quý sàn kiểm tra và hoàn trả khoản phạt {f.amount}.",
            f"Please check the delivery record and return the penalty of {f.amount}.",
        ),
    )


def _duplicate_capture(f: _Facts) -> tuple[Bilingual, ...]:
    return (
        Bilingual(
            f"Đơn hàng {f.order} của Quý khách trị giá {f.payable} đã bị thu tiền hai lần. Chúng "
            "tôi xin lỗi Quý khách về sự việc này.",
            f"Your order {f.order}, worth {f.payable}, was charged twice. We apologise for this.",
        ),
        _refund(f),
    )


def _cancel_not_refunded(f: _Facts) -> tuple[Bilingual, ...]:
    return (
        Bilingual(
            f"Đơn hàng {f.order} của Quý khách đã được hủy, và số tiền {f.paid} Quý khách đã thanh "
            "toán chưa được hoàn. Chúng tôi xin lỗi Quý khách về sự chậm trễ này.",
            f"Your order {f.order} was cancelled, and the {f.paid} you paid has not been refunded "
            "yet. We apologise for the delay.",
        ),
        _refund(f),
    )


def _refund(f: _Facts) -> Bilingual:
    return Bilingual(
        f"Chúng tôi hoàn lại {f.amount} qua chính phương thức thanh toán Quý khách đã dùng. Quý "
        "khách không cần làm thêm thủ tục nào.",
        f"We are refunding {f.amount} to the payment method you used. You do not need to do "
        "anything.",
    )


def _partial_payment(f: _Facts) -> tuple[Bilingual, ...]:
    return (
        Bilingual(
            f"Đơn hàng {f.order} của Quý khách trị giá {f.payable}. Chúng tôi đã nhận {f.paid}, "
            f"còn {f.amount} chưa thanh toán.",
            f"Your order {f.order} comes to {f.payable}. We have received {f.paid}, and {f.amount} "
            "is still unpaid.",
        ),
        Bilingual(
            f"Kính mong Quý khách thanh toán phần còn lại {f.amount}. Nếu Quý khách đã thanh toán, "
            "vui lòng gửi chứng từ để chúng tôi đối soát.",
            f"Please pay the remaining {f.amount}. If you have already paid it, please send us the "
            "proof of payment so that we can match it.",
        ),
    )


def _delivered(f: _Facts) -> Bilingual:
    """The delivery as a sentence of its own with a space after it; empty when there is none."""
    delivered = f.ev.order.delivered_at
    if delivered is None:
        return Bilingual("", "")
    day = _day(delivered)
    return Bilingual(f"Đơn hàng đã giao ngày {day}. ", f"The order was delivered on {day}. ")


_BODIES = {
    COD_NOT_REMITTED: _cod_not_remitted,
    SETTLEMENT_LATE: _settlement_late,
    PROVIDER_HOLD: _provider_hold,
    CHARGEBACK: _chargeback,
    FEE_OVERCHARGE: _fee_overcharge,
    SHIPPING_OMITTED: _shipping_omitted,
    PAYOUT_NETTING: _payout_netting,
    DUPLICATE_CAPTURE: _duplicate_capture,
    CANCEL_NOT_REFUNDED: _cancel_not_refunded,
    PARTIAL_PAYMENT: _partial_payment,
}
LETTER_CAUSES = frozenset(_BODIES)
