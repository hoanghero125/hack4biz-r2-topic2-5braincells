"""The casebook: what the agent read, considered and answered on named orders, as text.

It is written from the stored runs, opened read-only, and calls no model. The agent writes the name
of a fact in braces and never a figure; the value printed here is the one stored with the run for
that name. A run the checker refused is listed with the rules that refused it and no text, because
its text is not stored.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from mra.agent_eval_store import StoreUnreadable, connect
from mra.core.calendar import local_time
from mra.core.names import accounting_words, name_codes
from mra.core.policy_draft import format_day, format_vnd
from mra.guard.checker import Agreement, Disposition, Rule
from mra.workflow import ProposalSource

FILE_NAME = "agent-cases.md"
_MARKER = re.compile(r"\{\{([^{}]+)\}\}")
# Words that already say which way the money went, right before an amount: the minus is dropped
# there, as the case screen does (`SAYS_DIRECTION` in `frontend/src/screens/case/RefText.tsx`).
_SAYS_DIRECTION = re.compile(
    r"(?:(?:excess|extra|surplus|shortfall|shortage|penalty|debit|fee|refund|commission|withholding)"
    r"(?: line| amount| net)?(?: of)?|short by|below the expected cash by|debited|took|deducted)"
    r"\s+$",
    re.IGNORECASE,
)
_MICROCENTS_PER_USD = Decimal(100_000_000)
_CENTS = Decimal("0.0001")
_LANGS = (("en", "In English"), ("vi", "In Vietnamese"))
_VERDICT = {"SUPPORTED": "Supported", "REJECTED": "Ruled out", "UNRESOLVED": "Left open"}
_NOTHING = "-"
_NAMED = {
    Agreement.AGREE: "the same cause as the rules",
    Agreement.PARTIAL: "a cause the rules hold beside the first one",
    Agreement.DISAGREE: "another cause than the rules",
    Agreement.NO_OPINION: "no cause it was sure of",
}
# What an answer did when each rule of the checker fired on it.
RULE_WORDS = {
    Rule.C1: "did not fit the schema or the order",
    Rule.C2: "named a fact that is not in the records it was given",
    Rule.C3: "wrote a figure itself instead of naming the fact",
    Rule.C4: "acted on money that is only waiting",
    Rule.C5: "drafted an action the policy does not allow here, or left out a required one",
    Rule.C6: "contacted a customer the policy says not to contact",
    Rule.C7: "named another owner team than the rules",
    Rule.C8: "used a character or a contact detail a message may not hold",
    Rule.C9: "cited a record of another merchant",
    Rule.C10: "gave too few causes or too little evidence",
    Rule.C11: "used wording that calls money a loss, a debt to collect or a provision",
}

Json = Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class RulesView:
    """What the rules found and decided for one order, as the casebook states it."""

    merchant_id: str
    order_id: str
    cause: str
    difference: str
    exposure_vnd: int | None
    decision: str


@dataclass(frozen=True, slots=True)
class StoredRun:
    source: ProposalSource
    model: str | None
    seconds: int
    cost_microcents: int
    text_replaced: bool
    disposition: Disposition
    agreement: Agreement
    outcomes: Mapping[str, str]
    issues: tuple[tuple[Rule, str], ...]
    failure: str | None
    calls: tuple[tuple[str, tuple[str, ...]], ...]
    result: Json | None
    values: Mapping[str, str]


def _value(kind: str | None, value: object) -> str:
    if value is None:
        return "none"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, int):
        return format_vnd(value, "en") if kind == "vnd" else str(value)
    text = str(value)
    if kind == "date":
        return format_day(date.fromisoformat(text))
    if kind == "datetime":
        at = local_time(datetime.fromisoformat(text))
        return f"{format_day(at.date())} {at:%H:%M}"
    return text


def _finding_value(name: str, value: object) -> str:
    if name.endswith("_vnd"):
        return _value("vnd", value)
    return _value("date" if isinstance(value, str) else None, value)


def _run(row: sqlite3.Row, finding: Json) -> StoredRun:
    took = datetime.fromisoformat(row["completed_at"]) - datetime.fromisoformat(row["started_at"])
    values = {
        fact["reference"]: _value(fact["value_type"], fact["value"])
        for fact in json.loads(row["facts"] or "[]")
    }
    values |= {f"finding.{name}": _finding_value(name, value) for name, value in finding.items()}
    return StoredRun(
        source=ProposalSource(row["source"]),
        model=row["model_served"],
        seconds=int(took.total_seconds()),
        cost_microcents=row["cost_microcents"],
        text_replaced=bool(row["text_replaced"]),
        disposition=Disposition(row["disposition"]),
        agreement=Agreement(row["agreement"]),
        outcomes=json.loads(row["outcomes"]),
        issues=tuple((Rule(rule), code) for rule, _, code in json.loads(row["issues"])),
        failure=row["failure_class"],
        calls=tuple(
            (step["tool_name"], tuple(step["record_ids"]))
            for step in json.loads(row["steps"])
            if step["kind"] == "TOOL_CALL"
        ),
        result=None if row["result"] is None else json.loads(row["result"]),
        values=values,
    )


def read_runs(
    path: Path, run_id: str, orders: Sequence[RulesView]
) -> dict[str, tuple[StoredRun, ...]]:
    """The runs of the latest stored case of each order, in the order they were made; an order the
    agent was not asked about is absent."""
    try:
        connection = connect(path)
        try:
            found: dict[str, tuple[StoredRun, ...]] = {}
            for order in orders:
                case = connection.execute(
                    "SELECT case_id, finding_facts FROM investigation_cases WHERE run_id = ? AND"
                    " merchant_id = ? AND order_id = ? ORDER BY recorded_at DESC, rowid DESC",
                    (run_id, order.merchant_id, order.order_id),
                ).fetchone()
                if case is None:
                    continue
                rows = connection.execute(
                    "SELECT r.text_replaced, r.disposition, r.agreement, r.outcomes, r.issues,"
                    " i.source, i.model_served, i.started_at, i.completed_at, i.cost_microcents,"
                    " i.failure_class, i.steps, i.result, i.facts"
                    " FROM investigation_case_runs r JOIN investigations i"
                    " ON i.merchant_id = r.merchant_id AND i.investigation_id = r.investigation_id"
                    " AND i.attempt = r.attempt WHERE r.case_id = ? ORDER BY r.position",
                    (case["case_id"],),
                ).fetchall()
                finding = json.loads(case["finding_facts"])
                found[order.order_id] = tuple(_run(row, finding) for row in rows)
            return found
        finally:
            connection.close()
    except (sqlite3.Error, ValueError, KeyError, TypeError) as error:
        raise StoreUnreadable(f"the stored runs cannot be read ({type(error).__name__})") from error


def _filled(text: str, values: Mapping[str, str], lang: str, unsigned: bool = False) -> str:
    """`text` with each named fact written as its value, the way the case screen shows it; a letter
    (`unsigned`) prints every amount without its sign."""
    named = name_codes(text, lang)
    named = accounting_words(named) if lang == "vi" else named

    def shown(marker: re.Match[str]) -> str:
        value = name_codes(values.get(marker.group(1), marker.group(0)), lang)
        directed = unsigned or _SAYS_DIRECTION.search(named[: marker.start()]) is not None
        return value.removeprefix("-") if directed else value

    return _MARKER.sub(shown, named)


def _table(head: Sequence[str], rows: Iterable[Sequence[str]]) -> list[str]:
    lines = [f"| {' | '.join(head)} |", "|" + "---|" * len(head)]
    lines += [f"| {' | '.join(cell.replace('|', '/') for cell in row)} |" for row in rows]
    return [*lines, ""]


def _evidence(references: Sequence[str], values: Mapping[str, str]) -> str:
    if not references:
        return _NOTHING
    return "<br>".join(f"`{ref}`: {values.get(ref, 'not stored')}" for ref in references)


def _usd(microcents: int) -> str:
    return f"USD {(Decimal(microcents) / _MICROCENTS_PER_USD).quantize(_CENTS)}"


def _why(run: StoredRun) -> str:
    codes: dict[Rule, Counter[str]] = {}
    for rule, code in run.issues:
        codes.setdefault(rule, Counter())[code] += 1
    return "; ".join(
        f"{RULE_WORDS[rule]} ({rule}: "
        + ", ".join(f"`{code}` in {n} place{'s' if n > 1 else ''}" for code, n in found.items())
        + ")"
        for rule, found in codes.items()
    )


def _checked(run: StoredRun) -> str:
    if run.failure is not None:
        return f"no usable answer (`{run.failure}`)"
    if run.disposition in (Disposition.REJECT, Disposition.FAILED):
        return f"refused. The answer {_why(run)}"
    passed = sum(outcome == "PASSED" for outcome in run.outcomes.values())
    unused = sum(outcome == "NOT_APPLICABLE" for outcome in run.outcomes.values())
    rules = f"{passed} rules passed, {unused} did not apply"
    if run.text_replaced:
        return f"the cause was accepted, the wording was not ({rules}). The answer {_why(run)}"
    return f"accepted ({rules})" + (f". The answer {_why(run)}" if run.issues else "")


def _answer(result: Json, values: Mapping[str, str]) -> list[str]:
    lines = ["**Causes it weighed**", ""]
    lines += _table(
        ("Cause", "What it would mean", "Verdict", "Evidence for", "Evidence against"),
        (
            (
                f"`{h['cause']}`",
                _filled(h["statement"]["en"], values, "en"),
                _VERDICT[h["status"]],
                _evidence(h["evidence_for"], values),
                _evidence(h["evidence_against"], values),
            )
            for h in result["hypotheses"]
        ),
    )
    lines += [
        f"**Its answer:** `{result['primary_cause']}`, confidence {result['confidence'].lower()}.",
        "",
        f"> {_filled(result['explanation']['en'], values, 'en')}",
        "",
    ]
    question = result["human_determination"]["question"]
    if question is not None:
        lines += [f"**What it asks a person:** {_filled(question['en'], values, 'en')}", ""]
    action = result["proposed_action"]
    parts = ", ".join(f"`{part}`" for part in action["components"])
    lines += [f"**The action it drafted:** {parts}, addressed to `{action['recipient']}`.", ""]
    if action["draft"] is not None:
        for lang, label in _LANGS:
            draft = _filled(action["draft"][lang], values, lang, unsigned=True)
            lines += [f"> *{label}:* " + draft.replace("\n", "\n> "), ""]
    return lines


def _section(order: RulesView, runs: Sequence[StoredRun]) -> list[str]:
    lines = [
        f"## {order.order_id}, {order.merchant_id}",
        "",
        f"**The rules:** `{order.cause}`, {order.difference.lower()}, exposure "
        f"{_value('vnd', order.exposure_vnd)}; {order.decision}.",
        "",
    ]
    if not runs:
        return [
            *lines,
            "**The agent was not asked.** It investigates exceptions only, and this order is not "
            "one. How it answers when it is given such orders is measured in "
            "[agent-controls.md](agent-controls.md).",
            "",
        ]
    for number, run in enumerate(runs, 1):
        if run.source is ProposalSource.DETERMINISTIC:
            lines += [
                f"### Run {number}: the rules' own text",
                "",
                "No answer of the model could be shown, so the screen shows the text the rules "
                "write, and says so.",
                "",
            ]
            continue
        lines += [
            f"### Run {number}: {run.model}, {run.seconds} s, {_usd(run.cost_microcents)}",
            "",
            "**What it read**",
            "",
            *(
                f"{n}. `{tool}`: {', '.join(f'`{r}`' for r in records) or 'no record'}"
                for n, (tool, records) in enumerate(run.calls, 1)
            ),
            "",
            f"**The checker:** {_checked(run)}.",
            "",
        ]
        if run.result is None:
            named = _NAMED.get(run.agreement)
            cause = "" if named is None else f"It named {named}. "
            lines += [f"{cause}The text of this run is not stored, so no screen can show it.", ""]
        else:
            lines += _answer(run.result, run.values)
    return lines


def _summary(runs: Sequence[StoredRun]) -> str:
    if not runs:
        return "not asked: nothing to investigate"
    asked = [run for run in runs if run.source is ProposalSource.LIVE]
    if len(asked) < len(runs):
        return f"{len(asked)} answer{'s' if len(asked) > 1 else ''} not shown, the rules' text is"
    before = len(asked) - 1
    named = _NAMED.get(asked[-1].agreement, "no cause")
    return f"{named}, " + ("after a first answer not used" if before else "at the first answer")


def render(
    run_id: str, orders: Sequence[RulesView], runs: Mapping[str, Sequence[StoredRun]]
) -> str:
    """The casebook as Markdown, in the order the orders were named."""
    lines = [
        "# What the agent did, case by case",
        "",
        "Generated by `mra agent cases` from the stored runs; no model was called to write it. "
        "Do not edit by hand.",
        "",
        f"Rule run `{run_id}`. The counts over all cases are in [agent-eval.md](agent-eval.md); "
        "the prompt, the tools and the checker's rules (C1 to C11) are in "
        "[prompt-engineering.generated.md](prompt-engineering.generated.md).",
        "",
        "How to read a case:",
        "",
        "- The agent is not told what the rules found. It reads the order through its tools, "
        "weighs the possible causes and cites the records for and against each.",
        "- It never writes a figure. It writes the name of a fact, and the code fills in the value "
        "from the record. The names are shown beside the values below.",
        "- Its answer is checked before anyone sees it. When it is refused, or disagrees with the "
        "rules, the larger model is asked once; if that fails too, the rules' own text is shown.",
        "- The amount and the date of a proposal always come from the rules, and a person decides.",
        "",
    ]
    lines += _table(
        ("Order", "The rules found", "The agent found"),
        (
            (
                f"[{o.order_id}](#{o.order_id.lower()}-{o.merchant_id.lower()})",
                f"`{o.cause}`",
                _summary(runs.get(o.order_id, ())),
            )
            for o in orders
        ),
    )
    for order in orders:
        lines += _section(order, runs.get(order.order_id, ()))
    return "\n".join(lines).rstrip("\n") + "\n"
