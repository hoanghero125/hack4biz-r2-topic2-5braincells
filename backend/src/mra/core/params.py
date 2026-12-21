"""Rule parameters: every binding or chosen value, with its kind and source, in one place.

The SLA and the cut-off hour are not here: they come from the contract row.
"""

from dataclasses import dataclass, field, fields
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
    # --- Analyze measures (architecture section 6; BRD R-23 to R-25) ---
    measure_min_sample_orders: Param[int] = field(
        default_factory=lambda: Param(
            5,
            Kind.OURS,
            "Architecture 3.2 and 6, BRD R-25: every rate is shown with its counts, and a rate "
            "whose sample holds fewer than 5 orders is marked low volume: settled orders for a "
            "fee rate, due orders for a match rate, paid orders plus orders unpaid past grace "
            "for the on-time rate. A channel or provider with fewer than 5 settled orders is "
            "marked low volume and not used to recommend",
        )
    )
    ageing_bucket_upper_days: Param[tuple[int, ...]] = field(
        default_factory=lambda: Param(
            (30, 60, 90),
            Kind.OURS,
            "Architecture 3.2 and 6, dataset study F.1: buckets 0 to 30, 31 to 60, 61 to 90 and "
            "over 90 days, applied to money owed and to money held for customers apart",
        )
    )
    ageing_anchors: Param[tuple[tuple[str, str], ...]] = field(
        default_factory=lambda: Param(
            (
                ("COD_NOT_REMITTED", "EXPECTED_PAYOUT_DATE"),
                ("SETTLEMENT_LATE", "EXPECTED_PAYOUT_DATE"),
                ("PROVIDER_HOLD", "EXPECTED_PAYOUT_DATE"),
                ("FEE_OVERCHARGE", "PAYOUT_DATE"),
                ("SHIPPING_OMITTED", "PAYOUT_DATE"),
                ("PAYOUT_NETTING", "PAYOUT_DATE"),
                ("DUPLICATE_CAPTURE", "PAYOUT_DATE"),
                ("CHARGEBACK", "DEBIT_DATE"),
                ("CANCEL_NOT_REFUNDED", "CANCELLATION"),
                ("PARTIAL_PAYMENT", "PAYMENT_DATE"),
                ("FALSE_PAYMENT_SUCCESS", "ORDER_DATE"),
                ("CASH_DRAWER_SHORT", "COUNTED_DAY"),
                ("ORDER_MAPPING_ERROR", "LINKED_PAYMENT_DATE"),
            ),
            Kind.OURS,
            "BRD R-24 and the dataset study F.1: the date from which an open difference is aged, "
            "by its primary cause, as a local calendar date; a hold from its projected expected "
            "payout date; a duplicate capture from its latest payout, the one that created the "
            "excess; a mis-linked pair from the earliest completion date (else initiation date) "
            "of its conflicting payments",
        )
    )
    ageing_fallback_anchor: Param[str] = field(
        default_factory=lambda: Param(
            "ORDER_DATE",
            Kind.OURS,
            "A difference whose primary cause has no anchor in R-24 (a book code, or no cause), "
            "or whose anchor date is absent, is aged from the order date, the earliest date it "
            "can have arisen",
        )
    )


DEFAULT_PARAMS = RuleParams()


def _text(value: object) -> str:
    if isinstance(value, frozenset):
        return ", ".join(sorted(str(item) for item in value))
    return str(value)


def parameter_rows(
    p: "RuleParams | RecommendParams | CreditParams",
) -> tuple[tuple[str, str, Kind, str], ...]:
    """Every parameter as (key, value text, kind, source), in field order."""
    rows: list[tuple[str, str, Kind, str]] = []
    for item in fields(p):
        param: Param[object] = getattr(p, item.name)
        rows.append((item.name, _text(param.value), param.kind, param.source))
    return tuple(rows)


# --- The agent and the checker (design 4.1, 4.7, agent-contracts 1, 2) ---


