"""The figures of the whole data set (architecture section 6).

This module holds the whole data set, like `run_all`, so it sits above `mra.core`: it takes each
merchant's scope and run in turn, asks `mra.core.measures` for that merchant's figures, and adds the
merchants up with `combine` and `sum_credits`. It does no arithmetic of its own: it writes what
`mra.core.measures` computed as two byte-stable Markdown texts.
"""

import os
import re
import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from mra.core.loader import Dataset
from mra.core.measures import (
    Credits,
    Deductions,
    GroupMeasures,
    MeasureTotals,
    MerchantMeasures,
    Parts,
    Rate,
    combine,
    group_measures,
    half_days_text,
    merchant_measures,
    sum_credits,
)
from mra.core.params import (
    DEFAULT_CREDIT_PARAMS,
    DEFAULT_RECOMMEND_PARAMS,
    RuleParams,
    parameter_rows,
)
from mra.core.pipeline import RULES_VERSION, run_all
from mra.core.recommend import (
    RECOMMEND_VERSION,
    RULE_KIND,
    MerchantRecommendation,
    Rule,
    VerdictKind,
    recommend,
)
from mra.core.vpbank import packaged_reference


@dataclass(frozen=True, slots=True)
class DatasetMeasures:
    run_id: str
    data_checksum: str  # sha256 hex of data/_manifest.json, as /api/meta gives it
    merchants: tuple[MerchantMeasures, ...]  # ascending merchant id
    total: MeasureTotals
    by_channel: Mapping[str, MeasureTotals]
    by_provider: Mapping[str, MeasureTotals]
    credits: Credits
    recommendations: tuple[MerchantRecommendation, ...]  # ascending merchant id


def _by_key(rows: list[Mapping[str, MeasureTotals]], p: RuleParams) -> Mapping[str, MeasureTotals]:
    keys = sorted({key for row in rows for key in row})
    return MappingProxyType(
        {key: combine((row[key] for row in rows if key in row), p) for key in keys}
    )


def dataset_measures(dataset: Dataset, p: RuleParams) -> DatasetMeasures:
    """Every merchant's measures and the data set's totals, per channel and per provider."""
    run = run_all(dataset, p)
    merchants = tuple(
        merchant_measures(dataset.scope(merchant_id), run.merchant_runs[merchant_id], p)
        for merchant_id in dataset.merchant_ids()
    )
    reference = packaged_reference()
    recommendations = tuple(
        recommend(
            dataset.scope(m.merchant_id),
            run.merchant_runs[m.merchant_id],
            m,
            run.run_id,
            reference,
            p,
            DEFAULT_RECOMMEND_PARAMS,
            DEFAULT_CREDIT_PARAMS,
        )
        for m in merchants
    )
    return DatasetMeasures(
        run_id=run.run_id,
        data_checksum=dataset.manifest_digest,
        merchants=merchants,
        total=combine((m.total for m in merchants), p),
        by_channel=_by_key([m.by_channel for m in merchants], p),
        by_provider=_by_key([m.by_provider for m in merchants], p),
        credits=sum_credits(m.credits for m in merchants),
        recommendations=recommendations,
    )


# --- the two generated texts --------------------------------------------------------------------

_SAFE_VALUE = re.compile(r"[A-Za-z0-9_.-]+")


def unsafe_column(m: DatasetMeasures) -> str | None:
    """`"scope"` or `"key"` when a merchant id, channel code or provider code holds a character
    outside letters, digits, `_`, `.` and `-` (so it could change the table); else `None`."""
    scope_values = [x.merchant_id for x in m.merchants]
    key_values = [*m.by_channel, *m.by_provider]
    for x in m.merchants:
        key_values += [*x.by_channel, *x.by_provider]
    if not all(_SAFE_VALUE.fullmatch(value) for value in scope_values):
        return "scope"
    if not all(_SAFE_VALUE.fullmatch(value) for value in key_values):
        return "key"
    return None


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def _row(cells: Iterable[str]) -> str:
    return "| " + " | ".join(_cell(cell) for cell in cells) + " |"


