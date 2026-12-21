"""The evaluation report of the investigating agent, from the stored runs (design 4.10).

Pure functions: `compute` takes what the store holds (`EvalInput`) and the core's view of every
exception order, and returns the report as tables of integer counts; `render_markdown` and
`render_json` write the same tables as two byte-stable texts. Nothing here reads a file, calls a
model or holds an order id in an output: the order and merchant ids of the input are used to join
a stored case with the core's finding and are never written. Every table states the total its
rows add up to, and `Table` refuses to be built when they do not.

No float: rates are a count over a total with a percentage in basis points by integer arithmetic
(`ratio_bps`), the Wilson interval is computed with `decimal`, money is whole micro-cents.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, localcontext
from enum import StrEnum

from mra.agent.types import FailureClass, Tier
from mra.core.measures import ratio_bps
from mra.core.params import MICROCENTS_PER_CENT, AgentParams, RuleParams
from mra.guard.checker import Agreement, Disposition, Rule, RuleOutcome
from mra.workflow import CaseShown, InvestigationStatus, ProposalSource

MARKDOWN_NAME = "agent-eval.md"
JSON_NAME = "agent-eval.json"

BPS_PER_UNIT = 10_000
USD_DECIMALS = 6  # decimals shown for dollars: a routine run costs a few thousandths
SECOND_DECIMALS = 2  # decimals shown for seconds
MICROS_PER_SECOND = 1_000_000  # the stored times keep microseconds; only the display rounds
WILSON_PRECISION = 60  # digits of the decimal context the interval is computed in
SEPARATOR = " + "
NOT_RECORDED = "not recorded"
NO_ANSWER_PREFIX = "No answer: "
NO_ROUTINE_RUN = "No routine run"
NOT_SCORED = "Run not scored"

MEANING = (
    "This report measures the investigating agent against the rule engine, from the runs stored by"
    " `mra agent run`; no model was called to write it. A case is correct when the primary cause"
    " in the agent's answer is the one the rule engine found for the same order. That is"
    " agreement with the rule engine, not accuracy against an outside truth. Runs that failed (a"
    " timeout, a refusal, an answer that does not fit the schema) are reported apart in their own"
    " tables and are never counted as a wrong answer. Each exception order is counted once, by its"
    " latest stored case; earlier attempts are counted separately. Not in this report"
    " (architecture 4.10): the control orders and the repeated runs, which have their own report"
    " (`docs/generated/agent-controls.md`), the model comparison and the routed result, the"
    " oracle and null-agent wiring checks, the hand-verified cases, the"
    " separate metrics other than those below, and the commit in the stamp. A rate is shown as a"
    " count over"
    " a total and a percentage with two decimals. The interval is the Wilson score interval; where"
    " the rate is 100% its lower bound is the figure to read. A group of few cases is marked"
    " low volume or indicative."
)

_ANSWERED = (Agreement.AGREE, Agreement.PARTIAL, Agreement.DISAGREE, Agreement.NO_OPINION)
_ACCEPTED_WORDS: Mapping[Disposition, str] = {
    Disposition.PASS: "Accepted",
    Disposition.PASS_WITH_WARNINGS: "Accepted with warnings",
    Disposition.ROUTE_TO_PERSON: "Accepted, routed to a person",
    Disposition.REJECT: "Rejected",
    Disposition.FAILED: "Failed (no usable result)",
}


class EvalError(ValueError):
    """The stored runs cannot be reported as one consistent run."""


# --- the input ----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class RunFacts:
    """One run of a stored case: what the store keeps of the investigation and of its check."""

    source: ProposalSource
    status: InvestigationStatus
    failure_class: FailureClass | None
    tier: Tier | None
    model_asked: str | None
    model_served: str | None
    effort: str | None
    prompt_version: str | None
    input_tokens: int
    output_tokens: int
    cache_write_tokens: int
    cache_read_tokens: int
    cost_microcents: int
    duration_us: int  # microseconds, as stored
    run_key: tuple[str, str, int]  # merchant, investigation id, attempt: a stored run, once
    disposition: Disposition
    outcomes: Mapping[Rule, RuleOutcome]
    text_replaced: bool
    agreement: Agreement = Agreement.NOT_RUN  # of this run's answer alone

    @property
    def is_live(self) -> bool:
        return self.source is ProposalSource.LIVE


@dataclass(frozen=True, slots=True)
class CaseFacts:
    key: tuple[str, str]  # merchant id, order id: joins the core's view; never written out
    shown: CaseShown
    agreement: Agreement
    escalation: tuple[str, ...]  # the reasons of the second run, as stored
    runs: tuple[RunFacts, ...]  # in position order

    @property
    def live(self) -> tuple[RunFacts, ...]:
        return tuple(run for run in self.runs if run.is_live)


@dataclass(frozen=True, slots=True)
class CoreView:
    primary: str
    difference_type: str


@dataclass(frozen=True, slots=True)
class EvalInput:
    run_id: str
    exceptions: Mapping[tuple[str, str], CoreView]  # the exception orders of the rule run
    latest: Mapping[tuple[str, str], CaseFacts]  # the latest stored case of an order, this run
    earlier: Sequence[CaseFacts]  # the stored cases a later case of the same order replaced
    # every reason a case can name for its second run, in the order of the agent's declaration;
    # given by the caller, which holds the batch package this module does not import
    reasons: Sequence[str]


# --- tables -------------------------------------------------------------------------------------


class Kind(StrEnum):
    TEXT = "text"
    COUNT = "count"
    RATE = "rate"  # a Rate: count over total
    BPS = "bps"  # basis points
    MICROCENTS = "microcents"
    MICROS = "micros"  # a time, in whole microseconds, shown as seconds


@dataclass(frozen=True, slots=True)
class Rate:
    numerator: int
    denominator: int

    @property
    def bps(self) -> int | None:
        return ratio_bps(self.numerator, self.denominator)


Cell = int | str | Rate | None


@dataclass(frozen=True, slots=True)
class Column:
    key: str
    header: str
    kind: Kind


def text(key: str, header: str) -> Column:
    return Column(key, header, Kind.TEXT)


def count(key: str, header: str) -> Column:
    return Column(key, header, Kind.COUNT)


@dataclass(frozen=True, slots=True)
class Table:
    """A table of the report. `total`, when given, is a row that the columns in `sum_columns` add
    up to: the table cannot be built otherwise."""

    id: str
    section: str
    title: str
    note: str
    columns: tuple[Column, ...]
    rows: tuple[Mapping[str, Cell], ...]
    total: Mapping[str, Cell] | None = None
    sum_columns: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        keys = {column.key for column in self.columns}
        for row in (*self.rows, *([self.total] if self.total is not None else [])):
            if set(row) != keys:
                raise AssertionError(f"{self.id}: a row does not have the columns of the table")
        if self.sum_columns and self.total is None:
            raise AssertionError(f"{self.id}: columns to add up but no total")
        for key in self.sum_columns:
            assert self.total is not None
            added = sum(_as_int(row[key]) for row in self.rows)
            if added != _as_int(self.total[key]):
                raise AssertionError(
                    f"{self.id}: the rows of {key} add up to {added}, not {self.total[key]}"
                )


def _as_int(value: Cell) -> int:
    if not isinstance(value, int):
        raise AssertionError("a cell that should be a count is not")
    return value


@dataclass(frozen=True, slots=True)
class EvalReport:
    run_id: str
    tables: tuple[Table, ...]


# --- numbers ------------------------------------------------------------------------------------


def percent_text(bps: int | None) -> str:
    if bps is None:
        return "n/a"
    return f"{bps // 100}.{bps % 100:02d}%"


def rate_text(rate: Rate) -> str:
    return f"{rate.numerator:,}/{rate.denominator:,} = {percent_text(rate.bps)}"


def decimal_text(scaled: int, decimals: int) -> str:
    unit = 10**decimals
    return f"{scaled // unit}.{scaled % unit:0{decimals}d}"


def microcents_text(value: int, agent: AgentParams) -> str:
    """Whole micro-cents as US dollars, half up, to `USD_DECIMALS` decimals."""
    per_dollar = MICROCENTS_PER_CENT * agent.cents_per_dollar.value
    scale = 10**USD_DECIMALS
    return decimal_text((2 * value * scale + per_dollar) // (2 * per_dollar), USD_DECIMALS)


def micros_text(value: int) -> str:
    """Whole microseconds as seconds, half up, to `SECOND_DECIMALS` decimals."""
    scale = 10**SECOND_DECIMALS
    return decimal_text(
        (2 * value * scale + MICROS_PER_SECOND) // (2 * MICROS_PER_SECOND), SECOND_DECIMALS
    )


def format_cell(column: Column, value: Cell, agent: AgentParams) -> str:
    if value is None:
        return "-"
    if column.kind is Kind.TEXT:
        assert isinstance(value, str)
        return value
    if column.kind is Kind.RATE:
        assert isinstance(value, Rate)
        return rate_text(value)
    assert isinstance(value, int)
    if column.kind is Kind.COUNT:
        return f"{value:,}"
    if column.kind is Kind.BPS:
        return percent_text(value)
    if column.kind is Kind.MICROCENTS:
        return microcents_text(value, agent)
    return micros_text(value)


def wilson_bps(successes: int, trials: int, z_hundredths: int) -> tuple[int, int] | None:
    """The Wilson score interval of a share, in basis points rounded half up, or None when there
    are no trials. Exact decimal arithmetic: the same inputs give the same figures anywhere."""
    if trials == 0:
        return None
    with localcontext() as context:
        context.prec = WILSON_PRECISION
        z = Decimal(z_hundredths) / Decimal(100)
        z_squared = z * z
        spread = z * (z_squared + Decimal(4 * successes * (trials - successes)) / trials).sqrt()
        divisor = 2 * (trials + z_squared)
        low = (2 * successes + z_squared - spread) / divisor
        high = (2 * successes + z_squared + spread) / divisor

        def bps(share: Decimal) -> int:
            bounded = min(max(share, Decimal(0)), Decimal(1))
            return int((bounded * BPS_PER_UNIT).quantize(Decimal(1), rounding=ROUND_HALF_UP))

        return bps(low), bps(high)


def _mean(total: int, number: int) -> int:
    return (2 * total + number) // (2 * number)


def _median(values: Sequence[int]) -> int:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle] + 1) // 2


_STAT_COLUMNS = (
    count("number", "Number"),
    Column("total", "Total", Kind.MICROCENTS),
    Column("mean", "Mean", Kind.MICROCENTS),
    Column("median", "Median", Kind.MICROCENTS),
    Column("max", "Maximum", Kind.MICROCENTS),
)


def _cache_write_gap(runs: Iterable[RunFacts], agent: AgentParams) -> int:
    """What the runs would cost more, in micro-cents, with cache writes at their published price."""
    prices = {name: price_in for name, price_in, _, _ in agent.model_prices.value}
    extra_bps = agent.cache_write_bps.value - BPS_PER_UNIT
    unit = agent.tokens_per_price_unit.value * BPS_PER_UNIT
    total = 0
    for run in runs:
        model = run.model_served if run.model_served in prices else run.model_asked
        total += run.cache_write_tokens * prices.get(model or "", 0) * extra_bps
    return total * MICROCENTS_PER_CENT // unit


def _stat_cells(values: Sequence[int]) -> dict[str, Cell]:
    if not values:
        return {"number": 0, "total": 0, "mean": None, "median": None, "max": None}
    total = sum(values)
    return {
        "number": len(values),
        "total": total,
        "mean": _mean(total, len(values)),
        "median": _median(values),
        "max": max(values),
    }


# --- compute ------------------------------------------------------------------------------------


def _reading(number: int, rule: RuleParams, agent: AgentParams) -> str:
    if number == 0:
        return "no answers"
    if number < rule.measure_min_sample_orders.value:
        return "low volume"
    if number < agent.eval_indicative_below_cases.value:
        return "indicative"
    return ""


def _by_core_group(
    table_id: str,
    title: str,
    note: str,
    group_header: str,
    exceptions: Mapping[tuple[str, str], str],
    cases: Mapping[tuple[str, str], CaseFacts],
    rule: RuleParams,
    agent: AgentParams,
) -> Table:
    """One row per value of the core's finding: its exceptions, those not stored, those with no
    answer, the answers by agreement, and the agreement rate over the answers."""
    groups = sorted(set(exceptions.values()))
    rows: list[dict[str, Cell]] = []
    sums: Counter[str] = Counter()
    for group in groups:
        keys = [key for key, value in exceptions.items() if value == group]
        found = [cases[key] for key in keys if key in cases]
        answered = [case for case in found if case.agreement in _ANSWERED]
        by_agreement = Counter(case.agreement for case in answered)
        row: dict[str, Cell] = {
            "group": group,
            "exceptions": len(keys),
            "not_stored": len(keys) - len(found),
            "no_answer": len(found) - len(answered),
            "answered": len(answered),
            "agree": by_agreement[Agreement.AGREE],
            "partial": by_agreement[Agreement.PARTIAL],
            "disagree": by_agreement[Agreement.DISAGREE],
            "no_opinion": by_agreement[Agreement.NO_OPINION],
            "rate": Rate(by_agreement[Agreement.AGREE], len(answered)),
            "reading": _reading(len(answered), rule, agent),
        }
        parts = ("not_stored", "no_answer", "answered")
        if sum(_as_int(row[part]) for part in parts) != row["exceptions"]:
            raise AssertionError(f"{table_id}: a row does not add up")
        if sum(by_agreement.values()) != row["answered"]:
            raise AssertionError(f"{table_id}: the answers of a row do not add up")
        for key in ("exceptions", *parts, "agree", "partial", "disagree", "no_opinion"):
            sums[key] += _as_int(row[key])
        rows.append(row)
    total: dict[str, Cell] = {
        "group": "All",
        **{key: sums[key] for key in sums},
        "rate": Rate(sums["agree"], sums["answered"]),
        "reading": "",
    }
    return Table(
        table_id,
        "Agreement with the rule engine",
        title,
        note,
        (
            text("group", group_header),
            count("exceptions", "Exception orders"),
            count("not_stored", "Not stored"),
            count("no_answer", "No answer"),
            count("answered", "Answered"),
            count("agree", "AGREE"),
            count("partial", "PARTIAL"),
            count("disagree", "DISAGREE"),
            count("no_opinion", "NO_OPINION"),
            Column("rate", "Agreement over the answers", Kind.RATE),
            text("reading", "Reading"),
        ),
        tuple(rows),
        total,
        (
            "exceptions",
            "not_stored",
            "no_answer",
            "answered",
            "agree",
            "partial",
            "disagree",
            "no_opinion",
        ),
    )


def _no_answer_reason(case: CaseFacts) -> str:
    live = case.live
    if not live:
        return "No live run"
    last = live[-1]
    if last.status is InvestigationStatus.FAILED:
        return f"Live run failed: {last.failure_class.value if last.failure_class else '?'}"
    return "Answer not usable (the checker's C1 fired)"


def _tier_shape(case: CaseFacts) -> str:
    live = case.live
    if case.escalation:
        return "Escalated to the upper tier"
    if not live:
        return "No live run"
    if len(live) == 1 and live[0].tier is Tier.ROUTINE:
        if case.agreement in _ANSWERED:
            return "Routine tier alone, answered"
        return "Routine tier alone, no answer"
    return "Another shape"


_TIER_SHAPES = (
    "Routine tier alone, answered",
    "Routine tier alone, no answer",
    "Escalated to the upper tier",
    "No live run",
    "Another shape",
)


def _not_live_reason(case: CaseFacts) -> tuple[str, str]:
    live = case.live
    if not live:
        return "Anything else", "No live run"
    last = live[-1]
    if not case.escalation and last.status is InvestigationStatus.FAILED:
        return (
            "Routine run failed, not escalated",
            last.failure_class.value if last.failure_class else NOT_RECORDED,
        )
    routine = [run for run in live if run.tier is Tier.ROUTINE]
    upper = [run for run in live if run.tier is Tier.UPPER]
    if (
        routine
        and upper
        and routine[0].status is InvestigationStatus.FAILED
        and upper[0].status is InvestigationStatus.FAILED
    ):
        return (
            "Failed on both tiers",
            f"Routine {routine[0].failure_class and routine[0].failure_class.value},"
            f" upper {upper[0].failure_class and upper[0].failure_class.value}",
        )
    if (
        routine
        and upper
        and routine[0].disposition is Disposition.REJECT
        and upper[0].disposition is Disposition.REJECT
    ):
        return "Rejected on both tiers", "Both runs rejected"
    if last.text_replaced and last.disposition in (
        Disposition.PASS,
        Disposition.PASS_WITH_WARNINGS,
        Disposition.ROUTE_TO_PERSON,
    ):
        fired = SEPARATOR.join(
            rule.value for rule in Rule if last.outcomes.get(rule) is RuleOutcome.FIRED
        )
        return "Text replaced after a warning", fired
    tier = last.tier.value if last.tier else NOT_RECORDED
    return (
        "Anything else",
        f"Last live run ({tier} tier): {last.disposition.value}, agreement {case.agreement.value}",
    )


_NOT_LIVE_GROUPS = (
    "Routine run failed, not escalated",
    "Failed on both tiers",
    "Rejected on both tiers",
    "Text replaced after a warning",
    "Anything else",
)


def _live_runs(cases: Iterable[CaseFacts]) -> list[RunFacts]:
    return [run for case in cases for run in case.live]


def _of_tier(runs: Iterable[RunFacts], tier: Tier) -> list[RunFacts]:
    return [run for run in runs if run.tier is tier]


def _stamp(report_input: EvalInput, cases: Sequence[CaseFacts], live: Sequence[RunFacts]) -> Table:
    versions = sorted({run.prompt_version or NOT_RECORDED for run in live})
    rows: list[dict[str, Cell]] = [
        {"item": "Rule run", "value": report_input.run_id},
        {"item": "Cases", "value": f"{len(cases):,}"},
        {"item": "Prompt version", "value": ", ".join(versions) or "-"},
    ]
    for tier in Tier:
        used = sorted(
            {
                f"{run.model_asked or NOT_RECORDED} (effort {run.effort or NOT_RECORDED})"
                for run in _of_tier(live, tier)
            }
        )
        rows.append(
            {
                "item": f"{tier.value.capitalize()} tier: model asked",
                "value": ", ".join(used) or "-",
            }
        )
    return Table(
        "stamp",
        "Stamp",
        "What the figures describe",
        "",
        (text("item", "Item"), text("value", "Value")),
        tuple(rows),
    )


def compute(report_input: EvalInput, rule: RuleParams, agent: AgentParams) -> EvalReport:
    """Every table of the report, from the stored latest cases and the core's findings."""
    exceptions = report_input.exceptions
    cases = {key: case for key, case in report_input.latest.items() if key in exceptions}
    outside = len(report_input.latest) - len(cases)
    earlier = [case for case in report_input.earlier if case.key in exceptions]
    stored = len(cases)
    case_list = [cases[key] for key in sorted(cases)]
    live = _live_runs(case_list)
    routine = _of_tier(live, Tier.ROUTINE)
    upper = _of_tier(live, Tier.UPPER)
    tables: list[Table] = [_stamp(report_input, case_list, live)]

    # coverage
    section = "Coverage"
    tables.append(
        Table(
            "coverage",
            section,
            "Exception orders and stored cases",
            "A case is counted once, by its latest stored case of this rule run.",
            (text("label", "Group"), count("cases", "Orders"), Column("share", "Share", Kind.RATE)),
            (
                {
                    "label": "Cases with a stored latest attempt",
                    "cases": stored,
                    "share": Rate(stored, len(exceptions)),
                },
                {
                    "label": "Cases not stored",
                    "cases": len(exceptions) - stored,
                    "share": Rate(len(exceptions) - stored, len(exceptions)),
                },
            ),
            {
                "label": "Exception orders of the run",
                "cases": len(exceptions),
                "share": Rate(len(exceptions), len(exceptions)),
            },
            ("cases",),
        )
    )
    tables.append(
        Table(
            "outside_the_set",
            section,
            "Stored cases of orders that are not exceptions of the run",
            "These are left out of every figure.",
            (text("label", "Group"), count("cases", "Cases")),
            ({"label": "Stored cases outside the exception set", "cases": outside},),
        )
    )

    # what is shown
    section = "What is shown"
    shown_counts = Counter(case.shown for case in case_list)
    tables.append(
        Table(
            "shown",
            section,
            "What the case shows",
            "LIVE: the agent's answer. RULES_ONLY: the rule engine's own text. NO_ACTION: nothing"
            " is to be done. NOTHING: no answer can be shown.",
            (text("label", "Shown"), count("cases", "Cases"), Column("share", "Share", Kind.RATE)),
            tuple(
                {
                    "label": kind.value,
                    "cases": shown_counts[kind],
                    "share": Rate(shown_counts[kind], stored),
                }
                for kind in CaseShown
            ),
            {"label": "Stored cases", "cases": stored, "share": Rate(stored, stored)},
            ("cases",),
        )
    )

    # agreement
    section = "Agreement with the rule engine"
    answered = [case for case in case_list if case.agreement in _ANSWERED]
    agree = sum(case.agreement is Agreement.AGREE for case in answered)
    z = agent.eval_interval_z_hundredths.value
    # the routine tier's first answer of each case, before any second run
    first_by_agreement: Counter[str] = Counter()
    for case in case_list:
        first = next((run for run in case.live if run.tier is Tier.ROUTINE), None)
        if first is None:
            first_by_agreement[NO_ROUTINE_RUN] += 1
        elif first.agreement in _ANSWERED:
            first_by_agreement[first.agreement.value] += 1
        elif first.status is InvestigationStatus.FAILED:
            failure = first.failure_class.value if first.failure_class else NOT_RECORDED
            first_by_agreement[f"{NO_ANSWER_PREFIX}{failure}"] += 1
        else:
            first_by_agreement[NOT_SCORED] += 1
    first_answered = sum(first_by_agreement[kind.value] for kind in _ANSWERED)
    first_agree = first_by_agreement[Agreement.AGREE.value]
    agree_not_live = sum(
        case.agreement is Agreement.AGREE and case.shown is not CaseShown.LIVE for case in answered
    )
    headline_rows: list[dict[str, Cell]] = []
    for label, successes, trials in (
        (
            "Routine tier, first answer of each case (before any second run; failed runs apart)",
            first_agree,
            first_answered,
        ),
        ("Latest answer, cases with an answer", agree, len(answered)),
        ("Latest answer, all stored cases (a case with no answer does not agree)", agree, stored),
    ):
        bounds = wilson_bps(successes, trials, z)
        headline_rows.append(
            {
                "label": label,
                "rate": Rate(successes, trials),
                "low": None if bounds is None else bounds[0],
                "high": None if bounds is None else bounds[1],
            }
        )
    headline_rows.append(
        {
            "label": "Agreeing latest answers not shown live (see the table of why a case is not"
            " shown live)",
            "rate": Rate(agree_not_live, agree),
            "low": None,
            "high": None,
        }
    )
    tables.append(
        Table(
            "agreement_headline",
            section,
            "Agreement of the answer's primary cause with the rule engine's",
            "The denominator is stated in each row. The interval is the 95% Wilson score interval"
            f" (z = {z // 100}.{z % 100:02d}). The upper tier runs again when the routine answer"
            " disagrees with the rule engine, has no opinion, is rejected by the checker or does"
            " not fit the schema, so the latest answer includes that second run; the first row is"
            " the routine tier's answer before it. The last row counts the agreeing latest answers"
            " that are not shown live.",
            (
                text("label", "Denominator"),
                Column("rate", "Agreeing cases", Kind.RATE),
                Column("low", "Interval, lower bound", Kind.BPS),
                Column("high", "Interval, upper bound", Kind.BPS),
            ),
            tuple(headline_rows),
        )
    )
    first_keys = [
        *(kind.value for kind in _ANSWERED),
        *sorted(key for key in first_by_agreement if key.startswith(NO_ANSWER_PREFIX)),
        *(key for key in (NO_ROUTINE_RUN, NOT_SCORED) if first_by_agreement[key]),
    ]
    tables.append(
        Table(
            "routine_first_answers",
            section,
            "The routine tier's first answer of each stored case, by agreement",
            "Counted by case, before any second run. A run that failed has no answer; its failure"
            " class is shown.",
            (
                text("label", "First answer"),
                count("cases", "Cases"),
                Column("share", "Share", Kind.RATE),
            ),
            tuple(
                {
                    "label": key,
                    "cases": first_by_agreement[key],
                    "share": Rate(first_by_agreement[key], stored),
                }
                for key in first_keys
            ),
            {"label": "Stored cases", "cases": stored, "share": Rate(stored, stored)},
            ("cases",),
        )
    )
    by_agreement = Counter(case.agreement for case in answered)
    tables.append(
        Table(
            "agreement_values",
            section,
            "Answers by agreement",
            "Over the cases where the agent gave an answer.",
            (
                text("label", "Agreement"),
                count("cases", "Cases"),
                Column("share", "Share", Kind.RATE),
            ),
            tuple(
                {
                    "label": kind.value,
                    "cases": by_agreement[kind],
                    "share": Rate(by_agreement[kind], len(answered)),
                }
                for kind in _ANSWERED
            ),
            {
                "label": "Cases with an answer",
                "cases": len(answered),
                "share": Rate(len(answered), len(answered)),
            },
            ("cases",),
        )
    )
    no_answer = Counter(
        _no_answer_reason(case) for case in case_list if case.agreement not in _ANSWERED
    )
    tables.append(
        Table(
            "no_answer",
            section,
            "Cases with no answer to score",
            "Counted by case. Not mixed into the score.",
            (text("label", "Why"), count("cases", "Cases")),
            tuple({"label": label, "cases": no_answer[label]} for label in sorted(no_answer)),
            {"label": "Stored cases with no answer", "cases": stored - len(answered)},
            ("cases",),
        )
    )
    cause_of = {key: view.primary for key, view in exceptions.items()}
    difference_of = {key: view.difference_type for key, view in exceptions.items()}
    tables.append(
        _by_core_group(
            "agreement_by_cause",
            "Agreement per cause of the rule engine",
            "Each row holds few cases; read it as indicative. A row below the minimum sample is"
            " low volume.",
            "Rule engine's primary cause",
            cause_of,
            cases,
            rule,
            agent,
        )
    )
    tables.append(
        _by_core_group(
            "agreement_by_difference_type",
            "Agreement per difference type of the rule engine",
            "The same columns, grouped by the type of difference the rule engine found.",
            "Rule engine's difference type",
            difference_of,
            cases,
            rule,
            agent,
        )
    )

    # not mixed into the score
    section = "Not mixed into the score"
    failed = [run for run in live if run.status is InvestigationStatus.FAILED]
    classes = Counter((run.failure_class, run.tier) for run in failed)
    failed_rows: list[dict[str, Cell]] = []
    for failure in FailureClass:
        by_routine = classes[(failure, Tier.ROUTINE)]
        by_upper = classes[(failure, Tier.UPPER)]
        if by_routine + by_upper:
            failed_rows.append(
                {
                    "label": failure.value,
                    "routine": by_routine,
                    "upper": by_upper,
                    "all": by_routine + by_upper,
                }
            )
    if sum(_as_int(row["all"]) for row in failed_rows) != len(failed):
        raise AssertionError("failed_runs: a failed run has no known class")
    tables.append(
        Table(
            "failed_runs",
            section,
            "Live runs that failed, by failure class",
            "Counted by run, over the live runs of the latest cases. A failed run has no answer and"
            " is not scored. A case whose routine run failed can still be answered by the upper"
            " tier: the next table counts cases.",
            (
                text("label", "Failure class"),
                count("routine", "Routine tier"),
                count("upper", "Upper tier"),
                count("all", "Both tiers"),
            ),
            tuple(failed_rows),
            {
                "label": "Failed live runs",
                "routine": sum(run.tier is Tier.ROUTINE for run in failed),
                "upper": sum(run.tier is Tier.UPPER for run in failed),
                "all": len(failed),
            },
            ("routine", "upper", "all"),
        )
    )
    with_failure = [case for case in case_list if any(run in failed for run in case.live)]
    answered_after = sum(case.agreement in _ANSWERED for case in with_failure)
    tables.append(
        Table(
            "failed_cases",
            section,
            "Cases that had a failed live run, by whether the case has an answer",
            "Counted by case. A case answered by the upper tier after a failed routine run is in"
            " the agreement figures; a case with no answer is not.",
            (text("label", "Case"), count("cases", "Cases")),
            (
                {"label": "A failed run, and an answer from another run", "cases": answered_after},
                {
                    "label": "A failed run, and no answer",
                    "cases": len(with_failure) - answered_after,
                },
            ),
            {"label": "Cases with a failed live run", "cases": len(with_failure)},
            ("cases",),
        )
    )
    earlier_reason = Counter(
        (
            f"Live run failed: {case.live[-1].failure_class.value}"
            if case.live
            and case.live[-1].status is InvestigationStatus.FAILED
            and case.live[-1].failure_class
            else "Earlier case with a completed or no live run"
        )
        for case in earlier
    )
    tables.append(
        Table(
            "earlier_attempts",
            section,
            "Earlier attempts replaced by a later case of the same order",
            "Counted here only; every other table holds the latest case of each order.",
            (text("label", "Last live run of the earlier case"), count("cases", "Cases")),
            tuple(
                {"label": label, "cases": earlier_reason[label]} for label in sorted(earlier_reason)
            ),
            {"label": "Earlier cases replaced", "cases": len(earlier)},
            ("cases",),
        )
    )

    # tiers
    section = "Tiers"
    shapes = Counter(_tier_shape(case) for case in case_list)
    tables.append(
        Table(
            "tier_cases",
            section,
            "Cases by the tiers that ran",
            "",
            (text("label", "Shape"), count("cases", "Cases"), Column("share", "Share", Kind.RATE)),
            tuple(
                {"label": label, "cases": shapes[label], "share": Rate(shapes[label], stored)}
                for label in _TIER_SHAPES
            ),
            {"label": "Stored cases", "cases": stored, "share": Rate(stored, stored)},
            ("cases",),
        )
    )
    escalated = [case for case in case_list if case.escalation]
    if any(reason not in report_input.reasons for case in escalated for reason in case.escalation):
        raise EvalError("a stored case names an escalation reason this version does not know")
    combos = Counter(SEPARATOR.join(case.escalation) for case in escalated)
    tables.append(
        Table(
            "escalation_reasons",
            section,
            "Escalated cases by the reasons of the escalation",
            "A case may have two reasons; each case is in one row.",
            (text("label", "Reasons"), count("cases", "Cases")),
            tuple({"label": label, "cases": combos[label]} for label in sorted(combos)),
            {"label": "Escalated cases", "cases": len(escalated)},
            ("cases",),
        )
    )
    mentions = Counter(reason for case in escalated for reason in case.escalation)
    tables.append(
        Table(
            "escalation_mentions",
            section,
            "Escalated cases naming each reason",
            "A case naming two reasons is in two rows, so the rows do not add up to the escalated"
            " cases.",
            (text("label", "Reason"), count("cases", "Cases")),
            tuple({"label": reason, "cases": mentions[reason]} for reason in report_input.reasons),
        )
    )
    outcomes: Counter[str] = Counter()
    for case in escalated:
        runs = _of_tier(case.live, Tier.UPPER)
        outcomes[_ACCEPTED_WORDS[runs[0].disposition] if runs else "No upper run stored"] += 1
    tables.append(
        Table(
            "upper_outcome",
            section,
            "Outcome on the upper tier of the escalated cases",
            "",
            (text("label", "Outcome"), count("cases", "Cases")),
            tuple(
                {"label": label, "cases": outcomes[label]}
                for label in (*_ACCEPTED_WORDS.values(), "No upper run stored")
            ),
            {"label": "Escalated cases", "cases": len(escalated)},
            ("cases",),
        )
    )
    served: dict[tuple[str, str, str], list[int]] = {}
    different: Counter[tuple[str, str, str]] = Counter()
    for run in live:
        tier_name = run.tier.value if run.tier else NOT_RECORDED
        asked = run.model_asked or NOT_RECORDED
        group = served.setdefault((tier_name, asked, run.effort or NOT_RECORDED), [0, 0, 0, 0])
        group[0] += 1
        if run.model_served is None:
            group[3] += 1
        elif run.model_served == run.model_asked:
            group[1] += 1
        else:
            group[2] += 1
            different[(tier_name, asked, run.model_served)] += 1
    tables.append(
        Table(
            "models",
            section,
            "The model that served each tier",
            "The model served is compared with the model asked on every live run.",
            (
                text("tier", "Tier"),
                text("asked", "Model asked"),
                text("effort", "Effort"),
                count("runs", "Live runs"),
                count("as_asked", "Served as asked"),
                count("other", "Served another model"),
                count("none", "No model recorded"),
            ),
            tuple(
                {
                    "tier": tier_name,
                    "asked": asked,
                    "effort": effort,
                    "runs": group[0],
                    "as_asked": group[1],
                    "other": group[2],
                    "none": group[3],
                }
                for (tier_name, asked, effort), group in sorted(served.items())
            ),
            {
                "tier": "All",
                "asked": "",
                "effort": "",
                "runs": len(live),
                "as_asked": sum(group[1] for group in served.values()),
                "other": sum(group[2] for group in served.values()),
                "none": sum(group[3] for group in served.values()),
            },
            ("runs", "as_asked", "other", "none"),
        )
    )
    tables.append(
        Table(
            "model_differences",
            section,
            "Runs served by a model other than the one asked",
            "Empty when every run was served by the model asked.",
            (
                text("tier", "Tier"),
                text("asked", "Model asked"),
                text("served", "Model served"),
                count("runs", "Live runs"),
            ),
            tuple(
                {"tier": tier_name, "asked": asked, "served": other, "runs": number}
                for (tier_name, asked, other), number in sorted(different.items())
            ),
        )
    )

    # checker
    section = "Checker"
    fired_rows: list[dict[str, Cell]] = []
    for item in Rule:
        row: dict[str, Cell] = {"rule": item.value}
        for name, runs in (("routine", routine), ("upper", upper)):
            row[name] = Rate(
                sum(run.outcomes.get(item) is RuleOutcome.FIRED for run in runs), len(runs)
            )
        fired_rows.append(row)
    tables.append(
        Table(
            "checker_fired",
            section,
            "Live runs each checker rule fired on, per tier",
            "A run can fire several rules, so the rows do not add up.",
            (
                text("rule", "Rule"),
                Column("routine", "Routine tier", Kind.RATE),
                Column("upper", "Upper tier", Kind.RATE),
            ),
            tuple(fired_rows),
        )
    )
    dispositions = Counter((run.disposition, run.tier) for run in live)
    tables.append(
        Table(
            "checker_disposition",
            section,
            "Disposition of each live run, per tier",
            "",
            (
                text("label", "Disposition"),
                count("routine", "Routine tier"),
                count("upper", "Upper tier"),
                count("all", "Both tiers"),
            ),
            tuple(
                {
                    "label": item.value,
                    "routine": dispositions[(item, Tier.ROUTINE)],
                    "upper": dispositions[(item, Tier.UPPER)],
                    "all": dispositions[(item, Tier.ROUTINE)] + dispositions[(item, Tier.UPPER)],
                }
                for item in Disposition
            ),
            {
                "label": "Live runs",
                "routine": len(routine),
                "upper": len(upper),
                "all": len(live),
            },
            ("routine", "upper", "all"),
        )
    )

    # why a case is not shown live
    section = "Why a case is not shown live"
    rules_only = [case for case in case_list if case.shown is CaseShown.RULES_ONLY]
    reasons = Counter(_not_live_reason(case) for case in rules_only)
    tables.append(
        Table(
            "not_live",
            section,
            "Cases shown from the rule engine's own text",
            "Each case is in one row, in the first group that fits. C11 looks for words about"
            " collecting money and does not read a negation, so a sentence advising not to ask the"
            " customer to pay again is replaced too.",
            (text("group", "Group"), text("detail", "Detail"), count("cases", "Cases")),
            tuple(
                {"group": group, "detail": detail, "cases": number}
                for (group, detail), number in sorted(
                    reasons.items(),
                    key=lambda item: (_NOT_LIVE_GROUPS.index(item[0][0]), item[0][1]),
                )
            ),
            {
                "group": "RULES_ONLY cases",
                "detail": "",
                "cases": shown_counts[CaseShown.RULES_ONLY],
            },
            ("cases",),
        )
    )

    # cost, tokens and time
    section = "Cost, tokens and time"
    per_case = [sum(run.cost_microcents for run in case.live) for case in case_list if case.live]
    cost_rows = tuple(
        {"label": f"{name} run", **_stat_cells([run.cost_microcents for run in runs])}
        for name, runs in (("Routine", routine), ("Upper", upper))
    )
    tables.append(
        Table(
            "cost",
            section,
            "Cost per case, in US dollars",
            "From the stored micro-cents. A routine or upper row counts runs; the last row counts"
            " cases that ran live and adds both tiers of a case. Failed runs are included.",
            (text("label", "Scope"), *_STAT_COLUMNS),
            cost_rows,
            {"label": "Per case, both tiers", **_stat_cells(per_case)},
            ("total",),
        )
    )
    latest_keys = {run.run_key for case in case_list for run in case.runs}
    all_cost: dict[tuple[str, str, int], int] = {}
    for case in (*case_list, *earlier):
        for run in case.runs:
            all_cost[run.run_key] = run.cost_microcents
    latest_cost = sum(all_cost[key] for key in latest_keys)
    tables.append(
        Table(
            "cost_attempts",
            section,
            "Cost of the latest cases and of the earlier attempts",
            "Each stored run is counted once.",
            (text("label", "Group"), Column("total", "Total", Kind.MICROCENTS)),
            (
                {"label": "Latest cases (the report)", "total": latest_cost},
                {
                    "label": "Earlier attempts (not in the score)",
                    "total": sum(all_cost.values()) - latest_cost,
                },
            ),
            {"label": "All stored runs of these orders", "total": sum(all_cost.values())},
            ("total",),
        )
    )
    gap = _cache_write_gap(live, agent)
    tables.append(
        Table(
            "cost_cache_writes",
            section,
            "The latest cases with cache writes at their published price",
            "The stored costs price a token written to the prompt cache as an input token; the"
            " published price of a five-minute cache write is higher (`cache_write_bps`).",
            (text("label", "Part"), Column("total", "Total", Kind.MICROCENTS)),
            (
                {"label": "As stored: a cache write priced as input", "total": latest_cost},
                {"label": "At the published prices", "total": latest_cost + gap},
            ),
            None,
            (),
        )
    )
    token_rows: list[dict[str, Cell]] = []
    for label, field_name in (
        ("Input", "input_tokens"),
        ("Output", "output_tokens"),
        ("Cache write", "cache_write_tokens"),
        ("Cache read", "cache_read_tokens"),
    ):
        by_routine = sum(getattr(run, field_name) for run in routine)
        by_upper = sum(getattr(run, field_name) for run in upper)
        everything = sum(getattr(run, field_name) for run in live)
        if by_routine + by_upper != everything:
            raise AssertionError("tokens: the tiers do not add up")
        token_rows.append(
            {"label": label, "routine": by_routine, "upper": by_upper, "all": everything}
        )
    tables.append(
        Table(
            "tokens",
            section,
            "Tokens by kind",
            "Live runs of the latest cases.",
            (
                text("label", "Kind"),
                count("routine", "Routine tier"),
                count("upper", "Upper tier"),
                count("all", "Both tiers"),
            ),
            tuple(token_rows),
        )
    )
    time_stats = [
        {
            "label": f"{name} run",
            **_stat_cells([run.duration_us for run in runs]),
        }
        for name, runs in (("Routine", routine), ("Upper", upper))
    ]
    case_times = [sum(run.duration_us for run in case.live) for case in case_list if case.live]
    time_columns = tuple(
        Column(column.key, column.header, Kind.MICROS if column.key != "number" else Kind.COUNT)
        for column in _STAT_COLUMNS
    )
    tables.append(
        Table(
            "time",
            section,
            "Time per case, in seconds",
            "From the start and end times of each stored run; runs of the two tiers of a case"
            " follow each other. Several cases ran at once, so the total is not the wall time.",
            (text("label", "Scope"), *time_columns),
            tuple(time_stats),
            {"label": "Per case, both tiers", **_stat_cells(case_times)},
            ("total",),
        )
    )
    return EvalReport(report_input.run_id, tuple(tables))


