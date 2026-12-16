"""The policy table (design 4.7): 23 rows, each as the design states it. The
expected table is written out here by hand; nothing is read from the product to build it."""

from dataclasses import dataclass

import pytest

from mra.core.classify import CATALOGUE_CODES
from mra.core.policy import CHANGES_BOOKS, CHASING, CUSTOMER_ACTIONS
from mra.core.policy_table import (
    HOLDER,
    POLICY_TABLE,
    Action,
    PolicyError,
    Recipient,
    policy_row,
)

WAIT = Action.WAIT
BOOK = Action.BOOK_CORRECTION
LINK = Action.LINK_CORRECTION
BANK_CREDIT = Action.APPLY_BANK_CREDIT
CLAIM = Action.CLAIM
DOCUMENTS = Action.PROVIDE_DOCUMENTS
DISPUTE = Action.DISPUTE_CHARGEBACK
REFUND = Action.REFUND_CUSTOMER
COLLECT = Action.COLLECT_FROM_CUSTOMER
REVIEW = Action.INTERNAL_REVIEW

INTERNAL = Recipient.INTERNAL
CUSTOMER = Recipient.CUSTOMER
PROVIDER = Recipient.PROVIDER
CARRIER = Recipient.CARRIER
MARKETPLACE = Recipient.MARKETPLACE

ALL_ACTIONS = frozenset(Action)
EXTRA_CODES = ("CAUSE_PENDING", "NOT_ASSESSED")


@dataclass(frozen=True)
class Expected:
    default: tuple[Action, ...]
    allowed: frozenset[Action]
    required: frozenset[Action]
    one_of: frozenset[Action]
    never: frozenset[Action]
    recipients: dict[Action, Recipient | str]
    owner: str | None
    forbidden: bool  # true on three rows only: the unapplied transfer, the pair, cause pending


def row(
    default: tuple[Action, ...],
    *,
    allowed: tuple[Action, ...] = (),
    required: tuple[Action, ...] | None = None,
    one_of: tuple[Action, ...] = (),
    never: tuple[Action, ...] = (),
    recipients: dict[Action, Recipient | str],
    owner: str | None = None,
    forbidden: bool = False,
) -> Expected:
    return Expected(
        default=default,
        allowed=frozenset(default) | frozenset(allowed),
        required=frozenset(default if required is None else required),
        one_of=frozenset(one_of),
        never=frozenset(never),
        recipients=recipients,
        owner=owner,
        forbidden=forbidden,
    )


BOOK_GAP = row((BOOK,), never=(CLAIM,), recipients={BOOK: INTERNAL})