def _table(columns: Sequence[str], rows: Iterable[Sequence[str]]) -> list[str]:
    return [_row(columns), "|" + "---|" * len(columns), *(_row(row) for row in rows)]


def _n(value: int) -> str:
    return f"{value:,}"


def _days(value: int | None) -> str:
    return "-" if value is None else str(value)


def _rate(rate: Rate, p: RuleParams) -> str:
    bps = rate.bps
    percent = "n/a" if bps is None else f"{bps // 100}.{bps % 100:02d}%"
    low = " (low)" if rate.low_volume(p) else ""
    return f"{_n(rate.numerator)}/{_n(rate.denominator)} = {percent}{low}"


def _parts(parts: Parts, with_contractual: bool = True) -> list[str]:
    cells = [_n(parts.total_vnd)]
    if with_contractual:
        cells.append(_n(parts.contractual_vnd))
    cells += [
        _n(parts.projected_vnd),
        _n(parts.assumed_card_rail_vnd),
        _n(parts.conflicting_evidence_vnd),
        _n(parts.reporting_convention_vnd),
    ]
    return cells


def _pairs(taken: Deductions, by_contract: Deductions) -> list[str]:
    values = (
        (taken.payment_fee_vnd, by_contract.payment_fee_vnd),
        (taken.commission_vnd, by_contract.commission_vnd),
        (taken.withholding_vnd, by_contract.withholding_vnd),
        (taken.shipping_merchant_vnd, by_contract.shipping_merchant_vnd),
        (taken.penalties_vnd, by_contract.penalties_vnd),
        (taken.total_vnd, by_contract.total_vnd),
    )
    return [_n(value) for pair in values for value in pair]


Cells = Callable[[GroupMeasures, RuleParams, str], list[str]]


def _orders_cells(g: GroupMeasures, p: RuleParams, group: str) -> list[str]:
    t = g.totals
    return [
        _n(t.orders),
        _n(t.in_transit_orders),
        _n(t.not_assessed_orders),
        _n(t.due_orders),
        _rate(g.money_matched, p),
        _rate(g.fully_matched, p),
    ]


def _deduction_cells(g: GroupMeasures, p: RuleParams, group: str) -> list[str]:
    t = g.totals
    return [
        _n(t.paid_orders),
        *_pairs(t.taken, t.by_contract),
        _n(t.by_contract.assumed_card_rail_vnd),
        _n(t.second_capture_fees_vnd),
        _n(t.other_deductions_vnd),
        "-" if group == "channel" else _n(t.period_costs_vnd),
    ]


def _fee_cells(g: GroupMeasures, p: RuleParams, group: str) -> list[str]:
    t = g.totals
    contract = _rate(g.contract_fee, p)
    if g.contract_fee_assumed_card_rail:
        contract += " ASSUMED_CARD_RAIL"
    return [
        _n(t.settled_orders),
        _n(t.gross_receivable_vnd),
        _rate(g.effective_fee, p),
        contract,
        _rate(g.total_deduction_rate, p),
        "yes" if g.low_volume else "no",
    ]


def _speed_cells(g: GroupMeasures, p: RuleParams, group: str) -> list[str]:
    t = g.totals
    median = "n/a" if g.median_half_days is None else half_days_text(g.median_half_days)
    return [
        _n(t.paid_orders),
        median,
        _days(g.max_days),
        _rate(g.on_time, p),
        _n(t.unpaid_past_grace),
    ]


def _exposure_cells(g: GroupMeasures, p: RuleParams, group: str) -> list[str]:
    t = g.totals
    return [*(_n(count) for _, count in t.unresolved), *_parts(t.owed), *_parts(t.held)]


def _ageing_cells(g: GroupMeasures, p: RuleParams, group: str) -> list[str]:
    t = g.totals
    return [
        *(_n(v) for v in t.ageing_owed_vnd),
        _days(t.oldest_owed_days),
        *(_n(v) for v in t.ageing_held_vnd),
        _days(t.oldest_held_days),
    ]