@dataclass(frozen=True, slots=True)
class AgentParams:
    """Limits of the investigating agent and the phrase lists of the checker. A separate class so
    `RuleParams`, and with it the id of a rule run, stay as they are. Integers and strings only."""

    max_model_turns: Param[int] = field(
        default_factory=lambda: Param(8, Kind.OURS, "agent-contracts 2")
    )
    max_tool_calls: Param[int] = field(
        default_factory=lambda: Param(12, Kind.OURS, "agent-contracts 2")
    )
    investigation_seconds: Param[int] = field(
        default_factory=lambda: Param(
            300,
            Kind.OURS,
            "agent-contracts 2: the wall clock of one investigation; design 4.8 says so",
        )
    )
    request_timeout_seconds: Param[int] = field(
        default_factory=lambda: Param(180, Kind.OURS, "agent-contracts 1 and design 4.8")
    )
    max_tokens_per_request: Param[int] = field(
        default_factory=lambda: Param(
            16_000,
            Kind.OURS,
            "agent-contracts 1 and design 4.1; doubled once after a truncation (agent-contracts 2)",
        )
    )
    max_output_tokens_per_investigation: Param[int] = field(
        default_factory=lambda: Param(
            48_000,
            Kind.OURS,
            "The truncated attempt plus one retry at twice the limit (16,000 + 32,000): usage is "
            "summed over every turn, the truncated one included, so a smaller ceiling would throw "
            "away a retry that answered; about sixteen times the 3,000 output tokens a case is "
            "estimated to need (design 4.5), so it stops only a run that does not end; at USD 20 "
            "per million output tokens on claude-opus-5-5 (design 4.5) it caps one run's output "
            "at USD 0.96",
        )
    )
    investigation_id_hex_length: Param[int] = field(
        default_factory=lambda: Param(
            16,
            Kind.OURS,
            "Hex characters of SHA-256 kept in an investigation id: 64 bits, so two different "
            "inputs of one data set share an id with odds far below one in a billion for the few "
            "thousand cases a run holds; short enough to read in a log",
        )
    )
    prompt_version_hex_length: Param[int] = field(
        default_factory=lambda: Param(
            12,
            Kind.OURS,
            'agent-contracts 5: "the first twelve characters of the SHA-256"',
        )
    )
    result_record_limit: Param[int] = field(
        default_factory=lambda: Param(
            20,
            Kind.OURS,
            "agent-contracts 2 (a search); applied also to unlinked bank lines and to the orders "
            "listed for a cash day, the other two tools whose result grows with the data",
        )
    )
    agent_text_max_length: Param[int] = field(
        default_factory=lambda: Param(
            4_000,
            Kind.OURS,
            "Characters per language in one text. agent-contracts 4: an explanation is two or "
            "three sentences and a draft one letter; the longest stand-in text is far below "
            "this; caps a hostile or runaway answer",
        )
    )
    list_max_items: Param[int] = field(
        default_factory=lambda: Param(
            64,
            Kind.OURS,
            "Items per list in a result (hypotheses, evidence references, components, additional "
            "causes): a hypothesis list is the cause and its near-misses (at most four), there "
            "are ten components, and one dossier holds far fewer records",
        )
    )
    effort: Param[str] = field(
        default_factory=lambda: Param("medium", Kind.OURS, "design 4.1 and agent-contracts 1")
    )
    # fmt: off
    loss_words: Param[tuple[str, ...]] = field(
        default_factory=lambda: Param(
            (
                "loss", "losses", "lost", "lose", "losing", "overdue", "past due", "unpaid",
                "never paid", "missing money", "write off", "written off",
                "bad debt", "chase", "chasing", "file a claim", "make a claim",
                "mat tien", "bi mat", "da mat", "mat mat", "that thoat", "thua lo", "khoan lo",
                "bi lo", "qua han", "tre han", "no xau", "khong thu duoc", "khong thu hoi",
                "doi tien", "doi no", "khieu nai", "truy thu", "xoa no",
            ),  # fmt: skip
            Kind.OURS,
            "design 4.7 C11 and the product limit never to present money still inside its "
            "settlement window as a loss: words for loss, lateness and chasing, stored folded "
            "(no diacritics, lower case) and matched as whole phrases on folded text of both "
            "languages",
        )
    )
    collect_words: Param[tuple[str, ...]] = field(
        default_factory=lambda: Param(
            (
                "collect from the customer", "collect from customer", "collect from the buyer",
                "ask the customer to pay", "ask the buyer to pay", "pay again",
                "charge the customer", "charge the buyer", "contact the customer",
                "contact the buyer", "request payment from the customer",
                "request payment from the buyer", "thu tien khach", "thu tien cua khach",
                "thu tien tu khach", "thu lai tu khach", "yeu cau khach thanh toan",
                "de nghi khach thanh toan", "chuyen khoan lai", "thanh toan lai",
                "lien he khach", "doi khach", "nhac khach",
            ),  # fmt: skip
            Kind.OURS,
            "design 4.7 C11 and C6: words for taking money from the customer, for orders where "
            "contact is forbidden; stored and matched as loss_words",
        )
    )
    provision_words: Param[tuple[str, ...]] = field(
        default_factory=lambda: Param(
            (
                "provision", "provisions", "provisioning", "make a provision",
                "set aside a provision", "du phong", "lap du phong", "trich lap",
                "trich lap du phong",
            ),  # fmt: skip
            Kind.OURS,
            "BRD 6.2, last row: the package's chart of accounts has no provision account, so the "
            "product proposes no provision; design 4.7 C11: a promise of one in free text is "
            "replaced on every order; stored and matched as loss_words",
        )
    )
    # fmt: on
    contact_patterns: Param[tuple[str, ...]] = field(
        default_factory=lambda: Param(
            (  # applied to folded text with references removed
                r"(?<![^\s@])[^\s@]+@[^\s@]+\.[^\s@]+",  # an e-mail address
                r"(?<![\w.])@[a-z0-9_]{2,}",  # an @handle
                r"(?<![a-z0-9+.-])[a-z][a-z0-9+.-]*://",  # a web address with a scheme
                r"\bwww\.",  # a web address without one
                r"<\s*/?\s*[a-z!?]",  # a markup tag
                r"^\s*(?:[=+@]|-(?=\S))",  # a spreadsheet formula
                # a host name
                r"(?<![a-z0-9.-])[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}(?![a-z0-9-])",
                r"(?<![:\w])//\S",  # a protocol-relative link
                r"\bjavascript:",  # a script link
                r"\bdata:",  # a data link
                r"\bvbscript:",  # a script link
                r"\]\s*\(",  # a markdown link
            ),
            Kind.OURS,
            "design 4.7 C8: the only personal or outside values a model can still write once "
            "digits are stopped by C3; also markup and spreadsheet formulas, which no text of "
            "ours needs; a dotted host name (labels of letters, digits or hyphens, the last of "
            "two or more letters, then any character that cannot continue a label, punctuation "
            "included, or the end) is a link without a scheme, a protocol-relative // and the "
            "three script schemes are links that run or load without a scheme the first pattern "
            "would see; a closing square bracket followed by an opening round one is a markdown "
            "link, whose target a renderer opens whatever it holds, and no text of ours writes "
            "one; a list dash followed by a space is not a formula; a match may start only where "
            "a run of characters begins, so the cost of a long text is linear; the host name "
            "pattern also fires on an abbreviation written with a dot and no space after it "
            "(TP.HCM), followed by punctuation or not, an accepted false positive",
        )
    )
    typographic_marks: Param[tuple[str, ...]] = field(
        default_factory=lambda: Param(
            ("–", "—", "‘", "’", "“", "”", "…"),
            Kind.OURS,
            "design 4.7 C8: the marks a message in either language uses beyond ASCII and the "
            "Latin letters (the en and em dashes, the four curly quotes and the ellipsis); any "
            "other character outside the letters, digits, punctuation and spaces a message "
            "needs fires C8",
        )
    )
    model_prices: Param[tuple[tuple[str, int, int, int], ...]] = field(
        default_factory=lambda: Param(
            (
                ("claude-haiku-5-5", 10, 50, 1),
                ("claude-sonnet-5-5", 200, 1000, 10),
                ("claude-opus-5-5", 400, 2000, 20),
            ),
            Kind.OURS,
            "docs/research/10-model-cost.md, prices per million tokens, written in whole US "
            "cents so that no float is stored: (model, input, output, cache read); a cache write "
            "is priced at the input price, and cache_write_bps says what that leaves out",
        )
    )
    cache_write_bps: Param[int] = field(
        default_factory=lambda: Param(
            12_500,
            Kind.OURS,
            "The vendor's price list, read on 22 December 2026: writing a five-minute cache costs "
            "1.25 times the input price. Stored costs price a write as input; the evaluation "
            "report states the difference, so the stored runs stay as they were recorded",
        )
    )
    latin_letter_blocks: Param[tuple[tuple[int, int], ...]] = field(
        default_factory=lambda: Param(
            ((0x00C0, 0x024F), (0x1E00, 0x1EFF)),
            Kind.BINDING,
            "Unicode: the letters of Latin-1 Supplement from U+00C0, Latin Extended-A, Latin "
            "Extended-B and Latin Extended Additional, as (first, last) code points; the only "
            "blocks a non-ASCII letter of a message may come from",
        )
    )
    printable_ascii: Param[tuple[int, int]] = field(
        default_factory=lambda: Param(
            (0x20, 0x7E),
            Kind.BINDING,
            "ASCII printable characters, from the space (0x20) to the tilde (0x7E), as (first, "
            "last) code points",
        )
    )
    tokens_per_price_unit: Param[int] = field(
        default_factory=lambda: Param(
            1_000_000,
            Kind.OURS,
            "docs/research/10-model-cost.md prices per million tokens; the unit the cost note "
            "chose",
        )
    )
    cents_per_dollar: Param[int] = field(
        default_factory=lambda: Param(
            100,
            Kind.OURS,
            "The prices are whole US cents (model_prices); a cost in dollars divides by this; "
            "the unit the cost note chose",
        )
    )
    run_budget_cents: Param[int] = field(
        default_factory=lambda: Param(
            1_500,
            Kind.OURS,
            "Hard cap of one `mra agent run`, in whole US cents. Design 4.5 estimates a routed "
            "pass of the 367 exceptions at USD 8.01 and of 467 cases at USD 10.19; the first real "
            "call cost 21% above the per-case estimate on the upper tier with a cold cache (USD "
            "0.1083 against 0.0898), so USD 15 covers one routed pass of the exceptions with "
            "room; a larger run is a deliberate change of this value",
        )
    )
    case_cost_reserve_cents: Param[int] = field(
        default_factory=lambda: Param(
            150,
            Kind.OURS,
            "Set aside per case that may call before it starts: the upper tier's output ceiling "
            "of 48,000 tokens at USD 20 per million is USD 0.96, plus up to eight requests that "
            "write and read a prefix of about 10,000 tokens (USD 0.34), plus a routine run under "
            "USD 0.05; rounded up",
        )
    )
    run_pool_default: Param[int] = field(
        default_factory=lambda: Param(4, Kind.OURS, "Design 4.5: a pool of four conversations")
    )
    run_pool_max: Param[int] = field(
        default_factory=lambda: Param(
            8,
            Kind.OURS,
            "Design 4.5's time table goes to eight at a time; the account's rate limits are not "
            "known",
        )
    )
    stop_after_failed_cases: Param[int] = field(
        default_factory=lambda: Param(
            3,
            Kind.OURS,
            "An authentication error, an exhausted rate limit or an outage fails every later "
            "case at no token cost; three in a row stops the run so the next run resumes them",
        )
    )
    eval_interval_z_hundredths: Param[int] = field(
        default_factory=lambda: Param(
            196,
            Kind.OURS,
            "Design 4.10: the headline agreement carries a 95% interval. The two-sided 95% point "
            "of the normal distribution is 1.96, written in hundredths so that no float is "
            "stored; the Wilson interval is computed from it in exact arithmetic",
        )
    )
    eval_indicative_below_cases: Param[int] = field(
        default_factory=lambda: Param(
            30,
            Kind.OURS,
            "Design 4.10: per-cause figures rest on 15 to 30 cases and are indicative; the "
            "evaluation report marks a group of fewer than this many cases as indicative (a "
            "group below the measures' minimum sample, measure_min_sample_orders, is marked low "
            "volume)",
        )
    )