# --- the two texts ------------------------------------------------------------------------------


def _cell_json(value: Cell) -> object:
    if isinstance(value, Rate):
        return {
            "numerator": value.numerator,
            "denominator": value.denominator,
            "bps": value.bps,
        }
    return value


def _row_text(cells: Iterable[str]) -> str:
    return "| " + " | ".join(cell.replace("|", "\\|") for cell in cells) + " |"


def table_lines(table: Table, agent: AgentParams) -> list[str]:
    """The Markdown lines of one table: header, rule, rows, then the total row when there is one."""
    lines = [_row_text(column.header for column in table.columns)]
    lines.append("|" + "---|" * len(table.columns))
    rows = (*table.rows, *([table.total] if table.total is not None else []))
    for row in rows:
        lines.append(
            _row_text(format_cell(column, row[column.key], agent) for column in table.columns)
        )
    return lines


def render_markdown(report: EvalReport, agent: AgentParams) -> str:
    lines = ["# Agent evaluation", "", MEANING]
    section = ""
    for table in report.tables:
        if table.section != section:
            section = table.section
            lines += ["", f"## {section}"]
        lines += ["", f"### {table.title}", ""]
        if table.note:
            lines += [f"_{table.note}_", ""]
        lines += table_lines(table, agent)
    return "\n".join(lines) + "\n"


