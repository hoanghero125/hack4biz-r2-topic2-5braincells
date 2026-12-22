"""The readable draft of a decision, in Vietnamese and English (design 5.5).

Written from the decision's own values with no model: every amount through `format_vnd`, every date
through `format_day`, orders and records by their identifiers, the recipient by its kind and code.
A text takes whole numbers, dates and plain-token identifiers only, and carries no reference
syntax. The words "provision" and "dự phòng" are never used: the catalogue asks for a provision on a
chargeback, the chart of accounts has no such account, so the draft describes the entry that is
booked.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from mra.core.identifier_rule import TOKEN
from mra.core.names import display_name
from mra.core.policy_table import (
    Action,
    ApprovalRule,
    PolicyError,
    Recipient,
    ReferenceDateKind,
)
from mra.core.policy_types import (
    ProposalPlan,
    UncoveredFinding,
    Waiting,
)


def check_token(value: str, what: str, max_length: int | None = None) -> None:
    """Refuse an identifier or code that is longer than `max_length` characters when a limit is
    given, or that is not one token of letters, digits and `-_.:`. The length is checked first and
    a message never carries the value."""
    if max_length is not None and len(value) > max_length:
        raise PolicyError(f"{what} is longer than {max_length} characters")
    if TOKEN.fullmatch(value) is None:
        raise PolicyError(f"{what} is not a plain identifier")


def format_vnd(amount_vnd: int, lang: str) -> str:
    """Whole VND as the web app prints it in both languages: dots between thousands and the dong
    sign after; a negative amount keeps its sign before the digits."""
    if lang not in ("vi", "en"):
        raise PolicyError(f"unknown language {lang!r}")
    return f"{amount_vnd:,}".replace(",", ".") + " ₫"


def format_day(day: date) -> str:
    """dd/MM/yyyy, in both languages."""
    return f"{day.day:02d}/{day.month:02d}/{day.year:04d}"


@dataclass(frozen=True, slots=True)
class DraftContext:
    """What a draft says besides the plan's own values.

    `account_names` maps an account code to its name in the ledger parameter; `expected_remit` is
    the contract's expected remittance day of a carrier claim; `link` is, after a link answer, the
    order the payment belongs to and the order confirmed unpaid; `no_cancellation_time` says that a
    cancelled order has no cancellation time to count a target from; the two day counts are the
    legal resolution and compensation periods; `as_of` is the data date, against which a legal
    date is said to be still open or already over.
    """

    account_names: Mapping[str, str]
    expected_remit: date | None
    books_may_need_entry: bool
    link: tuple[str, str] | None
    no_cancellation_time: bool
    resolution_days: int
    compensation_days: int
    citation: tuple[tuple[str, str], ...]
    as_of: date


_APPROVAL: dict[str, dict[ApprovalRule, str]] = {
    "vi": {
        ApprovalRule.SINGLE_APPROVAL: (
            "Số tiền không vượt {threshold} và sổ sách không thay đổi, nên cần một người phê duyệt."
        ),
        ApprovalRule.AMOUNT_ABOVE_THRESHOLD: (
            "Số tiền vượt {threshold}, nên cần hai người phê duyệt có tên."
        ),
        ApprovalRule.CHANGES_BOOKS: (
            "Thao tác này làm thay đổi sổ sách, nên cần hai người phê duyệt có tên."
        ),
    },
    "en": {
        ApprovalRule.SINGLE_APPROVAL: (
            "The amount is not above {threshold} and the books do not change, "
            "so one approver is required."
        ),
        ApprovalRule.AMOUNT_ABOVE_THRESHOLD: (
            "The amount is above {threshold}, so two named approvers are required."
        ),
        ApprovalRule.CHANGES_BOOKS: (
            "The action changes the books, so two named approvers are required."
        ),
    },
}


# One approver on a plan that refunds a customer: money leaves, so the books may need a correction.
_REFUND_ONE_APPROVER: dict[str, str] = {
    "vi": (
        "Số tiền hoàn không vượt {threshold}, nên cần một người phê duyệt. "
        "Bút toán điều chỉnh sổ sách, nếu có, cần thêm người phê duyệt thứ hai."
    ),
    "en": (
        "The refund is not above {threshold}, so one approver. "
        "A correction of the books, if needed, takes a second approver."
    ),
}


def approval_text(
    rule: ApprovalRule, threshold_vnd: int, lang: str, *, refund: bool = False
) -> str:
    """The reason for the number of approvers; `refund` says that the plan refunds a customer."""
    template = _APPROVAL[lang][rule]
    if refund and rule is ApprovalRule.SINGLE_APPROVAL:
        template = _REFUND_ONE_APPROVER[lang]
    return template.format(threshold=format_vnd(threshold_vnd, lang))


_RECIPIENT: dict[str, dict[Recipient, str]] = {
    "vi": {
        Recipient.PROVIDER: "nhà cung cấp thanh toán",
        Recipient.CARRIER: "đơn vị vận chuyển",
        Recipient.MARKETPLACE: "sàn thương mại điện tử",
        Recipient.CUSTOMER: "khách hàng",
        Recipient.BANK: "ngân hàng",
        Recipient.INTERNAL: "bộ phận nội bộ",
    },
    "en": {
        Recipient.PROVIDER: "payment provider",
        Recipient.CARRIER: "carrier",
        Recipient.MARKETPLACE: "marketplace",
        Recipient.CUSTOMER: "customer",
        Recipient.BANK: "bank",
        Recipient.INTERNAL: "internal team",
    },
}

# The name of each cause in the product's own words; the merchant reads the name, never the code.
_CAUSE: dict[str, dict[str, str]] = {
    "vi": {
        "IN_TRANSIT": "tiền đang trên đường về trong thời hạn thanh toán",
        "FEE_NOT_ACCRUED": "phí thanh toán chưa ghi sổ",
        "COMMISSION_NOT_ACCRUED": "hoa hồng sàn chưa ghi sổ",
        "WITHHOLDING_NOT_ACCRUED": "khoản khấu trừ trên đợt chi trả chưa ghi sổ",
        "PLATFORM_SUBSIDY_MISSING": "trợ giá của sàn chưa ghi sổ",
        "STALE_FEE_SCHEDULE": "sổ đang dùng biểu phí cũ",
        "REFUND_NOT_SYNCED": "đã hoàn tiền nhưng sổ chưa ghi nhận",
        "FEE_OVERCHARGE": "phí bị thu cao hơn hợp đồng",
        "SHIPPING_OMITTED": "phí vận chuyển của khách thiếu trong khoản chi trả",
        "SETTLEMENT_LATE": "khoản chi trả quá hạn",
        "COD_NOT_REMITTED": "tiền thu hộ chưa được đơn vị vận chuyển chuyển về",
        "PAYOUT_NETTING": "khoản phạt bị trừ vào khoản chi trả dù đơn giao đúng hạn",
        "PROVIDER_HOLD": "khoản thanh toán đang bị nhà cung cấp giữ",
        "CHARGEBACK": "khoản tranh chấp bị ghi nợ",
        "DUPLICATE_CAPTURE": "khách bị trừ tiền hai lần",
        "CANCEL_NOT_REFUNDED": "đơn đã hủy nhưng chưa hoàn tiền",
        "PARTIAL_PAYMENT": "khách mới thanh toán một phần",
        "TRANSFER_UNMATCHED": "chuyển khoản không ghi mã đơn",
        "ORDER_MAPPING_ERROR": "thanh toán gắn nhầm đơn hàng",
        "FALSE_PAYMENT_SUCCESS": "báo đã thanh toán, chưa nhận tiền",
        "CASH_DRAWER_SHORT": "quỹ tiền mặt bị thiếu",
        "CAUSE_PENDING": "chưa xác định được nguyên nhân",
        "NOT_ASSESSED": "chưa được đánh giá",
    },
    "en": {
        "IN_TRANSIT": "money still on its way within the payout window",
        "FEE_NOT_ACCRUED": "payment fee not booked",
        "COMMISSION_NOT_ACCRUED": "marketplace commission not booked",
        "WITHHOLDING_NOT_ACCRUED": "payout withholding not booked",
        "PLATFORM_SUBSIDY_MISSING": "platform subsidy not booked",
        "STALE_FEE_SCHEDULE": "books use an old fee schedule",
        "REFUND_NOT_SYNCED": "refund paid but not in the books",
        "FEE_OVERCHARGE": "fee charged above the contract",
        "SHIPPING_OMITTED": "customer shipping missing from the payout",
        "SETTLEMENT_LATE": "payout overdue",
        "COD_NOT_REMITTED": "cash on delivery not handed over by the carrier",
        "PAYOUT_NETTING": "penalty deducted from the payout of an order delivered on time",
        "PROVIDER_HOLD": "payment held by the provider",
        "CHARGEBACK": "card dispute debited",
        "DUPLICATE_CAPTURE": "customer charged twice",
        "CANCEL_NOT_REFUNDED": "cancelled order not refunded",
        "PARTIAL_PAYMENT": "customer paid only part",
        "TRANSFER_UNMATCHED": "transfer without an order code",
        "ORDER_MAPPING_ERROR": "payment linked to the wrong order",
        "FALSE_PAYMENT_SUCCESS": "payment reported but never received",
        "CASH_DRAWER_SHORT": "cash drawer short",
        "CAUSE_PENDING": "no cause identified yet",
        "NOT_ASSESSED": "not assessed",
    },
}

_ACTION: dict[str, dict[Action, str]] = {
    "vi": {
        Action.CLAIM: "Gửi yêu cầu thanh toán {amount} tới {recipient} cho đơn hàng {order}.",
        Action.PROVIDE_DOCUMENTS: (
            "Gửi chứng từ cho {recipient} để khoản tiền {amount} bị giữ của đơn hàng {order} "
            "được giải tỏa."
        ),
        Action.DISPUTE_CHARGEBACK: (
            "Phản hồi khoản ghi nợ tranh chấp {amount} của đơn hàng {order} với {recipient}."
        ),
        Action.REFUND_CUSTOMER: "Hoàn {amount} cho {recipient} của đơn hàng {order}.",
        Action.COLLECT_FROM_CUSTOMER: (
            "Thu {amount} còn thiếu từ {recipient} của đơn hàng {order}."
        ),
        Action.BOOK_CORRECTION: "Điều chỉnh sổ sách {amount} (đơn hàng: {entry_orders}).",
        Action.LINK_CORRECTION: ("Sửa liên kết thanh toán {amount} giữa các đơn hàng {orders}."),
        Action.APPLY_BANK_CREDIT: (
            "Ghi nhận khoản tiền {amount} đã về ngân hàng vào đơn hàng {order}."
        ),
        Action.INTERNAL_REVIEW: "Chuyển cho {recipient} rà soát đơn hàng {order}.",
    },
    "en": {
        Action.CLAIM: "Send a claim for {amount} to the {recipient} for order {order}.",
        Action.PROVIDE_DOCUMENTS: (
            "Send documents to the {recipient} so that the {amount} held on order {order} "
            "is released."
        ),
        Action.DISPUTE_CHARGEBACK: (
            "Answer the disputed debit of {amount} on order {order} with the {recipient}."
        ),
        Action.REFUND_CUSTOMER: "Refund {amount} to the {recipient} of order {order}.",
        Action.COLLECT_FROM_CUSTOMER: (
            "Collect the {amount} still unpaid from the {recipient} of order {order}."
        ),
        Action.BOOK_CORRECTION: "Correct the books by {amount} (orders: {entry_orders}).",
        Action.LINK_CORRECTION: ("Correct the payment link of {amount} between orders {orders}."),
        Action.APPLY_BANK_CREDIT: "Apply the bank credit of {amount} to order {order}.",
        Action.INTERNAL_REVIEW: "Pass order {order} to the {recipient} for review.",
    },
}

_LINK: dict[str, str] = {
    "vi": (
        "Sửa liên kết thanh toán {amount}: khoản thanh toán thuộc về đơn hàng {paid}, "
        "và đơn hàng {unpaid} được xác nhận chưa thanh toán."
    ),
    "en": (
        "Correct the payment link of {amount}: the payment belongs to order {paid}, "
        "and order {unpaid} is confirmed unpaid."
    ),
}

_DATE_LABEL: dict[str, dict[ReferenceDateKind, str]] = {
    "vi": {
        ReferenceDateKind.LEGAL_COMPLAINT_UNTIL: (
            "Hạn pháp lý: khách hàng có thể khiếu nại về thanh toán ít nhất đến ngày {day}; "
            "khi nhận được khiếu nại, nhà cung cấp phải giải quyết trong {resolution} ngày "
            "làm việc và bồi hoàn trong {compensation} ngày làm việc kể từ khi thông báo kết quả "
            "({source})."
        ),
        ReferenceDateKind.LEGAL_RESOLUTION_DUE: (
            "Hạn pháp lý: nhà cung cấp phải giải quyết trước ngày {day} "
            "nếu yêu cầu được gửi hôm nay ({source})."
        ),
        ReferenceDateKind.LEGAL_COMPENSATION_DUE: (
            "Hạn pháp lý: bồi hoàn, nếu có, trước ngày {day} ({source})."
        ),
        ReferenceDateKind.DOCUMENTS_DUE: (
            "Ngày ước tính, không phải hạn pháp lý: gửi hóa đơn thanh toán thẻ, hóa đơn bán hàng "
            "và chứng từ giao hàng trước ngày {day}. Dữ liệu không có ngày ngân hàng yêu cầu "
            "chứng từ nên ngày này tính từ ngày ghi nợ; hợp đồng chấp nhận thẻ của đơn vị quyết "
            "định thời hạn thật."
        ),
        ReferenceDateKind.OUR_TARGET: (
            "Mục tiêu của chúng tôi, không phải hạn pháp lý: hoàn tiền trước ngày {day}."
        ),
    },
    "en": {
        ReferenceDateKind.LEGAL_COMPLAINT_UNTIL: (
            "Legal deadline: the customer may raise a payment complaint until at least {day}; "
            "once one is received, the provider must resolve it within {resolution} working "
            "days and compensate within {compensation} working days of giving the result "
            "({source})."
        ),
        ReferenceDateKind.LEGAL_RESOLUTION_DUE: (
            "Legal deadline: the provider must resolve the claim by {day} "
            "if it is filed today ({source})."
        ),
        ReferenceDateKind.LEGAL_COMPENSATION_DUE: (
            "Legal deadline: any compensation is due by {day} ({source})."
        ),
        ReferenceDateKind.DOCUMENTS_DUE: (
            "Estimated date, not a legal deadline: send the card slip, the sales invoice and the "
            "proof of delivery by {day}. The data does not hold the day the bank asked for the "
            "documents, so this is counted from the day of the debit; the merchant's own card "
            "acceptance contract sets the real one."
        ),
        ReferenceDateKind.OUR_TARGET: "Our target, not a legal deadline: refund by {day}.",
    },
}

_DOCUMENTS_LATE: dict[str, str] = {
    "vi": (
        "Ngày ước tính để gửi chứng từ tranh chấp là {day}, đã qua trước ngày chốt số liệu: liên "
        "hệ nhà cung cấp thanh toán ngay để hỏi còn nhận chứng từ không, và gửi hóa đơn thanh "
        "toán thẻ, hóa đơn bán hàng, chứng từ giao hàng. Dữ liệu không có ngày ngân hàng yêu cầu "
        "chứng từ nên ngày này tính từ ngày ghi nợ; hợp đồng chấp nhận thẻ của đơn vị quyết định "
        "thời hạn thật."
    ),
    "en": (
        "The estimated date to send the dispute documents was {day}, before the data date: ask "
        "the payment provider at once whether it still takes them, and send the card slip, the "
        "sales invoice and the proof of delivery. The data does not hold the day the bank asked "
        "for the documents, so this is counted from the day of the debit; the merchant's own card "
        "acceptance contract sets the real one."
    ),
}

# A complaint window that ended before the data date: the provider's duties on a complaint no
# longer apply, while the excess is still owed back to the customer and the refund stands.
_COMPLAINT_ENDED: dict[str, str] = {
    "vi": (
        "Hạn pháp lý: thời hạn khiếu nại về thanh toán của khách hàng đã kết thúc ngày {day}, "
        "trước ngày chốt số liệu ({source}); khoản thu thừa vẫn là tiền phải trả lại khách, nên "
        "đề xuất hoàn tiền giữ nguyên."
    ),
    "en": (
        "Legal deadline: the customer's window to raise a payment complaint ended on {day}, "
        "before the data date ({source}); the excess is still owed back to the customer, so the "
        "refund stands."
    ),
}

_DATE_OVER = {
    ReferenceDateKind.LEGAL_COMPLAINT_UNTIL: _COMPLAINT_ENDED,
    ReferenceDateKind.DOCUMENTS_DUE: _DOCUMENTS_LATE,
}

_ACCOUNT: dict[str, dict[str, str]] = {
    "vi": {
        "cash": "tiền mặt",
        "bank": "tiền gửi ngân hàng",
        "receivable": "phải thu khách hàng",
        "other_receivable": "phải thu khác",
        "output_vat": "thuế GTGT đầu ra",
        "unclassified_excess": "tiền thừa chưa phân loại",
        "revenue": "doanh thu",
        "payment_fee": "phí thanh toán",
        "commission": "hoa hồng sàn",
        "withholding": "khấu trừ trên đợt chi trả",
    },
    "en": {
        "cash": "cash",
        "bank": "bank deposit",
        "receivable": "customer receivable",
        "other_receivable": "other receivable",
        "output_vat": "output VAT",
        "unclassified_excess": "unclassified excess",
        "revenue": "revenue",
        "payment_fee": "payment fee",
        "commission": "marketplace commission",
        "withholding": "payout withholding",
    },
}

_ENTRY: dict[str, dict[str, str]] = {
    "vi": {
        "FEE_NOT_ACCRUED": (
            "Bút toán ghi nhận phí thanh toán mà nhà cung cấp đã trừ nhưng sổ chưa ghi, "
            "và giảm công nợ phải thu đúng bằng khoản đó."
        ),
        "STALE_FEE_SCHEDULE": (
            "Bút toán ghi nhận phần chênh do sổ dùng biểu phí cũ và giảm công nợ phải thu "
            "đúng bằng phần chênh."
        ),
        "COMMISSION_NOT_ACCRUED": (
            "Bút toán ghi nhận hoa hồng sàn đã bị trừ trên đợt chi trả nhưng sổ chưa ghi, "
            "và giảm công nợ phải thu đúng bằng khoản đó."
        ),
        "WITHHOLDING_NOT_ACCRUED": (
            "Bút toán ghi nhận khoản khấu trừ đã bị trừ trên đợt chi trả nhưng sổ chưa ghi, "
            "và giảm công nợ phải thu đúng bằng khoản đó."
        ),
        "PLATFORM_SUBSIDY_MISSING": (
            "Bút toán ghi nhận khoản trợ giá của sàn thành doanh thu và đưa tài khoản tiền "
            "thừa chưa phân loại về không."
        ),
        "REFUND_NOT_SYNCED": (
            "Bút toán đảo doanh thu và thuế GTGT cho khoản hoàn tiền đã trả lại khách, "
            "ghi có vào tiền gửi hoặc tiền mặt đã chi trả."
        ),
        # The books carry no VAT on the order, so the entry has no VAT line to reverse.
        "REFUND_NOT_SYNCED_NO_VAT": (
            "Bút toán đảo doanh thu cho khoản hoàn tiền đã trả lại khách, ghi có vào tiền gửi "
            "hoặc tiền mặt đã chi trả; sổ không ghi thuế GTGT cho đơn này nên không có dòng thuế."
        ),
        "DUPLICATE_CAPTURE": (
            "Bút toán ghi nhận khoản tiền và phí của giao dịch thừa, và ghi nhận số tiền "
            "phải trả lại khách vì giao dịch thừa."
        ),
        "CHARGEBACK": (
            "Phí xử lý tranh chấp được ghi nhận là chi phí; phần tiền còn lại bị trừ được "
            "giữ làm khoản phải thu trong lúc tranh chấp còn mở."
        ),
        "TRANSFER_UNMATCHED": (
            "Bút toán áp khoản tiền đã về ngân hàng vào công nợ phải thu của đơn hàng."
        ),
        "ORDER_MAPPING_ERROR": (
            "Bút toán chuyển phí và khoản tiền đã ghi nhận sang đúng đơn hàng, để mỗi đơn "
            "mang đúng số còn phải thu."
        ),
    },
    "en": {
        "FEE_NOT_ACCRUED": (
            "The entry books the payment fee the provider already deducted and the books do "
            "not carry, and lowers the open receivable by the same amount."
        ),
        "STALE_FEE_SCHEDULE": (
            "The entry books the difference caused by the books using an old fee schedule "
            "and lowers the open receivable by the same amount."
        ),
        "COMMISSION_NOT_ACCRUED": (
            "The entry books the marketplace commission deducted on the payout and missing "
            "from the books, and lowers the open receivable by the same amount."
        ),
        "WITHHOLDING_NOT_ACCRUED": (
            "The entry books the withholding deducted on the payout and missing from the "
            "books, and lowers the open receivable by the same amount."
        ),
        "PLATFORM_SUBSIDY_MISSING": (
            "The entry books the platform subsidy as revenue and brings the unclassified "
            "excess account back to nothing."
        ),
        "REFUND_NOT_SYNCED": (
            "The entry reverses revenue and VAT for the refund already paid back to the "
            "customer, crediting the bank or the cash that paid it."
        ),
        "REFUND_NOT_SYNCED_NO_VAT": (
            "The entry reverses revenue for the refund already paid back to the customer, "
            "crediting the bank or the cash that paid it; the books carry no VAT on this order, "
            "so there is no VAT line."
        ),
        "DUPLICATE_CAPTURE": (
            "The entry books the money and the fee of the extra capture and records what is "
            "owed back to the customer for it."
        ),
        "CHARGEBACK": (
            "The dispute handling charge is booked as an expense and the rest of the disputed "
            "amount is held as a receivable while the dispute is open."
        ),
        "TRANSFER_UNMATCHED": (
            "The entry applies the bank credit to the open receivable of the order."
        ),
        "ORDER_MAPPING_ERROR": (
            "The entry moves the booked fee and receipt to the right order, so that each "
            "order carries what it still owes."
        ),
    },
}

_TEXT: dict[str, dict[str, str]] = {
    "vi": {
        "head": "Đề xuất cho đơn hàng {order}: {name}.",
        "orders": "Các đơn hàng liên quan: {orders}.",
        "amount": "Số tiền cần phê duyệt: {amount}.",
        "review_amount": "Số tiền liên quan là {amount}.",
        "no_money": "Không có khoản tiền nào đang bị ảnh hưởng trong hành động này ({amount}).",
        "entry": "Bút toán đề xuất:",
        "line_debit": "{order}: Nợ {account}{name}, {amount}.",
        "line_credit": "{order}: Có {account}{name}, {amount}.",
        "carrier_date": "Ngày chuyển tiền dự kiến theo hợp đồng: {day}.",
        "no_cancellation_time": (
            "Chưa ghi nhận thời điểm hủy đơn hàng, nên chưa thể đưa ra ngày mục tiêu hoàn tiền."
        ),
        "books_may_need": (
            "Sổ sách có thể cần một bút toán sau khi hành động này được thực hiện; "
            "hệ thống sẽ hiển thị bút toán đó khi dữ liệu thay đổi."
        ),
        "waiting": "Còn {amount} chưa tới hạn thanh toán; kiểm tra lại vào ngày {day}.",
        "waiting_no_date": (
            "Còn {amount} chưa tới hạn thanh toán; chưa có ngày kiểm tra lại vì đơn hàng "
            "chưa được giao nên chưa có mốc nào bắt đầu tính thời hạn thanh toán."
        ),
        "uncovered": "Thao tác này không bao gồm các phát hiện sau, cần người xem xét: {items}.",
        "wait_uncovered": (
            "Khoản chờ này không bao gồm các phát hiện sau, cần một người xem xét: {items}."
        ),
        "person": ("Cần ghi nhận một quyết định xác nhận trước khi đề xuất được phê duyệt."),
        "approval": "Phê duyệt: {text}",
        "note_head": "Đơn hàng {order} đang được theo dõi: {name}.",
        "note_none": "Hiện chưa có hành động nào được đề xuất.",
    },
    "en": {
        "head": "Proposal for order {order}: {name}.",
        "orders": "Orders involved: {orders}.",
        "amount": "Amount to approve: {amount}.",
        "review_amount": "The amount involved is {amount}.",
        "no_money": "No money is at stake in this action ({amount}).",
        "entry": "Proposed journal entry:",
        "line_debit": "{order}: Debit {account}{name}, {amount}.",
        "line_credit": "{order}: Credit {account}{name}, {amount}.",
        "carrier_date": "Expected remittance date under the contract: {day}.",
        "no_cancellation_time": (
            "The cancellation time is not recorded, so no target date can be given for the refund."
        ),
        "books_may_need": (
            "The books may need an entry once this action is done; the product will show it "
            "when the records change."
        ),
        "waiting": "{amount} is still due and not yet overdue; check again on {day}.",
        "waiting_no_date": (
            "{amount} is still due and not yet overdue; there is no re-check date because "
            "the order has not been delivered, so nothing has started the payout clock."
        ),
        "uncovered": (
            "This action does not cover the following findings, which need a person: {items}."
        ),
        "wait_uncovered": (
            "This wait does not cover the following findings, which need a person to look at "
            "them: {items}."
        ),
        "person": "A determination must be recorded before the proposal can be approved.",
        "approval": "Approval: {text}",
        "note_head": "Order {order} is on the watch list: {name}.",
        "note_none": "No action is proposed now.",
    },
}


def _uncovered_items(lang: str, uncovered: Sequence[UncoveredFinding]) -> str:
    """The causes left to a person, by name, each once; the codes and finding ids stay inside."""
    return "; ".join(dict.fromkeys(_cause_name(lang, u.code) for u in uncovered))


def _cause_name(lang: str, cause: str) -> str:
    name = _CAUSE[lang].get(cause)
    if name is None:
        raise PolicyError(f"no name for the cause {cause!r}")
    return name


def _waiting_line(lang: str, waiting: Waiting) -> str:
    text = _TEXT[lang]
    amount = format_vnd(waiting.still_due_vnd, lang)
    if waiting.recheck_date is None:
        return text["waiting_no_date"].format(amount=amount)
    return text["waiting"].format(amount=amount, day=format_day(waiting.recheck_date))


def render_wait(
    lang: str,
    order: str,
    cause: str,
    waiting: Waiting,
    uncovered: Sequence[UncoveredFinding],
) -> str:
    """The note of a wait: what is due, when to look again or why there is no date, and the
    findings that a wait does not cover."""
    text = _TEXT[lang]
    lines = [
        text["note_head"].format(order=order, name=_cause_name(lang, cause)),
        _waiting_line(lang, waiting),
        text["note_none"],
    ]
    if uncovered:
        lines.append(text["wait_uncovered"].format(items=_uncovered_items(lang, uncovered)))
    return "\n".join(lines)


def _recipient_phrase(lang: str, kind: Recipient, ref: str | None) -> str:
    phrase = _RECIPIENT[lang][kind]
    return phrase if ref is None else f"{phrase} {display_name(ref, lang)}"


def render_plan(lang: str, plan: ProposalPlan, context: DraftContext) -> str:
    """The draft of a plan: its components, entry, dates, wait, approval and what it leaves out."""
    text = _TEXT[lang]
    order = str(plan.order_id)
    all_orders = ", ".join(str(o) for o in plan.order_ids)
    entry_orders = ", ".join(dict.fromkeys(str(line.order_id) for line in plan.journal_lines))
    lines = [text["head"].format(order=order, name=_cause_name(lang, plan.cause_code))]
    if len(plan.order_ids) > 1:
        lines.append(text["orders"].format(orders=all_orders))
    for component in plan.components:
        amount = format_vnd(component.amount_vnd, lang)
        if component.kind is Action.LINK_CORRECTION and context.link is not None:
            paid, unpaid = context.link
            lines.append(_LINK[lang].format(amount=amount, paid=paid, unpaid=unpaid))
            continue
        sentence = _ACTION[lang][component.kind].format(
            amount=amount,
            recipient=_recipient_phrase(lang, component.recipient_kind, component.recipient_ref),
            order=order,
            orders=all_orders,
            entry_orders=entry_orders or order,
        )
        if component.kind is Action.INTERNAL_REVIEW and component.amount_vnd > 0:
            sentence += " " + text["review_amount"].format(amount=amount)
        lines.append(sentence)
    if context.expected_remit is not None:
        lines.append(text["carrier_date"].format(day=format_day(context.expected_remit)))
    if plan.journal_lines:
        lines.append(text["entry"])
        for line in plan.journal_lines:
            debit = line.debit_vnd > 0
            name = _ACCOUNT[lang].get(context.account_names.get(line.account_code, ""), "")
            lines.append(
                text["line_debit" if debit else "line_credit"].format(
                    order=str(line.order_id),
                    account=line.account_code,
                    name=f" ({name})" if name else "",
                    amount=format_vnd(line.debit_vnd if debit else line.credit_vnd, lang),
                )
            )
        names = {context.account_names.get(line.account_code) for line in plan.journal_lines}
        key = plan.cause_code
        if key == "REFUND_NOT_SYNCED" and "output_vat" not in names:
            key = "REFUND_NOT_SYNCED_NO_VAT"
        explanation = _ENTRY[lang].get(key)
        if explanation is not None:
            lines.append(explanation)
    for ref in plan.reference_dates:
        over = _DATE_OVER.get(ref.kind) if ref.on < context.as_of else None
        lines.append(
            (_DATE_LABEL[lang][ref.kind] if over is None else over[lang]).format(
                day=format_day(ref.on),
                source=dict(context.citation)[lang],
                resolution=context.resolution_days,
                compensation=context.compensation_days,
            )
        )
    if context.no_cancellation_time:
        lines.append(text["no_cancellation_time"])
    if plan.waiting is not None:
        lines.append(_waiting_line(lang, plan.waiting))
    if context.books_may_need_entry:
        lines.append(text["books_may_need"])
    amount = format_vnd(plan.action_amount_vnd, lang)
    if plan.action_amount_vnd > 0:
        lines.append(text["amount"].format(amount=amount))
    else:
        lines.append(text["no_money"].format(amount=amount))
    approval = plan.approval.text_vi if lang == "vi" else plan.approval.text_en
    lines.append(text["approval"].format(text=approval))
    if plan.uncovered:
        lines.append(text["uncovered"].format(items=_uncovered_items(lang, plan.uncovered)))
    if plan.needs_person:
        lines.append(text["person"])
    return "\n".join(lines)
