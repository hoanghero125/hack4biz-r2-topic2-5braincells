"""The rules-only stand-in (agent-contracts 7).

It writes the investigation result from the facts the core's decision holds: the cause is the
core's, the hypotheses are the cause and its documented near-misses, and every text is a template
in both languages that carries references and no digit. It is the content of the rules-only answer
and the replacement text when the checker rejects or replaces the agent's text (the oracle of design
4.10 is not built).

It computes nothing and reads no verdict: the action arrives in `StandInFacts`, filled by the
caller from the core's decision. No template contains a phrase of the checker's word lists or a
contact pattern, whatever the order's window or contact rule, so C8 and C11 pass on every output.
"""

import hashlib
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from mra.agent.schema import (
    NO_RECIPIENT,
    RECIPIENTS,
    TOKEN,
    CauseCode,
    JsonValue,
    validate_result,
)
from mra.agent.types import (
    ZERO_USAGE,
    FactRegistry,
    Investigation,
    InvestigationSource,
    InvestigationStatus,
    canonical_json,
    investigation_id,
)
from mra.core.params import DEFAULT_PARAMS
from mra.core.policy_table import Action, policy_row
from mra.core.records import OrderId
from mra.core.scope import MerchantScope

__all__ = ["SOURCE_DETERMINISTIC", "Investigation", "StandInFacts", "stand_in"]

SOURCE_DETERMINISTIC = InvestigationSource.DETERMINISTIC.value

type Pair = tuple[str, str]  # Vietnamese, English


@dataclass(frozen=True, slots=True)
class StandInFacts:
    """The facts of the core's decision, field by field, with no default (architecture 2.2).

    The stand-in never works the action out again: `components` and `recipient` are the core's."""

    cause_code: str
    amounts: Mapping[str, int]
    dates: Mapping[str, date]
    references: tuple[str, ...]
    components: tuple[str, ...]
    recipient: str


# The five names of a finding reference (agent-contracts 4), split by what they hold.
_AMOUNT_NAMES = ("exposure_vnd", "action_amount_vnd", "book_gap_vnd")
_DATE_NAMES = ("recheck_date", "reference_deadline")

_PENDING = "CAUSE_PENDING"  # the policy's name for an order no cause explains
_NOT_ASSESSED = "NOT_ASSESSED"
_MAPPING = CauseCode.ORDER_MAPPING_ERROR
_UNDETERMINED = CauseCode.UNDETERMINED
_NONE = CauseCode.NONE
_WAIT_ROW = CauseCode.IN_TRANSIT  # the row whose owner a wait has, whatever the cause

_IDENTIFIER = re.compile(f"{TOKEN}{{1,{DEFAULT_PARAMS.identifier_max_length.value}}}")

# What the records show against each near-miss, and how each cause reads (the
# near-miss lists are the dataset study's, A.5). A cause code is written once in the agent, in
# `CauseCode`; every other place names its member.
_C = CauseCode
_NEAR_MISSES: Mapping[str, tuple[CauseCode, ...]] = {
    _C.IN_TRANSIT: (_C.SETTLEMENT_LATE, _C.COD_NOT_REMITTED),
    _C.SETTLEMENT_LATE: (_C.IN_TRANSIT, _C.PROVIDER_HOLD),
    _C.COD_NOT_REMITTED: (_C.IN_TRANSIT,),
    _C.FEE_OVERCHARGE: (_C.STALE_FEE_SCHEDULE, _C.NONE),
    _C.STALE_FEE_SCHEDULE: (_C.FEE_OVERCHARGE, _C.FEE_NOT_ACCRUED),
    _C.FEE_NOT_ACCRUED: (
        _C.STALE_FEE_SCHEDULE,
        _C.COMMISSION_NOT_ACCRUED,
        _C.WITHHOLDING_NOT_ACCRUED,
    ),
    _C.COMMISSION_NOT_ACCRUED: (_C.FEE_NOT_ACCRUED, _C.WITHHOLDING_NOT_ACCRUED),
    _C.WITHHOLDING_NOT_ACCRUED: (_C.FEE_NOT_ACCRUED, _C.COMMISSION_NOT_ACCRUED),
    _C.PLATFORM_SUBSIDY_MISSING: (_C.NONE,),
    _C.DUPLICATE_CAPTURE: (_C.ORDER_MAPPING_ERROR,),
    _C.CANCEL_NOT_REFUNDED: (_C.REFUND_NOT_SYNCED,),
    _C.REFUND_NOT_SYNCED: (_C.CANCEL_NOT_REFUNDED,),
    _C.CHARGEBACK: (_C.NONE,),
    _C.ORDER_MAPPING_ERROR: (_C.FALSE_PAYMENT_SUCCESS, _C.DUPLICATE_CAPTURE),
    _C.FALSE_PAYMENT_SUCCESS: (_C.ORDER_MAPPING_ERROR,),
    _C.TRANSFER_UNMATCHED: (_C.NONE,),
    _C.PARTIAL_PAYMENT: (_C.PROVIDER_HOLD,),
    _C.PROVIDER_HOLD: (_C.PARTIAL_PAYMENT, _C.SETTLEMENT_LATE),
    _C.SHIPPING_OMITTED: (_C.DUPLICATE_CAPTURE, _C.NONE),
    _C.PAYOUT_NETTING: (_C.NONE,),
    _C.CASH_DRAWER_SHORT: (_C.NONE,),
    _C.UNDETERMINED: (_C.NONE,),
}