def render_json(report: EvalReport) -> str:
    tables = [
        {
            "id": table.id,
            "section": table.section,
            "title": table.title,
            "note": table.note,
            "columns": [
                {"key": column.key, "header": column.header, "kind": column.kind.value}
                for column in table.columns
            ],
            "rows": [{key: _cell_json(value) for key, value in row.items()} for row in table.rows],
            "total": None
            if table.total is None
            else {key: _cell_json(value) for key, value in table.total.items()},
            "sums": list(table.sum_columns),
        }
        for table in report.tables
    ]
    document = {"about": MEANING, "run_id": report.run_id, "tables": tables}
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"


_TABLE_KEYS = {"id", "section", "title", "note", "columns", "rows", "total", "sums"}
_COLUMN_KEYS = {"key", "header", "kind"}
_RATE_KEYS = {"numerator", "denominator", "bps"}


def _cell_from_json(column: Column, value: object) -> Cell:
    if value is None:
        return None
    if column.kind is Kind.TEXT:
        if isinstance(value, str):
            return value
    elif column.kind is Kind.RATE:
        if isinstance(value, dict) and set(value) == _RATE_KEYS:
            rate = Rate(value["numerator"], value["denominator"])
            if rate.bps == value["bps"]:
                return rate
    elif isinstance(value, int) and not isinstance(value, bool):
        return value
    raise EvalError(f"the cell of {column.key} does not fit its kind")


