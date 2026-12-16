"""Rule parameters: every binding or chosen value, with its kind and source, in one place.

The SLA and the cut-off hour are not here: they come from the contract row.
"""

from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum


class Kind(StrEnum):
    BINDING = "Binding"
    OURS = "Ours"


@dataclass(frozen=True, slots=True)
class Param[T]:
    value: T
    kind: Kind
    source: str


OMS_LINKED_ORDER = "OMS_LINKED_ORDER"
"""Placement of a mis-linked payment's exposure: on the order the OMS link names."""


LARGEST_PAYABLE_THEN_LARGEST_ORDER_ID = "LARGEST_PAYABLE_THEN_LARGEST_ORDER_ID"
"""Placement of a cash day's shortage: on the cash order with the largest customer payable."""


@dataclass(frozen=True, slots=True)
class RuleParams:
    cutoff_date: Param[date] = field(
        default_factory=lambda: Param(date(2026, 12, 2), Kind.BINDING, "Appendix A")
    )
    holidays: Param[frozenset[date]] = field(
        default_factory=lambda: Param(frozenset({date(2026, 9, 2)}), Kind.BINDING, "Appendix A")
    )
    grace_business_days: Param[int] = field(
        default_factory=lambda: Param(1, Kind.BINDING, "Appendix A")
    )
    rounding: Param[str] = field(
        default_factory=lambda: Param("half up to whole VND", Kind.BINDING, "Case and data package")
    )
    card_rail_fallback: Param[str] = field(
        default_factory=lambda: Param(
            "domestic rail, labelled an assumption", Kind.BINDING, "Appendix A"
        )
    )
    primary_precedence: Param[tuple[str, ...]] = field(
        default_factory=lambda: Param(
            (
                "ORDER_MAPPING_ERROR",
                "DUPLICATE_CAPTURE",
                "CANCEL_NOT_REFUNDED",
                "FALSE_PAYMENT_SUCCESS",
                "CHARGEBACK",
                "REFUND_NOT_SYNCED",
                "PAYOUT_NETTING",
                "SHIPPING_OMITTED",
                "FEE_OVERCHARGE",
                "PROVIDER_HOLD",
                "PARTIAL_PAYMENT",
                "TRANSFER_UNMATCHED",
                "COD_NOT_REMITTED",
                "SETTLEMENT_LATE",
                "CASH_DRAWER_SHORT",
                "STALE_FEE_SCHEDULE",
                "FEE_NOT_ACCRUED",
                "COMMISSION_NOT_ACCRUED",
                "WITHHOLDING_NOT_ACCRUED",
                "PLATFORM_SUBSIDY_MISSING",
                "IN_TRANSIT",
            ),
            Kind.OURS,
            "Design 3.6 and the dataset study: a conflict a person must settle first, then "
            "findings that move money, then a book gap, then a delay; every catalogue code is "
            "listed",
        )
    )
    amount_tolerance_vnd: Param[int] = field(
        default_factory=lambda: Param(
            0, Kind.OURS, "Design 3.2: amounts are integers; a tolerance would hide a difference"
        )
    )
    mislinked_exposure_placement: Param[str] = field(
        default_factory=lambda: Param(
            OMS_LINKED_ORDER,
            Kind.OURS,
            "Design 3.5 and the dataset study: one payable, placed provisionally on the "
            "OMS-linked order",
        )
    )
    transfer_match_window_days: Param[int] = field(
        default_factory=lambda: Param(
            3,
            Kind.OURS,
            "Design 3.2: a credit dated 0 to 3 days after initiation; observed 0 to 2 days, "
            "and the measured result decides",
        )
    )
    dispute_handling_charge_vnd: Param[int] = field(
        default_factory=lambda: Param(
            100_000,
            Kind.OURS,
            "Sandbox origin: the package's worked example of a chargeback, observed on 15 of 15 "
            "debits; not a published tariff",
        )
    )
    dispute_look_back_days: Param[int] = field(
        default_factory=lambda: Param(
            120, Kind.OURS, "Design 3.2: days after the payout; observed 17 to 35 days"
        )
    )
    hold_extra_days: Param[int] = field(
        default_factory=lambda: Param(
            0, Kind.OURS, "Design 3.2: a hold is the provider's act; the case grants no extension"
        )
    )
    direct_sales_channels: Param[frozenset[str]] = field(
        default_factory=lambda: Param(
            frozenset({"WEB", "POS"}),
            Kind.OURS,
            "The merchant's own storefront and point of sale: the only channels on which it "
            "collects customer shipping itself (dataset study, SHIPPING_OMITTED); no structured "
            "field says so",
        )
    )
    cash_reporting_convention: Param[str] = field(
        default_factory=lambda: Param(
            LARGEST_PAYABLE_THEN_LARGEST_ORDER_ID,
            Kind.OURS,
            "The package's docs/reconciliation-rules.md: a day's shortage is shown on the cash "
            "order with the largest customer payable, ties to the largest order id. Ours: the "
            "carrying order is chosen among the day's cash orders that are not cancelled or "
            "returned and have no difference of their own (entitlement minus captured cash net "
            "of completed refunds); if every such order has one, among all of them, and that "
            "order is also marked cause pending and sent to review; a short day with no such "
            "order is a merchant-level finding. Assumption: a completed refund on a cash payment "
            "is paid through the refund record, not from the drawer (on the package the drawer's "
            "expected cash equals the day's cash payments on 202 of 202 days), so it is counted "
            "once, as the order's own difference",
        )
    )
    second_approver_threshold_vnd: Param[int] = field(
        default_factory=lambda: Param(
            1_000_000,
            Kind.BINDING,
            "Case 6.4: a sandbox control; an action above this amount needs a second approver",
        )
    )
    refund_target_days: Param[int] = field(
        default_factory=lambda: Param(
            7,
            Kind.OURS,
            "Design 5.5: our target for refunding a cancelled order, counted in calendar days "
            "from the cancellation; our target, not a legal deadline",
        )
    )
    recheck_days_after_grace: Param[int] = field(
        default_factory=lambda: Param(
            1,
            Kind.OURS,
            "Design 5.2 and the overdue rule: the first calendar day after the last day of grace, "
            "the first day on which the cut-off date is later than the expected date plus grace",
        )
    )
    complaint_window_days: Param[int] = field(
        default_factory=lambda: Param(
            60,
            Kind.BINDING,
            "Circular 15/2024/TT-NHNN, Article 6, as design 5.5 cites it: calendar days from the "
            "completion of a transaction in which a complaint may be lodged",
        )
    )
    complaint_resolution_working_days: Param[int] = field(
        default_factory=lambda: Param(
            30,
            Kind.BINDING,
            "Circular 15/2024/TT-NHNN, Article 6, as design 5.5 cites it: working days within "
            "which a complaint must be resolved",
        )
    )
    complaint_compensation_working_days: Param[int] = field(
        default_factory=lambda: Param(
            5,
            Kind.BINDING,
            "Circular 15/2024/TT-NHNN, Article 6, as design 5.5 cites it: working days after the "
            "resolution within which any compensation is paid",
        )
    )
    escrow_methods: Param[frozenset[str]] = field(
        default_factory=lambda: Param(
            frozenset({"ESCROW"}),
            Kind.OURS,
            "Data dictionary method codes: a marketplace pays the order out of its own escrow, "
            "so a claim for money it holds goes to the marketplace",
        )
    )
    carrier_methods: Param[frozenset[str]] = field(
        default_factory=lambda: Param(
            frozenset({"COD"}),
            Kind.OURS,
            "Data dictionary method codes: the carrier collects cash on delivery and holds it "
            "until it remits",
        )
    )
    payment_provider_methods: Param[frozenset[str]] = field(
        default_factory=lambda: Param(
            frozenset({"CARD", "EWALLET", "QR_GATEWAY", "VIETQR", "TRANSFER"}),
            Kind.OURS,
            "Data dictionary method codes paid through a payment provider, the only holder to "
            "which design 5.5 ties the legal complaint clock; a method outside the three groups "
            "is not known to be a payment provider",
        )
    )
    legal_clock_citation: Param[tuple[tuple[str, str], ...]] = field(
        default_factory=lambda: Param(
            (
                ("vi", "Thông tư 15/2024/TT-NHNN, Điều 6"),
                ("en", "Circular 15/2024/TT-NHNN, Article 6"),
            ),
            Kind.BINDING,
            "Design 5.5: the citation of the legal complaint clock, as a text per language",
        )
    )
    identifier_max_length: Param[int] = field(
        default_factory=lambda: Param(
            64,
            Kind.OURS,
            "Design 5.5: an identifier or code that reaches a text is one short token; the longest "
            "identifier of the data package is far below this, so a longer one is refused",
        )
    )
    ledger_accounts: Param[tuple[tuple[str, str], ...]] = field(
        default_factory=lambda: Param(
            (
                ("cash", "111"),
                ("bank", "112"),
                ("receivable", "131"),
                ("other_receivable", "138"),
                ("output_vat", "3331"),
                ("unclassified_excess", "3387"),
                ("revenue", "511"),
                ("payment_fee", "642"),
                ("commission", "6422"),
                ("withholding", "811"),
            ),
            Kind.OURS,
            "The package's chart of accounts and the columns of the sub-ledger in the data "
            "dictionary: (name, account code) pairs; no account is checked against a scope's chart",
        )
    )


DEFAULT_PARAMS = RuleParams()