# code -> (how the cause reads, what the records show against it). Each is (Vietnamese, English).
_CAUSES: Mapping[str, tuple[Pair, Pair]] = {
    _C.NONE: (
        ("không có chênh lệch nào", "no difference at all"),
        (
            "Các bản ghi cho thấy vẫn còn một chênh lệch cần xử lý.",
            "The records show a difference that still needs handling.",
        ),
    ),
    _C.IN_TRANSIT: (
        (
            "tiền vẫn đang trên đường về trong thời hạn thanh toán",
            "money still on its way inside its settlement window",
        ),
        ("Khoản chi trả đã tới mốc chốt.", "The payout has already reached its cut-off."),
    ),
    _C.SETTLEMENT_LATE: (
        (
            "khoản thanh toán đã qua mốc chốt của nhà cung cấp mà chưa về",
            "a settlement past the provider's cut-off that has not arrived",
        ),
        ("Khoản chi trả chưa tới mốc chốt.", "The payout has not reached its cut-off yet."),
    ),
    _C.COD_NOT_REMITTED: (
        (
            "tiền thu hộ mà đơn vị vận chuyển chưa nộp lại",
            "cash on delivery that the carrier has not handed over",
        ),
        (
            "Khoản nộp lại của đơn vị vận chuyển đã được ghi nhận.",
            "The carrier's remittance is recorded.",
        ),
    ),
    _C.FEE_OVERCHARGE: (
        ("phí thu cao hơn mức trong hợp đồng", "a fee charged above the contract rate"),
        ("Mức phí đã thu khớp với hợp đồng.", "The fee charged matches the contract rate."),
    ),
    _C.STALE_FEE_SCHEDULE: (
        (
            "bảng phí không còn khớp với hợp đồng",
            "a fee table that no longer matches the contract",
        ),
        ("Bảng phí đang dùng khớp với hợp đồng.", "The fee table in use matches the contract."),
    ),
    _C.FEE_NOT_ACCRUED: (
        ("khoản phí chưa được ghi vào sổ", "a fee the books have not recorded"),
        ("Sổ sách đã có khoản phí.", "The books already hold the fee."),
    ),
    _C.COMMISSION_NOT_ACCRUED: (
        ("khoản hoa hồng chưa được ghi vào sổ", "a commission the books have not recorded"),
        ("Sổ sách đã có khoản hoa hồng.", "The books already hold the commission."),
    ),
    _C.WITHHOLDING_NOT_ACCRUED: (
        (
            "khoản thuế khấu trừ chưa được ghi vào sổ",
            "a withholding the books have not recorded",
        ),
        ("Sổ sách đã có khoản khấu trừ.", "The books already hold the withholding."),
    ),
    _C.PLATFORM_SUBSIDY_MISSING: (
        ("khoản hỗ trợ của sàn chưa có trong sổ", "a platform subsidy that is not in the books"),
        ("Khoản hỗ trợ của sàn đã có trong sổ.", "The platform subsidy is already in the books."),
    ),
    _C.DUPLICATE_CAPTURE: (
        (
            "cùng một khoản thanh toán bị ghi nhận hai lần",
            "the same payment captured twice",
        ),
        (
            "Các bản ghi chỉ có một lần ghi nhận.",
            "The records show a single capture.",
        ),
    ),
    _C.CANCEL_NOT_REFUNDED: (
        (
            "đơn đã hủy nhưng tiền chưa được trả lại",
            "a cancelled order whose money was not returned",
        ),
        (
            "Đã có khoản hoàn tiền ghi nhận cho đơn hàng.",
            "A refund is already recorded for the order.",
        ),
    ),
    _C.REFUND_NOT_SYNCED: (
        (
            "khoản hoàn tiền chưa được đồng bộ vào sổ",
            "a refund that the books have not picked up",
        ),
        ("Khoản hoàn tiền đã có trong sổ.", "The refund is already in the books."),
    ),
    _C.CHARGEBACK: (
        (
            "một tranh chấp do mạng thẻ khởi xướng",
            "a dispute raised through the card network",
        ),
        ("Mạng thẻ không nêu tranh chấp nào.", "The card network has raised no dispute."),
    ),
    _C.ORDER_MAPPING_ERROR: (
        ("khoản thanh toán gắn với sai đơn hàng", "a payment linked to the wrong order"),
        (
            "Khoản thanh toán và đơn hàng khớp liên kết.",
            "The payment and the order agree on their link.",
        ),
    ),
    _C.FALSE_PAYMENT_SUCCESS: (
        (
            "khoản thanh toán báo thành công nhưng không về tới ngân hàng",
            "a payment reported as successful that never reached the bank",
        ),
        ("Khoản thanh toán đã về tới ngân hàng.", "The payment reached the bank."),
    ),
    _C.TRANSFER_UNMATCHED: (
        ("khoản chuyển khoản không ghi mã đơn", "a bank transfer without an order reference"),
        (
            "Khoản chuyển khoản khớp với một đơn hàng.",
            "The transfer matches an order.",
        ),
    ),
    _C.PARTIAL_PAYMENT: (
        (
            "khoản thanh toán nhỏ hơn tổng đơn hàng",
            "a payment smaller than the order total",
        ),
        ("Khoản thanh toán bằng tổng đơn hàng.", "The payment equals the order total."),
    ),
    _C.PROVIDER_HOLD: (
        ("khoản chi trả đang bị nhà cung cấp giữ lại", "a payout held by the provider"),
        ("Nhà cung cấp không báo khoản giữ nào.", "The provider shows no hold."),
    ),
    _C.SHIPPING_OMITTED: (
        (
            "tiền vận chuyển bị bỏ sót khỏi đối soát",
            "shipping money left out of the settlement",
        ),
        ("Đối soát đã gồm tiền vận chuyển.", "The settlement includes the shipping money."),
    ),
    _C.PAYOUT_NETTING: (
        ("khoản chi trả bị bù trừ giảm đi", "a payout reduced by an amount netted off"),
        ("Khoản chi trả không có khoản bù trừ.", "The payout shows no netted amount."),
    ),
    _C.CASH_DRAWER_SHORT: (
        (
            "két tiền mặt có ít hơn doanh số ghi nhận",
            "a cash drawer that holds less than the sales record",
        ),
        (
            "Số đếm trong két khớp với doanh số ghi nhận.",
            "The drawer count matches the sales record.",
        ),
    ),
    _C.UNDETERMINED: (
        (
            "một nguyên nhân mà các bản ghi chưa xác định được",
            "a cause the records cannot tell",
        ),
        ("Các bản ghi chưa xác định được nguyên nhân.", "The records do not settle the cause."),
    ),
}