def _overview_cells(g: GroupMeasures, p: RuleParams, group: str) -> list[str]:
    t = g.totals
    return [
        *_parts(t.earned, with_contractual=False),
        _n(t.received_vnd),
        _n(t.matched.orders),
        _n(t.matched.amount.total_vnd),
        _n(t.on_the_way.orders),
        _n(t.on_the_way.amount.total_vnd),
        _n(t.needs_action.orders),
        _n(t.needs_action.amount.total_vnd),
        _n(t.not_assessed.orders),
    ]


_LABELS = ("PROJECTION", "ASSUMED_CARD_RAIL", "CONFLICTING_EVIDENCE", "REPORTING_CONVENTION")
_PART_SUFFIXES = ("", " contractual", *(f" {label}" for label in _LABELS))
_PAIRED = ("Payment fee", "Commission", "Withholding", "Shipping", "Penalties", "Total")


def _bucket_names(p: RuleParams) -> list[str]:
    uppers = p.ageing_bucket_upper_days.value
    names = [f"{0 if i == 0 else uppers[i - 1] + 1}-{upper}" for i, upper in enumerate(uppers)]
    return [*names, f"{uppers[-1] + 1}+"]


def _ageing_columns(p: RuleParams) -> tuple[str, ...]:
    names = _bucket_names(p)
    return (
        *(f"Owed {b}" for b in names),
        "Oldest owed (days)",
        *(f"Held {b}" for b in names),
        "Oldest held (days)",
    )


_TABLES: tuple[
    tuple[str, tuple[str, ...] | Callable[[RuleParams], tuple[str, ...]], Cells], ...
] = (
    (
        "## 1. Orders and match rates",
        ("Orders", "In transit", "Not assessed", "Due", "Money matched", "Fully matched"),
        _orders_cells,
    ),
    (
        "## 2. Deductions (breakdowns over paid orders)",
        (
            "Paid orders",
            *(f"{name} {how}" for name in _PAIRED for how in ("taken", "by contract")),
            "By contract on an assumed card rail",
            "Second-capture fees (all orders)",
            "Other deductions (all orders)",
            "Period costs (not per order)",
        ),
        _deduction_cells,
    ),
    (
        "## 3. Fee rates (settled orders)",
        (
            "Settled orders",
            "Gross receivable",
            "Effective fee",
            "Contract fee",
            "Total deduction rate",
            "Low volume",
        ),
        _fee_cells,
    ),
    (
        "## 4. Settlement speed",
        ("Paid orders", "Median days", "Max days", "On time", "Unpaid past grace"),
        _speed_cells,
    ),
    (
        "## 5. Unresolved and open exposure",
        (
            "LOSS",
            "EXCESS",
            "BOOKKEEPING",
            "DELAY",
            *(f"{pile}{part}" for pile in ("Owed", "Held") for part in _PART_SUFFIXES),
        ),
        _exposure_cells,
    ),
    (
        "## 6. Ageing",
        _ageing_columns,
        _ageing_cells,
    ),
    (
        "## 7. Overview",
        (
            "Earned",
            *(f"Earned {label}" for label in _LABELS),
            "Received",
            "Matched orders",
            "Matched amount",
            "On the way orders",
            "On the way amount",
            "Needs action orders",
            "Needs action amount",
            "Not assessed orders",
        ),
        _overview_cells,
    ),
)

_CREDIT_COLUMNS = (
    "Sales credits",
    "Refund batches",
    "Chargebacks",
    "Bank interest",
    "Owner top-ups",
    "Other credits",
)


def _scopes(
    m: DatasetMeasures,
) -> list[tuple[str, MeasureTotals, Mapping[str, MeasureTotals], Mapping[str, MeasureTotals]]]:
    scopes = [("ALL", m.total, m.by_channel, m.by_provider)]
    scopes += [(x.merchant_id, x.total, x.by_channel, x.by_provider) for x in m.merchants]
    return scopes