DEFAULT_AGENT_PARAMS = AgentParams()

MICROCENTS_PER_CENT = 1_000_000
"""A micro-cent is a millionth of a US cent, the unit stored investigation costs are kept in
(design 4.5)."""


# --- The channel recommendation (architecture 7) ---


@dataclass(frozen=True, slots=True)
class RecommendParams:
    """Thresholds and rule choices of the rules-only channel recommendation. A class of its own,
    beside `RuleParams` and `AgentParams`, so that `RuleParams`, and with it the id of a rule run,
    stay as they are. Integers and strings only; a rule or a verdict kind is named by its code."""

    comparable_rail_groups: Param[tuple[tuple[str, tuple[str, ...]], ...]] = field(
        default_factory=lambda: Param(
            (
                ("COD_CARRIER", ("COD",)),
                ("QR_AND_TRANSFER", ("QR_GATEWAY", "TRANSFER", "VIETQR")),
                ("EWALLET", ("EWALLET",)),
                ("CARD", ("CARD",)),
            ),
            Kind.OURS,
            "Architecture 7.1 item 2: rails of the same kind, keyed by the data dictionary's "
            "method code; cash and marketplace escrow are in no group: cash has no rail, and a "
            "marketplace's escrow is the marketplace",
        )
    )
    prepaid_methods: Param[tuple[str, ...]] = field(
        default_factory=lambda: Param(
            ("CARD", "EWALLET", "QR_GATEWAY", "TRANSFER", "VIETQR"),
            Kind.OURS,
            "Architecture 7.1 (the cash-on-delivery paragraph): "
            "the methods a buyer pays before delivery; "
            "every method of the data dictionary that is not cash, cash on delivery or escrow",
        )
    )
    provider_attributable_causes: Param[tuple[str, ...]] = field(
        default_factory=lambda: Param(
            (
                "SETTLEMENT_LATE",
                "COD_NOT_REMITTED",
                "PROVIDER_HOLD",
                "FEE_OVERCHARGE",
                "SHIPPING_OMITTED",
                "PAYOUT_NETTING",
                "CHARGEBACK",
            ),
            Kind.OURS,
            "Architecture 7.1 item 1: the causes a provider or carrier is answerable for; an "
            "order is counted once, on its primary cause",
        )
    )
    change_saving_min_bps: Param[int] = field(
        default_factory=lambda: Param(
            50,
            Kind.OURS,
            "Architecture 7.1 (rule CHANGE_PROVIDER_CHEAPER_RAIL): "
            "half a percent of the money moved, the point "
            "where asking buyers to pay another way is worth it. On the organisers' data every "
            "positive saving between comparable rails is 30 bps (MoMo to ZaloPay) or 88 bps "
            "(VNPAY to VietQR or transfer), because the sandbox contracts are the same for every "
            "merchant; any value from 30 to 87 gives the same result",
        )
    )
    fewer_exceptions_min_orders: Param[int] = field(
        default_factory=lambda: Param(
            2,
            Kind.OURS,
            "Architecture 7.1 (rule CHANGE_PROVIDER_FEWER_EXCEPTIONS): "
            "provider-attributable orders of one provider "
            "on one channel; one exception is an incident its finding handles, two are a pattern "
            "a change of provider can remove",
        )
    )
    keep_on_time_min_bps: Param[int] = field(
        default_factory=lambda: Param(
            9500,
            Kind.OURS,
            "Architecture 7.1 (rule KEEP_SOUND): "
            "19 payouts of 20 on time, so that a channel paid late "
            "without an attributable cause is not called sound",
        )
    )
    drop_share_max_bps: Param[int] = field(
        default_factory=lambda: Param(
            1500,
            Kind.OURS,
            "Architecture 7.1 (rule DROP_SMALL_AND_COSTLY): "
            "a small share of the merchant's gross sales, under about "
            "one seventh. Gross sales cover cash orders and are taken before deductions, so a "
            "costly channel is not counted twice",
        )
    )
    drop_deduction_min_bps: Param[int] = field(
        default_factory=lambda: Param(
            2500,
            Kind.OURS,
            "Architecture 7.1 (rule DROP_SMALL_AND_COSTLY): "
            "a quarter of the channel's gross taken by deductions; on "
            "the organisers' data only food-delivery channels exceed it",
        )
    )
    drop_money_not_right_min_bps: Param[int] = field(
        default_factory=lambda: Param(
            2000,
            Kind.OURS,
            "Architecture 7.1 (rule DROP_SMALL_AND_COSTLY): "
            "strictly more than one due order in five with money not "
            "right. A channel the rules recommend on has at least 5 settled orders and so at "
            "least 5 due orders, so one bad order alone (at most 2,000 bps) never reaches it",
        )
    )
    cod_share_min_bps: Param[int] = field(
        default_factory=lambda: Param(
            2000,
            Kind.OURS,
            "Architecture 7.1 (the cash-on-delivery paragraph): a large COD share, a fifth of the "
            "channel's gross sales. The COD rules also need the channel's carriers together to "
            "have at least `measure_min_sample_orders` COD orders whose payout is known: paid, "
            "or unpaid past the grace period (architecture 7.1, the cash-on-delivery "
            "paragraph)",
        )
    )
    cod_late_min_orders: Param[int] = field(
        default_factory=lambda: Param(
            1,
            Kind.OURS,
            "Case Appendix C: a carrier is not a licensed payment intermediary and overdue COD "
            "deserves early warning; one COD order paid late or unpaid past grace is enough "
            "where COD is material",
        )
    )
    cod_alternative_choice: Param[str] = field(
        default_factory=lambda: Param(
            "LOWEST_COST_THEN_RECORD_THEN_SLA",
            Kind.OURS,
            "Architecture 7.1 (the cash-on-delivery paragraph): "
            "the prepaid provider the channel already "
            "uses that costs least on the priced COD orders, then the better record (lower "
            "not-right rate), then the shorter payout term, then the code. The COD fee avoided "
            "is the carrier's contract fee per order; delivery cost is unchanged",
        )
    )
    reference_causes: Param[tuple[str, ...]] = field(
        default_factory=lambda: Param(
            ("TRANSFER_UNMATCHED", "PARTIAL_PAYMENT"),
            Kind.OURS,
            "Architecture 7.1 (rule ADD_ORDER_REFERENCE_QR); case Appendix C: "
            "a dynamic QR per order reconciles on "
            "arrival, which removes the unapplied transfer and the part payment",
        )
    )
    reference_min_orders: Param[int] = field(
        default_factory=lambda: Param(
            2,
            Kind.OURS,
            "Architecture 7.1 (rule ADD_ORDER_REFERENCE_QR): "
            "orders on the channel in the period; one is an incident, "
            "two are a pattern a change of process removes",
        )
    )
    add_account_min_vnd: Param[int] = field(
        default_factory=lambda: Param(
            1,
            Kind.OURS,
            "Case Appendix C: owner top-ups and credits of unclear origin are signals; a "
            "separate business account is useful advice. Bank interest is excluded: every "
            "account earns it",
        )
    )
    add_method_orders: Param[tuple[tuple[str, tuple[str, ...]], ...]] = field(
        default_factory=lambda: Param(
            (
                ("PREPAID_AT_CHECKOUT", ("COD",)),
                ("DYNAMIC_QR_PER_ORDER", ("TRANSFER", "VIETQR")),
            ),
            Kind.OURS,
            "Architecture 7.2: which of the channel's orders an added method would take",
        )
    )
    verdict_rule_precedence: Param[tuple[str, ...]] = field(
        default_factory=lambda: Param(
            (
                "NOT_ENOUGH_DATA_LOW_VOLUME",
                "DROP_SMALL_AND_COSTLY",
                "CHANGE_PROVIDER_COD_TO_PREPAID",
                "ADD_PREPAID_AT_CHECKOUT",
                "CHANGE_PROVIDER_FEWER_EXCEPTIONS",
                "ADD_ORDER_REFERENCE_QR",
                "CHANGE_PROVIDER_CHEAPER_RAIL",
                "KEEP_SOUND",
                "KEEP_NO_SUPPORTED_ALTERNATIVE",
            ),
            Kind.OURS,
            "Architecture 7.1 item 4 (precedence): no evidence first; leaving a channel makes "
            "other moves moot; then money at risk before cost, weakest protection first (COD "
            "held by a carrier, then money a provider holds or took, then money already in the "
            "account but unapplied or short), then cost; keep last",
        )
    )
    verdict_tie_break: Param[str] = field(
        default_factory=lambda: Param(
            "STAKE_THEN_RECORD_THEN_SLA_THEN_CODES",
            Kind.OURS,
            "Architecture 7.1 item 4: "
            "within one rule the larger money at stake, then the alternative's "
            "lower not-right rate, then the shorter payout term; codes only as a last resort",
        )
    )
    vpbank_block_verdicts: Param[tuple[str, ...]] = field(
        default_factory=lambda: Param(
            ("KEEP", "CHANGE_PROVIDER", "ADD"),
            Kind.BINDING,
            "Case 6.3: the VPBank alternative is shown where a recommendation names or keeps a "
            "non-VPBank service",
        )
    )
    vpbank_period_and_date_basis: Param[str] = field(
        default_factory=lambda: Param(
            "ORDER_LOCAL_DATE_FIRST_ORDER_TO_CUTOFF",
            Kind.OURS,
            "Architecture 7.3: VPBank terms waive a fee by the month of the transactions; a "
            "transaction's month is the local date of the order, and the period runs from the "
            "merchant's first order date to the cut-off date",
        )
    )
    vpbank_monthly_fee_months: Param[str] = field(
        default_factory=lambda: Param(
            "EVERY_CALENDAR_MONTH_THE_PERIOD_TOUCHES",
            Kind.OURS,
            "Architecture 7.3: the bank charges rental and gateway fees per calendar month, so "
            "every month the period touches is charged in full. This errs against VPBank by up "
            "to one month's fee and never in its favour",
        )
    )
    vpbank_device_choice: Param[str] = field(
        default_factory=lambda: Param(
            "RANGE_OVER_DEVICES",
            Kind.OURS,
            "Architecture 7.3: the device is the merchant's choice, so the monthly fee is a "
            "range: low is the cheapest device, high the dearest",
        )
    )