# What each component does, as one sentence of the summary and of the draft. `{addressee}` is the
# party the core's plan writes to.
_ACTIONS: Mapping[str, Pair] = {
    "WAIT": (
        "Chờ khoản tiền còn trong thời hạn thanh toán; không gửi gì đi.",
        "Wait for the money still inside its settlement window; nothing is sent.",
    ),
    "CLAIM": (
        "Gửi yêu cầu bồi hoàn tới {addressee}.",
        "Raise a claim with {addressee}.",
    ),
    "PROVIDE_DOCUMENTS": (
        "Gửi chứng từ bổ sung cho bên đang giữ tiền.",
        "Send the supporting documents to the party holding the money.",
    ),
    "DISPUTE_CHARGEBACK": (
        "Phản hồi tranh chấp bằng chứng từ đã có.",
        "Answer the dispute with the evidence on file.",
    ),
    "REFUND_CUSTOMER": (
        "Hoàn tiền cho khách hàng.",
        "Return the money to the customer.",
    ),
    "COLLECT_FROM_CUSTOMER": (
        "Thu phần còn lại của đơn từ khách hàng.",
        "Recover the remaining balance of the order from the customer.",
    ),
    "BOOK_CORRECTION": (
        "Điều chỉnh bút toán trong sổ sách.",
        "Correct the entry in the books.",
    ),
    "LINK_CORRECTION": (
        "Sửa liên kết giữa khoản thanh toán và đơn hàng.",
        "Correct the link between the payment and the order.",
    ),
    "APPLY_BANK_CREDIT": (
        "Ghi khoản tiền ngân hàng vào đúng đơn hàng.",
        "Apply the bank credit to the right order.",
    ),
    "INTERNAL_REVIEW": (
        "Người phụ trách xem xét đơn trước khi gửi bất cứ điều gì.",
        "A person reviews the order before anything is sent.",
    ),
}