EXPECTED: dict[str, Expected] = {
    # design 4.7: only WAIT, with a re-check date; the owner is the wait row's
    "IN_TRANSIT": Expected(
        default=(WAIT,),
        allowed=frozenset({WAIT}),
        required=frozenset({WAIT}),
        one_of=frozenset(),
        never=ALL_ACTIONS - {WAIT},
        recipients={},
        owner="merchant_finance",
        forbidden=False,
    ),
    "FEE_NOT_ACCRUED": BOOK_GAP,
    "COMMISSION_NOT_ACCRUED": BOOK_GAP,
    "WITHHOLDING_NOT_ACCRUED": BOOK_GAP,
    "PLATFORM_SUBSIDY_MISSING": BOOK_GAP,
    "STALE_FEE_SCHEDULE": BOOK_GAP,
    "REFUND_NOT_SYNCED": row((BOOK,), recipients={BOOK: INTERNAL}),
    "FEE_OVERCHARGE": row((CLAIM,), allowed=(BOOK,), recipients={CLAIM: HOLDER, BOOK: INTERNAL}),
    "SHIPPING_OMITTED": row((CLAIM,), allowed=(BOOK,), recipients={CLAIM: HOLDER, BOOK: INTERNAL}),
    "SETTLEMENT_LATE": row((CLAIM,), recipients={CLAIM: HOLDER}),
    "COD_NOT_REMITTED": row((CLAIM,), recipients={CLAIM: CARRIER}),
    "PAYOUT_NETTING": row((CLAIM,), recipients={CLAIM: MARKETPLACE}),
    "PROVIDER_HOLD": row((DOCUMENTS,), recipients={DOCUMENTS: HOLDER}),
    "CHARGEBACK": row((DISPUTE, BOOK), recipients={DISPUTE: PROVIDER, BOOK: INTERNAL}),
    "DUPLICATE_CAPTURE": row(
        (REFUND, BOOK), required=(REFUND,), recipients={REFUND: CUSTOMER, BOOK: INTERNAL}
    ),
    "CANCEL_NOT_REFUNDED": row(
        (REFUND,), allowed=(BOOK,), recipients={REFUND: CUSTOMER, BOOK: INTERNAL}
    ),
    # no required component; at least one of the two
    "PARTIAL_PAYMENT": row(
        (COLLECT,),
        allowed=(BOOK,),
        required=(),
        one_of=(COLLECT, BOOK),
        recipients={COLLECT: CUSTOMER, BOOK: INTERNAL},
    ),
    "TRANSFER_UNMATCHED": row(
        (BANK_CREDIT,),
        never=(COLLECT,),
        recipients={BANK_CREDIT: INTERNAL},
        forbidden=True,
    ),
    "ORDER_MAPPING_ERROR": row(
        (REVIEW,), never=(COLLECT,), recipients={REVIEW: INTERNAL}, forbidden=True
    ),
    "FALSE_PAYMENT_SUCCESS": row(
        (REVIEW,),
        allowed=(COLLECT, BOOK),
        recipients={REVIEW: INTERNAL, COLLECT: CUSTOMER, BOOK: INTERNAL},
    ),
    "CASH_DRAWER_SHORT": row(
        (REVIEW,), allowed=(BOOK,), recipients={REVIEW: INTERNAL, BOOK: INTERNAL}
    ),
    # a situation no catalogue code names: an internal review only, a person first, nothing to
    # the customer, no claim
    "CAUSE_PENDING": row(
        (REVIEW,),
        never=(CLAIM, REFUND, COLLECT),
        recipients={REVIEW: INTERNAL},
        owner="merchant_finance",
        forbidden=True,
    ),
    # an order that is not assessed: no action
    "NOT_ASSESSED": Expected(
        default=(),
        allowed=frozenset(),
        required=frozenset(),
        one_of=frozenset(),
        never=ALL_ACTIONS,
        recipients={},
        owner="merchant_finance",
        forbidden=False,
    ),
}


def test_the_expected_table_covers_the_21_catalogue_codes_and_the_two_outcomes() -> None:
    # the check on the test's own table, so a code cannot be missing from it unnoticed
    assert len(CATALOGUE_CODES) == 21
    assert set(EXPECTED) == set(CATALOGUE_CODES) | set(EXTRA_CODES)
    assert len(EXPECTED) == 23


def test_ac2_the_table_has_exactly_23_keys() -> None:
    assert len(POLICY_TABLE) == 23
    assert set(POLICY_TABLE) == set(CATALOGUE_CODES) | set(EXTRA_CODES)


def test_ac2_none_is_not_a_row_a_matched_order_gets_no_action() -> None:
    assert "NONE" not in POLICY_TABLE


@pytest.mark.parametrize("code", sorted(EXPECTED))
def test_ac2_each_row_is_as_the_design_states_it(code: str) -> None:
    want = EXPECTED[code]
    got = POLICY_TABLE[code]
    assert got.code == code
    assert got.default == want.default
    assert set(got.allowed) == want.allowed
    assert set(got.required) == want.required
    assert set(got.one_of) == want.one_of
    assert set(got.never) == want.never
    assert dict(got.recipients) == want.recipients
    assert got.owner_team == want.owner
    assert got.customer_contact_forbidden is want.forbidden


@pytest.mark.parametrize("code", sorted(EXPECTED))
def test_ac2_policy_row_returns_the_table_row_before_a_determination(code: str) -> None:
    assert policy_row(code) == POLICY_TABLE[code]
    assert policy_row(code, determined=False) == POLICY_TABLE[code]


@pytest.mark.parametrize("code", sorted(EXPECTED))
def test_ac2_a_row_is_consistent_with_itself(code: str) -> None:
    got = POLICY_TABLE[code]
    assert set(got.default) <= set(got.allowed)
    assert set(got.required) <= set(got.allowed)
    assert set(got.one_of) <= set(got.allowed)
    assert not set(got.never) & set(got.allowed)
    assert len(set(got.default)) == len(got.default)
    # one recipient entry for every allowed component except WAIT
    assert set(got.recipients) == set(got.allowed) - {WAIT}