def _row_from_json(columns: tuple[Column, ...], raw: object) -> dict[str, Cell]:
    if not isinstance(raw, dict) or set(raw) != {column.key for column in columns}:
        raise EvalError("a row does not have the columns of its table")
    return {column.key: _cell_from_json(column, raw[column.key]) for column in columns}


def _table_from_json(item: dict[str, object]) -> Table:
    if set(item) != _TABLE_KEYS:
        raise EvalError("a table does not have the keys of a table")
    raw_columns = item["columns"]
    raw_rows = item["rows"]
    raw_sums = item["sums"]
    if not (
        isinstance(raw_columns, list) and isinstance(raw_rows, list) and isinstance(raw_sums, list)
    ):
        raise EvalError("a table does not have the shape of a table")
    if any(not isinstance(c, dict) or set(c) != _COLUMN_KEYS for c in raw_columns):
        raise EvalError("a column does not have the keys of a column")
    columns = tuple(Column(c["key"], c["header"], Kind(c["kind"])) for c in raw_columns)
    total = item["total"]
    return Table(
        str(item["id"]),
        str(item["section"]),
        str(item["title"]),
        str(item["note"]),
        columns,
        tuple(_row_from_json(columns, raw) for raw in raw_rows),
        None if total is None else _row_from_json(columns, total),
        tuple(str(key) for key in raw_sums),
    )