def _group_rows(m: DatasetMeasures, p: RuleParams, cells: Cells) -> list[list[str]]:
    rows: list[list[str]] = []
    for scope, total, by_channel, by_provider in _scopes(m):
        groups = [("all", "ALL", total)]
        groups += [("channel", key, by_channel[key]) for key in sorted(by_channel)]
        groups += [("provider", key, by_provider[key]) for key in sorted(by_provider)]
        for group, key, totals in groups:
            rows.append([scope, group, key, *cells(group_measures(key, totals, p), p, group)])
    return rows


def _credit_cells(c: Credits) -> list[str]:
    return [
        _n(c.sales_credits_vnd),
        _n(c.refund_batches_vnd),
        _n(c.chargebacks_vnd),
        _n(c.bank_interest_vnd),
        _n(c.owner_topups_vnd),
        _n(c.other_credits_vnd),
    ]


def _cash_repeat_note(m: DatasetMeasures) -> list[str]:
    """The sentence under the overview table on the cash its totals count twice, if any."""
    repeats = [(x.merchant_id, x.cash_repeat_vnd) for x in m.merchants if x.cash_repeat_vnd]
    if not repeats:
        return []
    named = "; ".join(f"{merchant_id} {_n(amount)}" for merchant_id, amount in repeats)
    return [
        "",
        f"Earned and Received each count VND {_n(sum(amount for _, amount in repeats))} of cash "
        f"twice ({named}): the order that reports a short cash day carries the whole day's cash, "
        "and the day's other cash orders keep their own. Needs action amount, the exposure in "
        "section 5 and period revenue are not affected.",
    ]


def figures_markdown(m: DatasetMeasures, p: RuleParams) -> str:
    buckets = _bucket_names(p)
    minimum = p.measure_min_sample_orders.value
    lines = [
        "# REVIA figures",
        "",
        "Generated by `mra figures` from the data package. Do not edit by hand. Definitions: "
        "`docs/proposal/architecture.md` section 6.",
        "",
        *_table(
            ("Item", "Value"),
            (
                ("Data checksum (sha256 of data/_manifest.json)", m.data_checksum),
                ("Rules version", RULES_VERSION),
                ("Run id", m.run_id),
                ("Cut-off date", p.cutoff_date.value.isoformat()),
                (
                    "Minimum sample",
                    f"{minimum} orders in a rate's sample; {minimum} settled orders for a row's "
                    "low volume",
                ),
                ("Ageing buckets", f"{', '.join(buckets)} days"),
                ("Recommendation version", RECOMMEND_VERSION),
                ("VPBank reference digest", packaged_reference().digest),
            ),
        ),
        "",
        "Money is whole VND. A rate is written `numerator/denominator = percent`, the percent "
        "rounded half up to two decimals; `n/a` when the denominator is 0; `(low)` after a rate "
        "whose sample is below the minimum. A figure resting on a label names it in its column.",
    ]
    scope_columns = ("Scope", "Group", "Key")
    for heading, columns, cells in _TABLES:
        names = columns(p) if callable(columns) else columns
        lines += ["", heading, "", *_table((*scope_columns, *names), _group_rows(m, p, cells))]
    lines += _cash_repeat_note(m)
    credit_rows = [
        [scope, "all", "ALL", *_credit_cells(credits)]
        for scope, credits in (
            [("ALL", m.credits)] + [(x.merchant_id, x.credits) for x in m.merchants]
        )
    ]
    lines += [
        "",
        "## 8. Credits (merchant level)",
        "",
        *_table((*scope_columns, *_CREDIT_COLUMNS), credit_rows),
        "",
        "## 9. Channel recommendation (rules only)",
        "",
        *_table((*scope_columns, *_RECOMMENDATION_COLUMNS), _recommendation_rows(m)),
    ]
    return "\n".join(lines) + "\n"


_KINDS = tuple(VerdictKind)
_RECOMMENDATION_COLUMNS = ("Verdict", "Rule", *(str(kind) for kind in _KINDS))


def _kind_cells(kind: VerdictKind | None, count: int = 1) -> list[str]:
    return [_n(count if kind is k else 0) for k in _KINDS]