DEFAULT_RECOMMEND_PARAMS = RecommendParams()


# --- Credits that no order is tied to (F06 money to order, F15 advice) ---


@dataclass(frozen=True, slots=True)
class CreditParams:
    """Thresholds of the suggestions for customer credits no order is tied to, and of the channel
    advice that follows from them. A separate class, like `AgentParams`, so `RuleParams`, and with
    it the id of a rule run and every figure that carries it, stay as they are: a suggestion is a
    record for the accountant, never an input of a computed figure."""

    credit_match_amount_tolerance_vnd: Param[int] = field(
        default_factory=lambda: Param(
            1_000,
            Kind.OURS,
            "F06 money to order: a credit may differ from what an order still owes by this much "
            "and still be suggested for it. A transfer is keyed by hand, and a thousand VND is "
            "the rounding of the last digits a customer applies; a wider gap is a different "
            "amount and is not suggested. On the organisers' package all 25 customer credits "
            "equal the pending payment exactly, so the tolerance changes no suggestion there",
        )
    )
    credit_match_window_days: Param[int] = field(
        default_factory=lambda: Param(
            7,
            Kind.OURS,
            "F06 money to order: an order is suggested for a credit booked 0 to 7 days after the "
            "order's local date. A customer who is sent a bank account pays when they next open "
            "the bank app; the 25 credits of the package arrive 0 to 2 days after initiation, "
            "so a week leaves room for late payers without listing most of a month's orders",
        )
    )
    credit_match_methods: Param[frozenset[str]] = field(
        default_factory=lambda: Param(
            frozenset({"TRANSFER", "VIETQR"}),
            Kind.OURS,
            "F06 money to order: the payment methods whose money can reach the merchant's "
            "account as a customer's own transfer: a bank transfer and a VietQR code. Wallets, "
            "cards, marketplaces and cash on delivery are paid out by the provider or the "
            "carrier, never as a customer credit",
        )
    )
    credit_match_max_suggestions: Param[int] = field(
        default_factory=lambda: Param(
            5,
            Kind.OURS,
            "F06 money to order: orders listed for one credit, best first. A list the accountant "
            "reads at a glance; the count of all candidates is kept beside it",
        )
    )
    bank_deposit_account_code: Param[str] = field(
        default_factory=lambda: Param(
            "112",
            Kind.BINDING,
            "reference/chart_of_accounts.csv: 112 is Tiền gửi ngân hàng, the account a bank "
            "receipt is booked to; F06 books-paid check",
        )
    )
    untied_credits_min_count: Param[int] = field(
        default_factory=lambda: Param(
            3,
            Kind.OURS,
            "F15 (rule ADD_PER_ORDER_QR_FOR_UNTIED_CREDITS): customer credits in the period that "
            "no order is tied to. The channel rule treats two as a pattern; this rule speaks for "
            "the whole merchant and a credit can stay untied for a harmless reason (a customer "
            "who paid twice, a transfer that belongs to no sale), so three. On the organisers' "
            "package every customer credit is tied, so the rule holds for no merchant there",
        )
    )