def report_from_json(document: str) -> EvalReport:
    """The report a JSON text holds, checked against the structure the code writes: the keys, the
    kinds of the columns, the cells of each kind, and the sums of every table. `EvalError` when
    anything does not fit."""
    try:
        loaded = json.loads(document)
        if not isinstance(loaded, dict) or set(loaded) != {"about", "run_id", "tables"}:
            raise EvalError("the document does not have the keys of the report")
        tables = tuple(_table_from_json(item) for item in loaded["tables"])
        return EvalReport(str(loaded["run_id"]), tables)
    except EvalError:
        raise
    except (ValueError, TypeError, KeyError, AssertionError) as error:
        raise EvalError(f"the document is not a report ({type(error).__name__})") from error


def refusal(
    run_id: str, stored_run_ids: frozenset[str], exceptions: int, covered: int
) -> str | None:
    """Why the stored runs cannot be reported as one consistent run of `run_id`, or None. The
    store may hold cases of another rule run only when every exception order of this one has a
    stored latest case; a store of this run alone may be partly covered (coverage says how much)."""
    if exceptions and covered == exceptions:
        return None
    if stored_run_ids == {run_id}:
        return None
    others = ", ".join(sorted(stored_run_ids - {run_id})) or "none"
    return (
        f"the store holds cases of rule run(s) {others}, and not every exception order of the"
        f" current run {run_id} (stored: {covered} of {exceptions}); run the agent on the current"
        " data, or give the data package the store was run on"
    )


def texts(report: EvalReport, agent: AgentParams) -> tuple[tuple[str, str], ...]:
    """The two files, named, for `write_texts`."""
    return (
        (MARKDOWN_NAME, render_markdown(report, agent)),
        (JSON_NAME, render_json(report)),
    )