def _recommendation_rows(m: DatasetMeasures) -> list[list[str]]:
    """One row per merchant, then its channels; then the totals and one row per rule. The
    merchant's counts are its listed channels; its own verdict (a separate account) is shown in
    the Verdict and Rule columns and counted in the rule's row only."""
    rows: list[list[str]] = []
    kind_totals = [0] * len(_KINDS)
    rule_counts = dict.fromkeys(Rule, 0)
    for rec in m.recommendations:
        kinds = [RULE_KIND[v.chosen.rule] for v in rec.verdicts]
        own = rec.merchant_verdicts[0].chosen.rule if rec.merchant_verdicts else None
        rows.append(
            [
                str(rec.merchant_id),
                "all",
                "ALL",
                "-" if own is None else str(RULE_KIND[own]),
                "-" if own is None else str(own),
                *[_n(kinds.count(k)) for k in _KINDS],
            ]
        )
        for v in rec.verdicts:
            kind = RULE_KIND[v.chosen.rule]
            rows.append(
                [
                    str(rec.merchant_id),
                    "channel",
                    v.channel,
                    str(kind),
                    str(v.chosen.rule),
                    *_kind_cells(kind),
                ]
            )
            rule_counts[v.chosen.rule] += 1
            kind_totals[_KINDS.index(kind)] += 1
        if own is not None:
            rule_counts[own] += 1
    rows.append(["ALL", "all", "ALL", "-", "-", *[_n(n) for n in kind_totals]])
    for rule, count in rule_counts.items():
        kind = RULE_KIND[rule]
        rows.append(["ALL", "rule", str(rule), str(kind), str(rule), *_kind_cells(kind, count)])
    return rows


def rules_markdown(p: RuleParams) -> str:
    lines = [
        "# REVIA rule parameters",
        "",
        "Generated by `mra figures` from `backend/src/mra/core/params.py`. Do not edit by hand. "
        "`GET /api/reference/rules` serves the same rows.",
        "",
        f"Rules version: `{RULES_VERSION}`",
        "",
        f"Recommendation version: `{RECOMMEND_VERSION}`",
        "",
        *_table(
            ("Key", "Value", "Kind", "Source"),
            (
                (key, value, kind.name, source)
                for key, value, kind, source in (
                    *parameter_rows(p),
                    *parameter_rows(DEFAULT_RECOMMEND_PARAMS),
                    *parameter_rows(DEFAULT_CREDIT_PARAMS),
                )
            ),
        ),
    ]
    return "\n".join(lines) + "\n"


def write_figures(out: Path, figures: str, rules: str) -> None:
    """Create the folder and replace `figures.md` and `rules.md` whole; see `write_texts`."""
    write_texts(out, (("figures.md", figures), ("rules.md", rules)))


def write_texts(out: Path, texts: Sequence[tuple[str, str]]) -> None:
    """Create the folder and replace each named file whole; every text is already built.

    A folder or a file that is a symbolic link, or a target that is not a plain file, is refused
    (`OSError`). Each text goes to a temporary file in the folder first; only when all are written
    are they moved onto their names, so a failure leaves the old files as they were.
    """
    if out.is_symlink():
        raise OSError(f"{out} is a symbolic link")
    for name, _ in texts:
        target = out / name
        if target.is_symlink() or (target.exists() and not target.is_file()):
            raise OSError(f"{target} is not a plain file")
    out.mkdir(parents=True, exist_ok=True)
    mask = os.umask(0)
    os.umask(mask)
    temporaries: list[tuple[Path, Path]] = []
    try:
        for name, text in texts:
            descriptor, temporary_name = tempfile.mkstemp(
                dir=out, prefix=f".{name}.", suffix=".tmp"
            )
            temporaries.append((Path(temporary_name), out / name))
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
                # `mkstemp` makes the file private (0600); give it the mode a plain `open` would.
                os.fchmod(handle.fileno(), 0o666 & ~mask)
                handle.write(text)
                handle.flush()
        for temporary, target in temporaries:
            os.replace(temporary, target)
    finally:
        for temporary, _ in temporaries:
            temporary.unlink(missing_ok=True)