DEFAULT_CREDIT_PARAMS = CreditParams()


WALLET_METHODS: Param[frozenset[str]] = Param(
    frozenset({"EWALLET"}),
    Kind.OURS,
    "Data dictionary method codes of an e-wallet: a payment provider whose method is in this "
    "group is shown as a wallet, the rest of the payment providers as a gateway. It only names "
    "the holder on the receivables screen and changes no figure, so it is not a rule parameter "
    "and does not enter the run identity",
)


TRANSFER_METHODS: Param[frozenset[str]] = Param(
    frozenset({"TRANSFER"}),
    Kind.OURS,
    "Data dictionary method code of a bank transfer: the customer pays into the merchant's own "
    "account, so money not received on such an order is a transfer not made in full, not money "
    "held by an intermediary. It only names the holder on the receivables screen and changes no "
    "figure, so it is not a rule parameter and does not enter the run identity",
)


# --- Following a case until it is closed (feature list F20) ---


@dataclass(frozen=True, slots=True)
class CaseParams:
    """How a case closes after its proposal is sent. A class of its own, beside `RuleParams`, so
    that `RuleParams`, and with it the id of a rule run, stay as they are."""

    reversal_causes: Param[frozenset[str]] = field(
        default_factory=lambda: Param(
            frozenset(
                {"DUPLICATE_CAPTURE", "CANCEL_NOT_REFUNDED", "CHARGEBACK", "REFUND_NOT_SYNCED"}
            ),
            Kind.OURS,
            "Case pain #5 (reversals: cancellations, returns, refunds and chargebacks) and the "
            "team's feature list F20: a case with one of these causes, or with a refund or a "
            "chargeback dispute among its components, closes only when its four legs are done "
            "or marked not applicable",
        )
    )
    reversal_legs: Param[tuple[str, ...]] = field(
        default_factory=lambda: Param(
            ("CUSTOMER_REFUND", "FEES", "BOOKS", "CHARGEBACK"),
            Kind.OURS,
            "Feature list F20: the customer refunded exactly once, the fees and deductions "
            "returned, the books corrected, the chargeback answered",
        )
    )
    merchant_id_max_length: Param[int] = field(
        default_factory=lambda: Param(
            48,
            Kind.OURS,
            "The demo user id is its longest prefix, `DEMO-ACCOUNTANT-` (16 characters), and the "
            "merchant id; it must fit the 64 characters of the sign-in field, so a longer "
            "merchant id is refused by the loader. Held here, not in `RuleParams`, so that the "
            "id of a rule run stays as it is",
        )
    )
    dispute_document_working_days: Param[int] = field(
        default_factory=lambda: Param(
            5,
            Kind.OURS,
            "An estimate, not a deadline: the shorter of two published card acceptance terms, "
            "counted there from the bank's request (Vietbank, applied from 15 January 2026, "
            "clause 3.3: 5 working days; Techcombank Smart POS, MB20-QT.CARD/09, clause 6.2: 7). "
            "The data holds no request date, so it is counted from the day of the debit; the "
            "merchant's own contract with its bank decides",
        )
    )
    claim_credit_match: Param[str] = field(
        default_factory=lambda: Param(
            "exactly one credit from the claim's recipient for exactly the claimed amount, "
            "booked on or after the day the claim was sent, that the run does not already explain",
            Kind.OURS,
            "Feature list F20 and F06: only a bank credit proves money arrived, matched on "
            "structured fields (amount, booking date, counterparty provider), never on the "
            "description; two credits that fit go to a person",
        )
    )


