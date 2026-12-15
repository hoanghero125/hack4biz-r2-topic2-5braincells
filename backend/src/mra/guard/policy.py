"""Action policy mapping each root cause to allowed, required, and forbidden actions.

Implements the action policy table in docs/proposal/architecture.md section 4.7.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from mra.agent.types import ActionComponent, OwnerTeam, Recipient

BOOK_CHANGING_COMPONENTS: frozenset[ActionComponent] = frozenset(
    {"BOOK_CORRECTION", "LINK_CORRECTION", "APPLY_BANK_CREDIT"}
)


@dataclass(frozen=True, slots=True)
class ActionRule:
    """Allowed, required, and forbidden action settings for one cause code."""

    cause_code: str
    allowed_components: frozenset[ActionComponent]
    required_components: frozenset[ActionComponent]
    forbidden_components: frozenset[ActionComponent]
    allowed_recipients: frozenset[Recipient]
    default_owner: OwnerTeam
    forbids_customer_contact: bool = False
    # Optional alternative allowed set after a human determination is recorded
    post_determination_allowed: frozenset[ActionComponent] | None = None
    post_determination_required: frozenset[ActionComponent] | None = None


class ActionPolicy:
    """Lookup table for allowed actions, recipients, and owners per cause."""

    def __init__(self, rules: Mapping[str, ActionRule]) -> None:
        self._rules = dict(rules)

    def rule_for(self, cause_code: str) -> ActionRule | None:
        return self._rules.get(cause_code)

    @property
    def rules(self) -> Mapping[str, ActionRule]:
        return self._rules

    def allowed_components(
        self, cause_code: str, *, determination_recorded: bool = False
    ) -> frozenset[ActionComponent]:
        rule = self._rules.get(cause_code)
        if rule is None:
            return frozenset({"INTERNAL_REVIEW"})
        if determination_recorded and rule.post_determination_allowed is not None:
            return rule.post_determination_allowed
        return rule.allowed_components

    def required_components(
        self, cause_code: str, *, determination_recorded: bool = False
    ) -> frozenset[ActionComponent]:
        rule = self._rules.get(cause_code)
        if rule is None:
            return frozenset()
        if determination_recorded and rule.post_determination_required is not None:
            return rule.post_determination_required
        return rule.required_components

    def forbidden_components(
        self, cause_code: str, *, determination_recorded: bool = False
    ) -> frozenset[ActionComponent]:
        rule = self._rules.get(cause_code)
        if rule is None:
            return frozenset()
        if determination_recorded and cause_code == "ORDER_MAPPING_ERROR":
            return frozenset()
        return rule.forbidden_components

    def forbids_customer_contact(
        self, cause_code: str, *, determination_recorded: bool = False
    ) -> bool:
        rule = self._rules.get(cause_code)
        if rule is None:
            return False
        if determination_recorded and cause_code == "ORDER_MAPPING_ERROR":
            return False
        return rule.forbids_customer_contact

    def default_owner(self, cause_code: str) -> OwnerTeam:
        rule = self._rules.get(cause_code)
        if rule is None:
            return "merchant_finance"
        return rule.default_owner


def default_action_policy() -> ActionPolicy:
    """Build the default ActionPolicy matching architecture.md section 4.7."""
    rules: dict[str, ActionRule] = {
        "NONE": ActionRule(
            cause_code="NONE",
            allowed_components=frozenset({"WAIT"}),
            required_components=frozenset({"WAIT"}),
            forbidden_components=frozenset(
                {
                    "CLAIM",
                    "PROVIDE_DOCUMENTS",
                    "DISPUTE_CHARGEBACK",
                    "REFUND_CUSTOMER",
                    "COLLECT_FROM_CUSTOMER",
                    "BOOK_CORRECTION",
                    "LINK_CORRECTION",
                    "APPLY_BANK_CREDIT",
                    "INTERNAL_REVIEW",
                }
            ),
            allowed_recipients=frozenset({"NONE"}),
            default_owner="merchant_finance",
        ),
        "IN_TRANSIT": ActionRule(
            cause_code="IN_TRANSIT",
            allowed_components=frozenset({"WAIT"}),
            required_components=frozenset({"WAIT"}),
            forbidden_components=frozenset(
                {
                    "CLAIM",
                    "PROVIDE_DOCUMENTS",
                    "DISPUTE_CHARGEBACK",
                    "REFUND_CUSTOMER",
                    "COLLECT_FROM_CUSTOMER",
                    "BOOK_CORRECTION",
                    "LINK_CORRECTION",
                    "APPLY_BANK_CREDIT",
                    "INTERNAL_REVIEW",
                }
            ),
            allowed_recipients=frozenset({"NONE"}),
            default_owner="merchant_finance",
        ),
        "FEE_NOT_ACCRUED": ActionRule(
            cause_code="FEE_NOT_ACCRUED",
            allowed_components=frozenset({"BOOK_CORRECTION"}),
            required_components=frozenset({"BOOK_CORRECTION"}),
            forbidden_components=frozenset({"CLAIM"}),
            allowed_recipients=frozenset({"INTERNAL"}),
            default_owner="merchant_finance",
        ),
        "COMMISSION_NOT_ACCRUED": ActionRule(
            cause_code="COMMISSION_NOT_ACCRUED",
            allowed_components=frozenset({"BOOK_CORRECTION"}),
            required_components=frozenset({"BOOK_CORRECTION"}),
            forbidden_components=frozenset({"CLAIM"}),
            allowed_recipients=frozenset({"INTERNAL"}),
            default_owner="merchant_finance",
        ),
        "WITHHOLDING_NOT_ACCRUED": ActionRule(
            cause_code="WITHHOLDING_NOT_ACCRUED",
            allowed_components=frozenset({"BOOK_CORRECTION"}),
            required_components=frozenset({"BOOK_CORRECTION"}),
            forbidden_components=frozenset({"CLAIM"}),
            allowed_recipients=frozenset({"INTERNAL"}),
            default_owner="merchant_finance",
        ),
        "PLATFORM_SUBSIDY_MISSING": ActionRule(
            cause_code="PLATFORM_SUBSIDY_MISSING",
            allowed_components=frozenset({"BOOK_CORRECTION"}),
            required_components=frozenset({"BOOK_CORRECTION"}),
            forbidden_components=frozenset({"CLAIM"}),
            allowed_recipients=frozenset({"INTERNAL"}),
            default_owner="merchant_finance",
        ),
        "STALE_FEE_SCHEDULE": ActionRule(
            cause_code="STALE_FEE_SCHEDULE",
            allowed_components=frozenset({"BOOK_CORRECTION"}),
            required_components=frozenset({"BOOK_CORRECTION"}),
            forbidden_components=frozenset({"CLAIM"}),
            allowed_recipients=frozenset({"INTERNAL"}),
            default_owner="merchant_finance",
        ),
        "REFUND_NOT_SYNCED": ActionRule(
            cause_code="REFUND_NOT_SYNCED",
            allowed_components=frozenset({"BOOK_CORRECTION"}),
            required_components=frozenset({"BOOK_CORRECTION"}),
            forbidden_components=frozenset({"CLAIM"}),
            allowed_recipients=frozenset({"INTERNAL"}),
            default_owner="merchant_finance",
        ),
        "FEE_OVERCHARGE": ActionRule(
            cause_code="FEE_OVERCHARGE",
            allowed_components=frozenset({"CLAIM", "BOOK_CORRECTION"}),
            required_components=frozenset({"CLAIM"}),
            forbidden_components=frozenset(),
            allowed_recipients=frozenset({"PROVIDER", "MARKETPLACE"}),
            default_owner="payment_ops",
        ),
        "SHIPPING_OMITTED": ActionRule(
            cause_code="SHIPPING_OMITTED",
            allowed_components=frozenset({"CLAIM", "BOOK_CORRECTION"}),
            required_components=frozenset({"CLAIM"}),
            forbidden_components=frozenset(),
            allowed_recipients=frozenset({"PROVIDER", "MARKETPLACE"}),
            default_owner="payment_ops",
        ),
        "SETTLEMENT_LATE": ActionRule(
            cause_code="SETTLEMENT_LATE",
            allowed_components=frozenset({"CLAIM"}),
            required_components=frozenset({"CLAIM"}),
            forbidden_components=frozenset(),
            allowed_recipients=frozenset({"PROVIDER", "MARKETPLACE"}),
            default_owner="payment_ops",
        ),
        "COD_NOT_REMITTED": ActionRule(
            cause_code="COD_NOT_REMITTED",
            allowed_components=frozenset({"CLAIM"}),
            required_components=frozenset({"CLAIM"}),
            forbidden_components=frozenset(),
            allowed_recipients=frozenset({"CARRIER"}),
            default_owner="carrier_ops",
        ),
        "PAYOUT_NETTING": ActionRule(
            cause_code="PAYOUT_NETTING",
            allowed_components=frozenset({"CLAIM"}),
            required_components=frozenset({"CLAIM"}),
            forbidden_components=frozenset(),
            allowed_recipients=frozenset({"MARKETPLACE"}),
            default_owner="marketplace_ops",
        ),
        "PROVIDER_HOLD": ActionRule(
            cause_code="PROVIDER_HOLD",
            allowed_components=frozenset({"PROVIDE_DOCUMENTS"}),
            required_components=frozenset({"PROVIDE_DOCUMENTS"}),
            forbidden_components=frozenset(),
            allowed_recipients=frozenset({"PROVIDER", "MARKETPLACE"}),
            default_owner="payment_ops",
        ),
        "CHARGEBACK": ActionRule(
            cause_code="CHARGEBACK",
            allowed_components=frozenset({"DISPUTE_CHARGEBACK", "BOOK_CORRECTION"}),
            required_components=frozenset({"DISPUTE_CHARGEBACK", "BOOK_CORRECTION"}),
            forbidden_components=frozenset(),
            allowed_recipients=frozenset({"PROVIDER"}),
            default_owner="payment_ops",
        ),
        "DUPLICATE_CAPTURE": ActionRule(
            cause_code="DUPLICATE_CAPTURE",
            allowed_components=frozenset({"REFUND_CUSTOMER", "BOOK_CORRECTION"}),
            required_components=frozenset({"REFUND_CUSTOMER", "BOOK_CORRECTION"}),
            forbidden_components=frozenset(),
            allowed_recipients=frozenset({"CUSTOMER", "PROVIDER"}),
            default_owner="payment_ops",
        ),
        "CANCEL_NOT_REFUNDED": ActionRule(
            cause_code="CANCEL_NOT_REFUNDED",
            allowed_components=frozenset({"REFUND_CUSTOMER", "BOOK_CORRECTION"}),
            required_components=frozenset({"REFUND_CUSTOMER"}),
            forbidden_components=frozenset(),
            allowed_recipients=frozenset({"CUSTOMER", "PROVIDER"}),
            default_owner="merchant_finance",
        ),
        "PARTIAL_PAYMENT": ActionRule(
            cause_code="PARTIAL_PAYMENT",
            allowed_components=frozenset({"COLLECT_FROM_CUSTOMER", "BOOK_CORRECTION"}),
            required_components=frozenset(),
            forbidden_components=frozenset(),
            allowed_recipients=frozenset({"CUSTOMER", "INTERNAL"}),
            default_owner="merchant_finance",
        ),
        "TRANSFER_UNMATCHED": ActionRule(
            cause_code="TRANSFER_UNMATCHED",
            allowed_components=frozenset({"APPLY_BANK_CREDIT"}),
            required_components=frozenset({"APPLY_BANK_CREDIT"}),
            forbidden_components=frozenset({"COLLECT_FROM_CUSTOMER"}),
            allowed_recipients=frozenset({"INTERNAL"}),
            default_owner="bank_recon",
            forbids_customer_contact=True,
        ),
        "ORDER_MAPPING_ERROR": ActionRule(
            cause_code="ORDER_MAPPING_ERROR",
            allowed_components=frozenset({"INTERNAL_REVIEW"}),
            required_components=frozenset({"INTERNAL_REVIEW"}),
            forbidden_components=frozenset({"COLLECT_FROM_CUSTOMER"}),
            allowed_recipients=frozenset({"INTERNAL"}),
            default_owner="payment_ops",
            forbids_customer_contact=True,
            post_determination_allowed=frozenset(
                {"LINK_CORRECTION", "BOOK_CORRECTION", "COLLECT_FROM_CUSTOMER", "INTERNAL_REVIEW"}
            ),
            post_determination_required=frozenset({"LINK_CORRECTION", "BOOK_CORRECTION"}),
        ),
        "FALSE_PAYMENT_SUCCESS": ActionRule(
            cause_code="FALSE_PAYMENT_SUCCESS",
            allowed_components=frozenset(
                {"INTERNAL_REVIEW", "COLLECT_FROM_CUSTOMER", "BOOK_CORRECTION"}
            ),
            required_components=frozenset({"INTERNAL_REVIEW"}),
            forbidden_components=frozenset(),
            allowed_recipients=frozenset({"INTERNAL", "CUSTOMER"}),
            default_owner="payment_ops",
        ),
        "CASH_DRAWER_SHORT": ActionRule(
            cause_code="CASH_DRAWER_SHORT",
            allowed_components=frozenset({"INTERNAL_REVIEW", "BOOK_CORRECTION"}),
            required_components=frozenset({"INTERNAL_REVIEW"}),
            forbidden_components=frozenset(),
            allowed_recipients=frozenset({"INTERNAL"}),
            default_owner="store_ops",
        ),
    }
    return ActionPolicy(rules)
