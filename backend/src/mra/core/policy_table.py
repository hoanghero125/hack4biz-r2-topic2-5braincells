"""The action policy's values and its static table (design 4.7).

Standard library only: no parameter, no verdict, no import of classification or sizing. The
enumerations have exactly the values of the workflow store and of the API contract. The table says,
for every cause code the policy knows, which components may appear, which must, which never, to
whom each goes, and who owns the action; the decision for one order is in `mra.core.policy`.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType


class Action(StrEnum):
    """A component of a proposal."""

    WAIT = "WAIT"
    BOOK_CORRECTION = "BOOK_CORRECTION"
    LINK_CORRECTION = "LINK_CORRECTION"
    APPLY_BANK_CREDIT = "APPLY_BANK_CREDIT"
    CLAIM = "CLAIM"
    PROVIDE_DOCUMENTS = "PROVIDE_DOCUMENTS"
    DISPUTE_CHARGEBACK = "DISPUTE_CHARGEBACK"
    REFUND_CUSTOMER = "REFUND_CUSTOMER"
    COLLECT_FROM_CUSTOMER = "COLLECT_FROM_CUSTOMER"
    INTERNAL_REVIEW = "INTERNAL_REVIEW"


class Recipient(StrEnum):
    PROVIDER = "PROVIDER"
    CARRIER = "CARRIER"
    MARKETPLACE = "MARKETPLACE"
    CUSTOMER = "CUSTOMER"
    BANK = "BANK"
    INTERNAL = "INTERNAL"


class ApprovalRule(StrEnum):
    AMOUNT_ABOVE_THRESHOLD = "AMOUNT_ABOVE_THRESHOLD"
    CHANGES_BOOKS = "CHANGES_BOOKS"
    SINGLE_APPROVAL = "SINGLE_APPROVAL"


class ReferenceDateKind(StrEnum):
    LEGAL_COMPLAINT_UNTIL = "LEGAL_COMPLAINT_UNTIL"
    LEGAL_RESOLUTION_DUE = "LEGAL_RESOLUTION_DUE"
    LEGAL_COMPENSATION_DUE = "LEGAL_COMPENSATION_DUE"
    DOCUMENTS_DUE = "DOCUMENTS_DUE"
    OUR_TARGET = "OUR_TARGET"


class Determination(StrEnum):
    """What a person may answer when an order is sent to one. An agent's reading is not among the
    answers: it cannot be the basis of an action (design 4.6)."""

    ACCEPT_RULES = "ACCEPT_RULES"
    ACCEPT_GATEWAY_LINK = "ACCEPT_GATEWAY_LINK"
    ACCEPT_OMS_LINK = "ACCEPT_OMS_LINK"
    DEFER = "DEFER"


CHANGES_BOOKS: frozenset[Action] = frozenset(
    {Action.BOOK_CORRECTION, Action.LINK_CORRECTION, Action.APPLY_BANK_CREDIT}
)
CUSTOMER_ACTIONS: frozenset[Action] = frozenset(
    {Action.REFUND_CUSTOMER, Action.COLLECT_FROM_CUSTOMER}
)
CHASING: frozenset[Action] = frozenset(
    {
        Action.CLAIM,
        Action.PROVIDE_DOCUMENTS,
        Action.DISPUTE_CHARGEBACK,
        Action.COLLECT_FROM_CUSTOMER,
    }
)
"""The components that pursue money owed to the merchant."""

HOLDER = "HOLDER"
"""Recipient marker: decided per order, by who holds the money."""

ORDER_MAPPING_ERROR = "ORDER_MAPPING_ERROR"

# The accountable owner the catalogue does not name: the wait row, the review of an order no cause
# explains, and an order that is not assessed.
_FINANCE = "merchant_finance"


class PolicyError(ValueError):
    """An input that makes no sense for the policy; never answered with a silent default."""


@dataclass(frozen=True, slots=True)
class PolicyRow:
    """What the policy allows for one cause code.

    `default` is what a rules-only proposal contains, the lead component first. `allowed` is every
    component that may appear, `required` those that must, `one_of` a choice of which at least one
    must appear, `never` the components that may not. `recipients` has one entry per allowed
    component except `WAIT`; `HOLDER` marks a recipient decided per order. `owner_team` is `None`
    where the catalogue's default owner of the code applies.
    """

    code: str
    default: tuple[Action, ...]
    allowed: tuple[Action, ...]
    required: tuple[Action, ...]
    one_of: tuple[Action, ...]
    never: tuple[Action, ...]
    recipients: Mapping[Action, Recipient | str]
    owner_team: str | None
    customer_contact_forbidden: bool


def _row(
    code: str,
    default: tuple[Action, ...],
    recipients: Mapping[Action, Recipient | str],
    *,
    also: tuple[Action, ...] = (),
    required: tuple[Action, ...] | None = None,
    one_of: tuple[Action, ...] = (),
    never: tuple[Action, ...] = (),
    owner: str | None = None,
    forbidden: bool = False,
) -> PolicyRow:
    return PolicyRow(
        code=code,
        default=default,
        allowed=(*default, *also),
        required=default if required is None else required,
        one_of=one_of,
        never=never,
        recipients=MappingProxyType(dict(recipients)),
        owner_team=owner,
        customer_contact_forbidden=forbidden,
    )


_BOOK = Action.BOOK_CORRECTION
_LINK = Action.LINK_CORRECTION
_BANK_CREDIT = Action.APPLY_BANK_CREDIT
_CLAIM = Action.CLAIM
_DOCUMENTS = Action.PROVIDE_DOCUMENTS
_DISPUTE = Action.DISPUTE_CHARGEBACK
_REFUND = Action.REFUND_CUSTOMER
_COLLECT = Action.COLLECT_FROM_CUSTOMER
_REVIEW = Action.INTERNAL_REVIEW
_INTERNAL = Recipient.INTERNAL
_CUSTOMER = Recipient.CUSTOMER

_EVERY_OTHER_COMPONENT = tuple(a for a in Action if a is not Action.WAIT)


def _book_gap(code: str) -> PolicyRow:
    return _row(code, (_BOOK,), {_BOOK: _INTERNAL}, never=(_CLAIM,))


_ROWS: tuple[PolicyRow, ...] = (
    PolicyRow(
        code="IN_TRANSIT",
        default=(Action.WAIT,),
        allowed=(Action.WAIT,),
        required=(Action.WAIT,),
        one_of=(),
        never=_EVERY_OTHER_COMPONENT,
        recipients=MappingProxyType({}),
        owner_team=_FINANCE,
        customer_contact_forbidden=False,
    ),
    _book_gap("FEE_NOT_ACCRUED"),
    _book_gap("COMMISSION_NOT_ACCRUED"),
    _book_gap("WITHHOLDING_NOT_ACCRUED"),
    _book_gap("PLATFORM_SUBSIDY_MISSING"),
    _book_gap("STALE_FEE_SCHEDULE"),
    _row("REFUND_NOT_SYNCED", (_BOOK,), {_BOOK: _INTERNAL}),
    _row("FEE_OVERCHARGE", (_CLAIM,), {_CLAIM: HOLDER, _BOOK: _INTERNAL}, also=(_BOOK,)),
    _row("SHIPPING_OMITTED", (_CLAIM,), {_CLAIM: HOLDER, _BOOK: _INTERNAL}, also=(_BOOK,)),
    _row("SETTLEMENT_LATE", (_CLAIM,), {_CLAIM: HOLDER}),
    _row("COD_NOT_REMITTED", (_CLAIM,), {_CLAIM: Recipient.CARRIER}),
    _row("PAYOUT_NETTING", (_CLAIM,), {_CLAIM: Recipient.MARKETPLACE}),
    _row("PROVIDER_HOLD", (_DOCUMENTS,), {_DOCUMENTS: HOLDER}),
    _row(
        "CHARGEBACK",
        (_DISPUTE, _BOOK),
        {_DISPUTE: Recipient.PROVIDER, _BOOK: _INTERNAL},
    ),
    _row(
        "DUPLICATE_CAPTURE",
        (_REFUND, _BOOK),
        {_REFUND: _CUSTOMER, _BOOK: _INTERNAL},
        required=(_REFUND,),
    ),
    _row(
        "CANCEL_NOT_REFUNDED",
        (_REFUND,),
        {_REFUND: _CUSTOMER, _BOOK: _INTERNAL},
        also=(_BOOK,),
    ),
    _row(
        "PARTIAL_PAYMENT",
        (_COLLECT,),
        {_COLLECT: _CUSTOMER, _BOOK: _INTERNAL},
        also=(_BOOK,),
        required=(),
        one_of=(_COLLECT, _BOOK),
    ),
    _row(
        "TRANSFER_UNMATCHED",
        (_BANK_CREDIT,),
        {_BANK_CREDIT: _INTERNAL},
        never=(_COLLECT,),
        forbidden=True,
    ),
    _row(
        ORDER_MAPPING_ERROR,
        (_REVIEW,),
        {_REVIEW: _INTERNAL},
        never=(_COLLECT,),
        forbidden=True,
    ),
    _row(
        "FALSE_PAYMENT_SUCCESS",
        (_REVIEW,),
        {_REVIEW: _INTERNAL, _COLLECT: _CUSTOMER, _BOOK: _INTERNAL},
        also=(_COLLECT, _BOOK),
    ),
    _row(
        "CASH_DRAWER_SHORT",
        (_REVIEW,),
        {_REVIEW: _INTERNAL, _BOOK: _INTERNAL},
        also=(_BOOK,),
    ),
    _row(
        "CAUSE_PENDING",
        (_REVIEW,),
        {_REVIEW: _INTERNAL},
        never=(_CLAIM, _REFUND, _COLLECT),
        owner=_FINANCE,
        forbidden=True,
    ),
    PolicyRow(
        code="NOT_ASSESSED",
        default=(),
        allowed=(),
        required=(),
        one_of=(),
        never=tuple(Action),
        recipients=MappingProxyType({}),
        owner_team=_FINANCE,
        customer_contact_forbidden=False,
    ),
)

POLICY_TABLE: Mapping[str, PolicyRow] = MappingProxyType({row.code: row for row in _ROWS})
"""One row per catalogue code, and for the two outcomes that are not catalogue codes."""

_MAPPING_DETERMINED = _row(
    ORDER_MAPPING_ERROR,
    (_LINK, _BOOK),
    {_LINK: _INTERNAL, _BOOK: _INTERNAL, _COLLECT: _CUSTOMER},
    also=(_COLLECT,),
    required=(_LINK,),
)
"""The row that replaces the mis-linked row once a person has answered. Which of the two orders may
be contacted is decided per order, so nothing is forbidden here."""


def policy_row(code: str, *, determined: bool = False) -> PolicyRow:
    """The row of a code; `PolicyError` for a code with no row. With `determined`, the row that
    applies once a person has answered; only the mis-linked pair has one."""
    row = POLICY_TABLE.get(code)
    if row is None:
        raise PolicyError(f"the policy has no row for the code {code!r}")
    if determined and code == ORDER_MAPPING_ERROR:
        return _MAPPING_DETERMINED
    return row