DEFAULT_CASE_PARAMS = CaseParams()


# --- What the case file says beside the run ---


@dataclass(frozen=True, slots=True)
class CaseFileParams:
    """What the case file shows of an AI answer beside the rules' own result. A class of its own,
    beside `RuleParams`, so that `RuleParams`, and with it the id of a rule run, stay as they
    are."""

    date_question_causes: Param[frozenset[str]] = field(
        default_factory=lambda: Param(
            frozenset({"SETTLEMENT_LATE", "PROVIDER_HOLD"}),
            Kind.OURS,
            "Most stored questions of these two causes ask whether the payout date has passed. "
            "The case file already answers that from the contract row and the data's cut-off "
            "date, so asking a person again would hold up a claim for nothing",
        )
    )
    refund_causes: Param[frozenset[str]] = field(
        default_factory=lambda: Param(
            frozenset({"DUPLICATE_CAPTURE", "CANCEL_NOT_REFUNDED"}),
            Kind.OURS,
            "The two causes where money goes back to the customer. The customer is owed what they "
            "paid, not the net that reached the merchant, and an AI sentence may name the net, "
            "so the rules' refund is stated beside it",
        )
    )
    letter_closings_vi: Param[tuple[str, ...]] = field(
        default_factory=lambda: Param(
            (
                "Nội dung này chờ người có thẩm quyền duyệt.",
                "Nội dung này chờ người có thẩm quyền duyệt trước khi gửi.",
                "Nội dung này đang chờ người có thẩm quyền duyệt.",
                "Nội dung này đang chờ người có thẩm quyền duyệt trước khi gửi.",
                "Nội dung chờ người có thẩm quyền duyệt.",
                "Thư này đang chờ người có thẩm quyền duyệt trước khi gửi.",
            ),
            Kind.OURS,
            "The sentences the stored drafts close with. They are true until the proposal is "
            "approved and false in the letter that is sent, so they are taken off then; a draft "
            "that says it in other words gives way to the rules' letter",
        )
    )
    letter_closings_en: Param[tuple[str, ...]] = field(
        default_factory=lambda: Param(
            (
                "This message waits for a person's approval.",
                "This message waits for a person's approval before it is sent.",
                "This message is waiting for approval by an authorised person.",
                "This message is waiting for approval from an authorised person.",
                "This message is waiting for an authorised person's approval before it is sent.",
                "This message waits for approval by an authorised person before it is sent.",
            ),
            Kind.OURS,
            "The English of the same sentences",
        )
    )