_ADDRESSEES: Mapping[str, Pair] = {
    "CARRIER": ("đơn vị vận chuyển", "the carrier"),
    "PROVIDER": ("nhà cung cấp thanh toán", "the payment provider"),
    "MARKETPLACE": ("sàn thương mại", "the marketplace"),
    "CUSTOMER": ("khách hàng", "the customer"),
    "INTERNAL": ("bộ phận phụ trách trong doanh nghiệp", "the team in charge"),
    NO_RECIPIENT: ("không gửi cho ai", "nobody; nothing is sent"),
}

_MAPPING_GATEWAY: Pair = (
    "Tham chiếu của cổng thanh toán là đúng: khoản thanh toán thuộc đơn mà nó nêu.",
    "The gateway reference holds: the payment belongs to the order it names.",
)
_MAPPING_OMS: Pair = (
    "Liên kết của hệ thống đơn hàng là đúng: khoản thanh toán thuộc đơn mà hệ thống đã gắn.",
    "The order system's link holds: the payment belongs to the order the system linked it to.",
)
_QUESTION_MAPPING: Pair = (
    "Liên kết nào là đúng, tham chiếu của cổng thanh toán hay liên kết của hệ thống đơn hàng? "
    "Một người quyết định trước khi gửi bất cứ điều gì.",
    "Which link holds, the gateway reference or the order system's link? "
    "A person decides before anything is sent.",
)
_QUESTION_UNDETERMINED: Pair = (
    "Nguyên nhân nào giải thích đơn này? Một người quyết định trước khi gửi bất cứ điều gì.",
    "Which cause explains this order? A person decides before anything is sent.",
)
# Said instead of the plain cause sentence, which alone would read as if no order took the money.
_TRANSFER_UNMATCHED_RECORDS: Pair = (
    "Khách đã chuyển khoản nhưng nội dung chuyển không ghi mã đơn. Bộ quy tắc đã gắn khoản này "
    "vào đơn theo số tiền và ngày; sổ sách chưa ghi nhận.",
    "The customer paid by bank transfer, but the transfer text did not give the order reference. "
    "The rules matched this money to the order by amount and date; the books have not recorded it.",
)
_CONCLUSION: Pair = (
    "Dù cách giải thích nào đúng, đơn này do một người xem xét và chưa có gì được gửi ra ngoài "
    "doanh nghiệp cho đến khi người đó trả lời.",
    "Whichever explanation holds, a person reviews this order and nothing leaves the business "
    "until that person has answered.",
)


def _ref(name: str) -> str:
    return "{{" + name + "}}"


def _finding(name: str) -> str:
    return _ref("finding." + name)


def _refused(reason: str) -> ValueError:
    return ValueError(f"the stand-in refuses its facts: {reason}")