@pytest.mark.parametrize("code", sorted(set(EXPECTED) - {"NOT_ASSESSED"}))
def test_ac2_every_row_but_not_assessed_has_a_component_in_its_default(code: str) -> None:
    # a proposal never has zero components, whatever the row
    assert len(POLICY_TABLE[code].default) >= 1


@pytest.mark.parametrize(
    "code", [c for c, e in EXPECTED.items() if e.forbidden and c != "ORDER_MAPPING_ERROR"]
)
def test_ac2_a_row_that_forbids_customer_contact_has_no_customer_component(code: str) -> None:
    got = POLICY_TABLE[code]
    assert COLLECT in got.never
    assert not set(got.allowed) & set(CUSTOMER_ACTIONS)
    assert Recipient.CUSTOMER not in got.recipients.values()


def test_ac2_the_mis_linked_row_before_a_determination_has_no_customer_component() -> None:
    got = policy_row("ORDER_MAPPING_ERROR")
    assert got.customer_contact_forbidden is True
    assert COLLECT in got.never
    assert Recipient.CUSTOMER not in got.recipients.values()


def test_ac2_the_mis_linked_row_after_a_determination() -> None:
    got = policy_row("ORDER_MAPPING_ERROR", determined=True)
    assert got.default == (LINK, BOOK)
    assert set(got.allowed) == {LINK, BOOK, COLLECT}
    assert set(got.required) == {LINK}
    assert set(got.one_of) == set()
    assert dict(got.recipients) == {LINK: INTERNAL, BOOK: INTERNAL, COLLECT: CUSTOMER}
    assert got.owner_team is None
    # the contact with the customer is decided per order: nothing is forbidden in the static row
    assert set(got.never) == set()
    assert got.customer_contact_forbidden is False


def test_ac2_the_customer_contact_is_forbidden_on_three_rows_only() -> None:
    forbidden = {code for code, row in POLICY_TABLE.items() if row.customer_contact_forbidden}
    assert forbidden == {"TRANSFER_UNMATCHED", "ORDER_MAPPING_ERROR", "CAUSE_PENDING"}
    assert POLICY_TABLE["IN_TRANSIT"].customer_contact_forbidden is False
    assert POLICY_TABLE["NOT_ASSESSED"].customer_contact_forbidden is False


@pytest.mark.parametrize("code", sorted(set(EXPECTED) - {"ORDER_MAPPING_ERROR"}))
def test_ac2_a_determination_changes_no_row_but_the_mis_linked_one(code: str) -> None:
    assert policy_row(code, determined=True) == policy_row(code, determined=False)


def test_ac2_a_code_with_no_row_is_refused_never_guessed() -> None:
    for code in ("NONE", "NO_SUCH_CAUSE", "", "in_transit"):
        with pytest.raises(PolicyError):
            policy_row(code)


def test_ac2_the_policy_error_is_a_value_error() -> None:
    assert issubclass(PolicyError, ValueError)


def test_ac2_the_components_that_change_the_books_are_exactly_three() -> None:
    assert set(CHANGES_BOOKS) == {BOOK, LINK, BANK_CREDIT}


def test_ac2_the_customer_actions_and_the_chasing_components() -> None:
    assert set(CUSTOMER_ACTIONS) == {REFUND, COLLECT}
    assert set(CHASING) == {CLAIM, DOCUMENTS, DISPUTE, COLLECT}


def test_ac2_the_holder_marker_is_the_word_holder() -> None:
    assert HOLDER == "HOLDER"
    holders = {
        (code, action)
        for code, got in POLICY_TABLE.items()
        for action, who in got.recipients.items()
        if who == HOLDER
    }
    # the four rows that 4.7 addresses to the provider: whoever holds the money (design 5.5)
    assert holders == {
        ("FEE_OVERCHARGE", CLAIM),
        ("SHIPPING_OMITTED", CLAIM),
        ("SETTLEMENT_LATE", CLAIM),
        ("PROVIDER_HOLD", DOCUMENTS),
    }


def test_ac2_no_row_addresses_the_bank() -> None:
    for got in POLICY_TABLE.values():
        assert Recipient.BANK not in got.recipients.values()