DEFAULT_CASE_FILE_PARAMS = CaseFileParams()


# --- The control test of the investigating agent (design 4.10) ---


@dataclass(frozen=True, slots=True)
class ControlParams:
    """How many orders the control test asks the agent about. A class of its own: it describes a
    test of the agent and changes nothing the product shows."""

    repeats: Param[int] = field(
        default_factory=lambda: Param(3, Kind.OURS, "Design 4.10: three runs on a subset")
    )
    cases_per_cause: Param[int] = field(
        default_factory=lambda: Param(
            3, Kind.OURS, "Three of each of the twenty causes: sixty exceptions asked three times"
        )
    )
    lookalikes: Param[tuple[tuple[str, int], ...]] = field(
        default_factory=lambda: Param(
            (
                ("an order reference written with stray spaces", 12),
                ("delivered after the promised time, with no penalty due", 22),
                ("a platform subsidy, booked correctly", 22),
                ("a card payment whose rail is assumed", 15),
                ("cash on delivery, remitted", 15),
                ("a bank transfer, received", 14),
            ),
            Kind.OURS,
            "The clean orders that look most like an exception, 100 in all, each group with how "
            "many are taken. A group is filled before the next one, and an order is taken once",
        )
    )


DEFAULT_CONTROL_PARAMS = ControlParams()