def _checked(scope: MerchantScope, order_id: OrderId, facts: StandInFacts) -> tuple[str, bool]:
    """Refuse what has no meaning; return the cause as written and whether it is a
    wait. Every refusal is a `ValueError`."""
    if order_id not in scope.orders:
        raise _refused("the order is not one of the merchant's")
    if not isinstance(facts.cause_code, str) or facts.cause_code in (_NONE, _NOT_ASSESSED):
        raise _refused("there is nothing to stand in for under this cause")
    for name, amount in facts.amounts.items():
        if name not in _AMOUNT_NAMES or type(amount) is not int:
            raise _refused("an amount is a whole number under one of the three amount names")
    for name, day in facts.dates.items():
        if name not in _DATE_NAMES or type(day) is not date:
            raise _refused("a date is a date under one of the two date names")
    for reference in facts.references:
        if not isinstance(reference, str) or _IDENTIFIER.fullmatch(reference) is None:
            raise _refused("a reference is one plain identifier")
    if not facts.components:
        raise _refused("the action has no component")
    if not all(isinstance(component, str) for component in facts.components):
        raise _refused("a component is a name")
    row = policy_row(facts.cause_code)  # PolicyError (a ValueError) for a code with no row
    waits = facts.components == (Action.WAIT.value,)
    allowed = {
        action.value
        for action in (*row.allowed, *policy_row(facts.cause_code, determined=True).allowed)
    }
    if not waits and not set(facts.components) <= allowed:
        raise _refused("a component the row of the cause does not allow")
    if Action.WAIT.value in facts.components and not waits:
        raise _refused("a wait stands alone")
    if facts.recipient not in RECIPIENTS:
        raise _refused("the recipient is not one of the contract's")
    return (_UNDETERMINED if facts.cause_code == _PENDING else facts.cause_code), waits


def _owner(scope: MerchantScope, facts: StandInFacts, waits: bool) -> str:
    """The wait row's owner for a wait, else the row's, else the catalogue's default."""
    row = policy_row(_WAIT_ROW if waits else facts.cause_code)
    if row.owner_team is not None:
        return row.owner_team
    for cause in scope.reference.root_causes:
        if cause.root_cause_code == facts.cause_code and cause.default_owner is not None:
            return cause.default_owner
    raise _refused("no owner for the cause")


def _text(pair: Pair) -> dict[str, JsonValue]:
    return {"vi": pair[0], "en": pair[1]}


def _join(*parts: Pair) -> Pair:
    return (" ".join(vi for vi, _ in parts), " ".join(en for _, en in parts))


def _records(references: Sequence[str]) -> list[Pair]:
    if not references:
        return []
    cited = ", ".join(_ref(reference) for reference in references)
    return [(f"Bản ghi: {cited}.", f"Records: {cited}.")]


def _figures(facts: StandInFacts, *names: str) -> list[Pair]:
    """The sentences for the facts that exist, among `names`, each with its finding reference."""
    sentences: dict[str, Pair] = {
        "exposure_vnd": (
            f"Chênh lệch hiện tại là {_finding('exposure_vnd')}.",
            f"The difference now stands at {_finding('exposure_vnd')}.",
        ),
        "book_gap_vnd": (
            f"Sổ sách lệch {_finding('book_gap_vnd')}.",
            f"The books are out by {_finding('book_gap_vnd')}.",
        ),
        "action_amount_vnd": (
            f"Số tiền mà hành động đề xuất bao phủ là {_finding('action_amount_vnd')}.",
            f"The amount the proposed action covers is {_finding('action_amount_vnd')}.",
        ),
        "recheck_date": (
            f"Đơn được kiểm tra lại vào {_finding('recheck_date')}.",
            f"The order is checked again on {_finding('recheck_date')}.",
        ),
        "reference_deadline": (
            f"Mốc tham chiếu là {_finding('reference_deadline')}.",
            f"The reference date is {_finding('reference_deadline')}.",
        ),
    }
    return [sentences[name] for name in names if name in facts.amounts or name in facts.dates]


def _hypothesis(
    cause: str, status: str, statement: Pair, evidence_for: list[str], evidence_against: list[str]
) -> dict[str, JsonValue]:
    return {
        "cause": cause,
        "status": status,
        "statement": _text(statement),
        "evidence_for": [*evidence_for],
        "evidence_against": [*evidence_against],
    }


def _hypotheses(written: str, references: list[str]) -> list[JsonValue]:
    cited = _records(references)
    label = _CAUSES[written][0]
    if written == _MAPPING:
        own: list[dict[str, JsonValue]] = [
            _hypothesis(written, "UNRESOLVED", _join(_MAPPING_GATEWAY, *cited), references, []),
            _hypothesis(written, "UNRESOLVED", _join(_MAPPING_OMS, *cited), references, []),
        ]
    elif written == _UNDETERMINED:
        own = [
            _hypothesis(written, "UNRESOLVED", _join(_CAUSES[written][1], *cited), references, [])
        ]
    else:
        supported: Pair = (
            f"Các bản ghi ủng hộ cách giải thích này: {label[0]}.",
            f"The records support this reading: {label[1]}.",
        )
        own = [_hypothesis(written, "SUPPORTED", _join(supported, *cited), references, [])]
    rejected = [
        _hypothesis(near, "REJECTED", _CAUSES[near][1], [], references)
        for near in _NEAR_MISSES[written]
    ]
    return [*own, *rejected]


