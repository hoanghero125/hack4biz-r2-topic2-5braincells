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
    text_max_length: Param[int] = field(
        default_factory=lambda: Param(
            256,
            Kind.OURS,
            "The longest text the loader keeps in the data package is 156 characters; one value "
            "stays short in a response or a prompt, so a longer one is refused",
        )
    )
    integer_max_digits: Param[int] = field(
        default_factory=lambda: Param(
            15,
            Kind.OURS,
            "The largest value in the data package has 9 digits; below 10^15 every amount is "
            "exact as a JSON number in a browser, so a longer one is refused",
        )
    )
    package_file_max_bytes: Param[int] = field(
        default_factory=lambda: Param(
            67_108_864,
            Kind.OURS,
            "The largest file in the data package is 1,564,527 bytes; 64 MiB bounds the memory "
            "one file can take",
        )
    )
    business_days_max: Param[int] = field(
        default_factory=lambda: Param(
            30,
            Kind.OURS,
            "The longest SLA in the data package is 7 business days; 30 is six weeks, past any "
            "payout term, and bounds the walk over the calendar",
        )
    )
    basis_points_max: Param[int] = field(
        default_factory=lambda: Param(
            10_000,
            Kind.OURS,
            "100 percent: a rate in basis points cannot be more than the whole amount",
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
    # The order of the action queue: BRD R-26.
    queue_levels: Param[tuple[tuple[str, int], ...]] = field(
        default_factory=lambda: Param(
            (
                ("DUPLICATE_CAPTURE", 1),
                ("CANCEL_NOT_REFUNDED", 1),
                ("CHARGEBACK", 2),
                ("COD_NOT_REMITTED", 3),
                ("SETTLEMENT_LATE", 4),
                ("PROVIDER_HOLD", 4),
                ("FEE_OVERCHARGE", 4),
                ("SHIPPING_OMITTED", 4),
                ("PAYOUT_NETTING", 4),
                ("PARTIAL_PAYMENT", 5),
                ("FALSE_PAYMENT_SUCCESS", 5),
                ("CASH_DRAWER_SHORT", 5),
                ("ORDER_MAPPING_ERROR", 5),
                ("CAUSE_PENDING", 5),
                ("SHORT_CASH_DAY", 5),
                ("FEE_NOT_ACCRUED", 6),
                ("COMMISSION_NOT_ACCRUED", 6),
                ("WITHHOLDING_NOT_ACCRUED", 6),
                ("PLATFORM_SUBSIDY_MISSING", 6),
                ("STALE_FEE_SCHEDULE", 6),
                ("REFUND_NOT_SYNCED", 6),
                ("TRANSFER_UNMATCHED", 6),
                ("PERIOD_COST_ADJUSTMENT", 6),
                ("BANK_INTEREST", 6),
                ("BANK_FEE", 6),
                ("OWNER_TOPUP", 6),
                ("UNEXPLAINED", 6),
                ("IN_TRANSIT", 7),
            ),
            Kind.OURS,
            "BRD R-26: (1) customer money, (2) losses with a clock, (3) overdue COD, "
            "(4) money at risk with a provider, (5) money owed by a customer or missing, "
            "(6) book corrections, (7) in transit. Placed by reason where R-26 names no level: "
            "a mis-linked pair before its answer at 5 as after it, the answer being what releases "
            "that money; a cause-pending order at 5, money not explained; a short cash day with "
            "no order at 5, as the cash-drawer shortage; an unapplied transfer, a refund not "
            "synced and every other merchant-level record at 6, records to book or explain",
        )
    )
    queue_priority_by_level: Param[tuple[tuple[int, str], ...]] = field(
        default_factory=lambda: Param(
            (
                (1, "HIGH"),
                (2, "HIGH"),
                (3, "MEDIUM"),
                (4, "MEDIUM"),
                (5, "MEDIUM"),
                (6, "LOW"),
                (7, "LOW"),
            ),
            Kind.OURS,
            "BRD R-26 levels to the contract's three priorities: levels 1 and 2 lose money when "
            "late by a clock; 3 to 5 are money at risk; 6 and 7 are the books and money on its way",
        )
    )


DEFAULT_PARAMS = RuleParams()