def _input_hash(order_id: OrderId, facts: StandInFacts) -> str:
    """sha256 of the order id and the six facts, as canonical JSON."""
    payload = {
        "order_id": str(order_id),
        "cause_code": facts.cause_code,
        "amounts": dict(facts.amounts),
        "dates": {name: day.isoformat() for name, day in facts.dates.items()},
        "references": list(facts.references),
        "components": list(facts.components),
        "recipient": facts.recipient,
    }
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def stand_in(scope: MerchantScope, order_id: OrderId, facts: StandInFacts) -> Investigation:
    """The rules-only investigation of one order, written from the core's facts (agent-contracts 7).

    `ValueError` for any value the stand-in cannot use; it never falls back to a default."""
    written, waits = _checked(scope, order_id, facts)
    references = list(dict.fromkeys(facts.references))
    asked = written in (_MAPPING, _UNDETERMINED)
    cause = _CAUSES[written][0]
    records_say: Pair = (
        f"Các bản ghi chỉ ra {cause[0]} trên đơn này.",
        f"The records point to {cause[1]} on this order.",
    )
    figures = ["exposure_vnd", "book_gap_vnd"]
    if written == _C.TRANSFER_UNMATCHED:
        records_say = _TRANSFER_UNMATCHED_RECORDS
        if facts.amounts.get("exposure_vnd") == 0:
            figures.remove("exposure_vnd")
    explanation = _join(records_say, *_figures(facts, *figures), *_records(references))
    addressee = _ADDRESSEES[facts.recipient]
    steps = [
        (vi.replace("{addressee}", addressee[0]), en.replace("{addressee}", addressee[1]))
        for vi, en in (_ACTIONS[component] for component in facts.components)
    ]
    summary = _join(*steps, *_figures(facts, "action_amount_vnd"))
    draft = _join(
        (f"Gửi tới: {addressee[0]}.", f"To: {addressee[1]}."),
        (f"Về việc: {cause[0]}.", f"Subject: {cause[1]}."),
        *_records(references),
        *steps,
        *_figures(facts, "action_amount_vnd", "recheck_date", "reference_deadline"),
    )
    question = _QUESTION_MAPPING if written == _MAPPING else _QUESTION_UNDETERMINED
    body: dict[str, JsonValue] = {
        "order_id": str(order_id),
        "primary_cause": written,
        "additional_causes": [],
        "confidence": "LOW" if asked else "HIGH",
        "hypotheses": _hypotheses(written, references),
        "conclusion_under_all_hypotheses": _text(_CONCLUSION) if asked else None,
        "human_determination": {
            "required": asked,
            "question": _text(question) if asked else None,
        },
        "explanation": _text(explanation),
        "proposed_action": {
            "components": [*facts.components],
            "recipient": facts.recipient,
            "owner_team": _owner(scope, facts, waits),
            "plain_summary": _text(summary),
            "draft": _text(draft),
        },
    }
    result = validate_result(body, [row.root_cause_code for row in scope.reference.root_causes])
    registry = FactRegistry()
    for reference in references:
        registry.add_record(reference, "finding_evidence", (reference,))
    input_hash = _input_hash(order_id, facts)
    return Investigation(
        investigation_id=investigation_id(
            source=InvestigationSource.DETERMINISTIC,
            tier=None,
            model_asked=None,
            effort=None,
            prompt_version=None,
            input_hash=input_hash,
            order_id=str(order_id),
        ),
        order_id=order_id,
        merchant_id=scope.merchant.merchant_id,
        source=InvestigationSource.DETERMINISTIC,
        status=InvestigationStatus.COMPLETED,
        result=result,
        failure_class=None,
        tier=None,
        model_asked=None,
        model_served=None,
        effort=None,
        prompt_version=None,
        input_hash=input_hash,
        usage=ZERO_USAGE,
        trace=(),
        registry=registry,
    )
