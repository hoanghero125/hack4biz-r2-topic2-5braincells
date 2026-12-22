"""Command line: `mra forecast`, `mra assess`, `mra check`, `mra serve`, `mra openapi` and
`mra audit verify`, `mra audit controls`, `mra agent smoke`, `mra agent run`,
`mra agent rules-only`, `mra agent eval`, `mra agent cases` and `mra agent controls`."""

import argparse
import contextlib
import csv
import io
import json
import os
import sqlite3
import sys
import tempfile
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING

from mra.core.forecast import Forecast, Label, forecast_scope
from mra.core.loader import Dataset, DatasetError, load_dataset, load_practice_set
from mra.core.match import match_scope
from mra.core.params import DEFAULT_AGENT_PARAMS, DEFAULT_PARAMS, MICROCENTS_PER_CENT
from mra.core.pipeline import MerchantFindingKind, run_all, run_identity, run_merchant
from mra.core.policy import decide
from mra.core.policy_draft import format_day
from mra.core.policy_types import ProposalPlan, Wait
from mra.core.records import MerchantId, OrderId
from mra.core.sizing import MoneyLabel
from mra.env import load_env_file
from mra.figures import (
    dataset_measures,
    figures_markdown,
    rules_markdown,
    unsafe_column,
    write_figures,
    write_texts,
)
from mra.proposals import (
    SYSTEM_ACTOR,
    CreationReport,
    DecisionRefused,
    close_claims_with_credit,
    create_proposals,
    decisions_of,
)
from mra.workflow import (
    Actor,
    ChainHead,
    DatabaseUnavailable,
    InvalidInput,
    NotAWorkflowDatabase,
    TrailEvent,
    WorkflowError,
    WorkflowStore,
    default_db_path,
    verify_file,
    verify_file_with_trail,
)

if TYPE_CHECKING:
    from mra.agent.client import AnthropicClient
    from mra.batch.run import BatchReport, BatchSettings

EXIT_OK = 0
EXIT_GATE_FAILED = 1
EXIT_NO_DATA = 2
EXIT_CANNOT_WRITE = 3
EXIT_NO_MODEL = 4
EXIT_INCOMPLETE = 5  # a run stopped early or a case failed for a reason a later run can fix
KEY_VARIABLE = "ANTHROPIC_API_KEY"
# Variables the SDK or its HTTP library reads that send the request elsewhere, write it to a log
# (with the key), or trust another certificate authority, so that a third party could read it.
REDIRECTING_VARIABLES = (
    "ANTHROPIC_LOG",
    "ANTHROPIC_BASE_URL",
    "HTTPS_PROXY",
    "https_proxy",
    "HTTP_PROXY",
    "http_proxy",
    "ALL_PROXY",
    "all_proxy",
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
)
FORECAST_COLUMNS = (
    "order_id",
    "merchant_id",
    "contractual_net_vnd",
    "expected_payout_date",
    "reason",
    "labels",
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mra", description="Merchant revenue assurance")
    sub = parser.add_subparsers(dest="command", required=True)
    forecast = sub.add_parser("forecast", help="write contractual net and expected date per order")
    forecast.add_argument("--out", required=True, type=Path, help="CSV file to write")
    forecast.add_argument("--data", type=Path, help="data package folder (default: MRA_DATA_DIR)")
    check = sub.add_parser("check", help="compare the forecast with the practice set")
    check.add_argument("--data", type=Path, help="data package folder (default: MRA_DATA_DIR)")
    serve = sub.add_parser("serve", help="serve the HTTP API")
    serve.add_argument("--reload", action="store_true", help="restart when the code changes")
    serve.add_argument("--host", default="127.0.0.1", help="address to listen on")
    serve.add_argument("--port", default=8000, type=int, help="port to listen on")
    assess = sub.add_parser("assess", help="write one assessment row per order and print a summary")
    assess.add_argument("--out", required=True, type=Path, help="CSV file to write")
    assess.add_argument("--data", type=Path, help="data package folder (default: MRA_DATA_DIR)")
    figures = sub.add_parser("figures", help="write the figures and the rule parameters as text")
    figures.add_argument("--out", required=True, type=Path, help="folder to write into")
    figures.add_argument("--data", type=Path, help="data package folder (default: MRA_DATA_DIR)")
    document = sub.add_parser(
        "prompt-document", help="write the prompt engineering document, built from the code"
    )
    document.add_argument("--out", required=True, type=Path, help="folder to write into")
    openapi = sub.add_parser("openapi", help="write the OpenAPI document")
    openapi.add_argument("--out", required=True, type=Path, help="JSON file to write")
    proposals = sub.add_parser("proposals", help="work with the proposed actions")
    proposals_sub = proposals.add_subparsers(dest="proposals_command", required=True)
    create = proposals_sub.add_parser(
        "create", help="store the actions the policy proposes for every merchant"
    )
    create.add_argument("--data", type=Path, help="data package folder (default: MRA_DATA_DIR)")
    create.add_argument(
        "--db", type=Path, help="database file (default: MRA_DB_PATH, else var/mra.sqlite3)"
    )
    audit = sub.add_parser("audit", help="work with the audit trail")
    audit_sub = audit.add_subparsers(dest="audit_command", required=True)
    verify = audit_sub.add_parser("verify", help="check the audit chain of the workflow database")
    verify.add_argument(
        "--db", type=Path, help="database file (default: MRA_DB_PATH, else var/mra.sqlite3)"
    )
    verify.add_argument(
        "--expect",
        type=_chain_head,
        metavar="SEQUENCE:HASH",
        help="a head printed or exported earlier; the trail must still hold it"
        " (with --merchant: a position and hash from that merchant's own trail)",
    )
    verify.add_argument(
        "--merchant",
        metavar="MERCHANT_ID",
        help="check --expect against this merchant's own trail instead of the whole database",
    )
    counted = audit_sub.add_parser(
        "controls",
        help="count the controls over every proposal, on a new temporary database",
    )
    counted.add_argument("--data", type=Path, help="data package folder (default: MRA_DATA_DIR)")
    counted.add_argument("--out", required=True, type=Path, help="folder to write into")
    agent = sub.add_parser("agent", help="work with the investigating agent")
    agent_sub = agent.add_subparsers(dest="agent_command", required=True)
    smoke = agent_sub.add_parser(
        "smoke", help="run one order once on each model tier and print the figures"
    )
    smoke.add_argument("--data", type=Path, required=True, help="data package folder")
    smoke.add_argument("--merchant", required=True, help="the merchant of the order")
    smoke.add_argument("--order", required=True, help="the order to investigate")
    smoke.add_argument(
        "--tier",
        choices=("routine", "upper", "both"),
        default="both",
        help="the tier to run: one of the two, or both (the default)",
    )
    run = agent_sub.add_parser(
        "run", help="investigate one order or a merchant's exceptions and store each case"
    )
    run.add_argument("--data", type=Path, required=True, help="data package folder")
    run.add_argument("--merchant", required=True, help="the merchant to run")
    run.add_argument("--order", help="one order; without it, every exception of the merchant")
    run.add_argument(
        "--limit",
        type=_at_least_one,
        help="start at most this many cases that need the model; run again to go on",
    )
    run.add_argument(
        "--pool",
        type=_pool_size,
        default=DEFAULT_AGENT_PARAMS.run_pool_default.value,
        help=f"cases at a time, from 1 to {DEFAULT_AGENT_PARAMS.run_pool_max.value}"
        f" (default {DEFAULT_AGENT_PARAMS.run_pool_default.value})",
    )
    run.add_argument(
        "--force", action="store_true", help="ask the model again for every case already stored"
    )
    run.add_argument(
        "--db", type=Path, help="database file (default: MRA_DB_PATH, else var/mra.sqlite3)"
    )
    rules_only = agent_sub.add_parser(
        "rules-only",
        help="store the rules' own reading of every exception that has none (no model, no key)",
    )
    rules_only.add_argument("--data", type=Path, help="data package folder (default: MRA_DATA_DIR)")
    rules_only.add_argument(
        "--db", type=Path, help="database file (default: MRA_DB_PATH, else var/mra.sqlite3)"
    )
    evaluate = agent_sub.add_parser(
        "eval", help="write the evaluation report of the stored runs (no model is called)"
    )
    evaluate.add_argument("--data", type=Path, help="data package folder (default: MRA_DATA_DIR)")
    evaluate.add_argument(
        "--db", type=Path, help="database file (default: MRA_DB_PATH, else var/mra.sqlite3)"
    )
    evaluate.add_argument("--out", required=True, type=Path, help="folder to write into")
    cases = agent_sub.add_parser(
        "cases", help="write what the agent read and answered on named orders (no model is called)"
    )
    cases.add_argument("--data", type=Path, help="data package folder (default: MRA_DATA_DIR)")
    cases.add_argument(
        "--db", type=Path, help="database file (default: MRA_DB_PATH, else var/mra.sqlite3)"
    )
    cases.add_argument("--order", required=True, action="append", help="an order; may be repeated")
    cases.add_argument("--out", required=True, type=Path, help="folder to write into")
    controls = agent_sub.add_parser(
        "controls",
        help="give the agent orders that need no action, and some exceptions three times",
    )
    controls.add_argument("--data", type=Path, help="data package folder (default: MRA_DATA_DIR)")
    controls.add_argument(
        "--results",
        required=True,
        type=Path,
        help="file of finished calls; a call in it is not made again",
    )
    controls.add_argument(
        "--budget-cents", type=_at_least_one, default=500, help="stop at this cost"
    )
    controls.add_argument(
        "--pool", type=_pool_size, default=DEFAULT_AGENT_PARAMS.run_pool_max.value
    )
    controls.add_argument("--out", required=True, type=Path, help="folder to write into")
    return parser


def _at_least_one(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError("must be a whole number") from None
    if value < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return value


def _pool_size(text: str) -> int:
    value = _at_least_one(text)
    largest = DEFAULT_AGENT_PARAMS.run_pool_max.value
    if value > largest:
        raise argparse.ArgumentTypeError(f"must be at most {largest}")
    return value


def _chain_head(text: str) -> ChainHead:
    try:
        return ChainHead.parse(text)
    except InvalidInput as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def _data_root(arg: Path | None) -> Path:
    if arg is not None:
        root = arg
    elif os.environ.get("MRA_DATA_DIR"):
        root = Path(os.environ["MRA_DATA_DIR"])
    else:
        raise DatasetError("data package not found: set MRA_DATA_DIR or pass --data")
    if not root.is_dir():
        raise DatasetError(f"data package not found: folder does not exist: {root}")
    return root


def _forecast_all(dataset: Dataset) -> list[tuple[MerchantId, Forecast]]:
    """Every order's forecast with its merchant, sorted by order id."""
    result: list[tuple[MerchantId, Forecast]] = []
    for merchant_id in dataset.merchant_ids():
        scope = dataset.scope(merchant_id)
        for forecast in forecast_scope(scope, match_scope(scope), DEFAULT_PARAMS):
            result.append((merchant_id, forecast))
    return sorted(result, key=lambda pair: pair[1].order_id)


SPREADSHEET_TRIGGERS = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(text: str) -> str:
    """Text that a spreadsheet would run as a formula gets a leading quote."""
    return "'" + text if text.startswith(SPREADSHEET_TRIGGERS) else text


def _write_forecast(dataset: Dataset, out: Path) -> int:
    rows = [
        [
            safe_cell(f.order_id),
            safe_cell(merchant_id),
            "" if f.contractual_net_vnd is None else str(f.contractual_net_vnd),
            "" if f.expected_payout_date is None else f.expected_payout_date.isoformat(),
            "" if f.reason is None else f.reason.value,
            ";".join(label.value for label in f.labels),
        ]
        for merchant_id, f in _forecast_all(dataset)
    ]
    try:
        with out.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(FORECAST_COLUMNS)
            writer.writerows(rows)
    except OSError:
        print(f"error: cannot write {out}", file=sys.stderr)
        return EXIT_CANNOT_WRITE
    return EXIT_OK


ASSESS_COLUMNS = (
    "merchant_id",
    "order_id",
    "primary_code",
    "difference_type",
    "entitlement_vnd",
    "basis",
    "money_received_vnd",
    "exposure_vnd",
    "labels",
    "always_review",
)


LABELLED_PARTS = (
    MoneyLabel.ASSUMED_CARD_RAIL,
    MoneyLabel.PROJECTION,
    MoneyLabel.CONFLICTING_EVIDENCE,
    MoneyLabel.REPORTING_CONVENTION,
    MoneyLabel.CAUSE_PENDING,
)
MERCHANT_LEVEL_NAMES = {
    MerchantFindingKind.PERIOD_COST_ADJUSTMENT: "Period cost adjustment",
    MerchantFindingKind.BANK_INTEREST: "Bank interest",
    MerchantFindingKind.BANK_FEE: "Bank fee",
    MerchantFindingKind.OWNER_TOPUP: "Owner top-up",
    MerchantFindingKind.SHORT_CASH_DAY: "Short cash day",
    MerchantFindingKind.UNEXPLAINED: "Unexplained",
}


def _number(value: int | None) -> str:
    return "" if value is None else str(value)


def _assess(dataset: Dataset, out: Path) -> int:
    """Write one row per order and print the summary (design 3.6)."""
    run = run_all(dataset, DEFAULT_PARAMS)
    rows = [
        [
            safe_cell(a.merchant_id),
            safe_cell(a.order_id),
            safe_cell(a.primary),
            a.difference_type.value,
            _number(a.entitlement_vnd),
            "" if a.basis is None else a.basis.value,
            _number(a.money_received_vnd),
            _number(a.exposure_vnd),
            ";".join(label.value for label in a.labels),
            "true" if a.always_review else "false",
        ]
        for merchant_run in run.merchant_runs.values()
        for a in merchant_run.assessments.values()
    ]
    rows.sort(key=lambda row: (row[1], row[0]))
    try:
        with out.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(ASSESS_COLUMNS)
            writer.writerows(rows)
    except OSError:
        print(f"error: cannot write {out}", file=sys.stderr)
        return EXIT_CANNOT_WRITE
    summary = run.summary
    print(f"Run {run.run_id}: {len(rows)} orders assessed")
    print("By difference type:")
    for kind, count in summary.orders_by_difference_type.items():
        print(f"  {kind.value}: {count}")
    print("By code (orders, exposure in VND):")
    for code, total in summary.by_code.items():
        print(f"  {code}: {total.orders} orders, exposure {total.exposure_vnd:,}")
    print(f"Cause pending {summary.cause_pending_count} orders")
    print(f"Not assessed {summary.not_yet_assessed_count} orders")
    print(f"Owed to merchants: VND {summary.owed_to_merchants_vnd:,}")
    print(f"Held for customers: VND {summary.held_for_customers_vnd:,}")
    print("Labelled parts of the exposure (orders, exposure in VND):")
    for label in LABELLED_PARTS:
        total = summary.by_label[label]
        print(f"  {label.value}: {total.orders} orders, exposure {total.exposure_vnd:,}")
    print("Merchant level, on no order (lines, amount in VND):")
    for item, level in summary.merchant_level.items():
        print(f"  {MERCHANT_LEVEL_NAMES[item]}: {level.items} lines, amount {level.amount_vnd:,}")
    print(f"All {len(run.implemented_codes)} catalogue codes are implemented.")
    return EXIT_OK


def _figures(dataset: Dataset, out: Path) -> int:
    """Write `figures.md` and `rules.md` into the folder; nothing is touched before both texts
    are built."""
    measures = dataset_measures(dataset, DEFAULT_PARAMS)
    figures = figures_markdown(measures, DEFAULT_PARAMS)
    rules = rules_markdown(DEFAULT_PARAMS)
    column = unsafe_column(measures)
    if column is not None:
        print(f"error: a {column} value has a character the figures refuse", file=sys.stderr)
        return EXIT_NO_DATA
    try:
        write_figures(out, figures, rules)
    except OSError:
        print(f"error: cannot write {out}", file=sys.stderr)
        return EXIT_CANNOT_WRITE
    print(f"FIGURES WRITTEN: {len(measures.merchants)} merchants, run {measures.run_id}")
    return EXIT_OK


def prompt_document_text() -> str:
    """The prompt engineering document. This module hands it the parts of `mra.batch` it reads,
    since only `mra.batch` and this module import that package."""
    # imported here for the same reason as in `_write_openapi`
    from mra.batch import case, run, smoke, stored
    from mra.prompt_document import BatchModules, prompt_document_markdown

    return prompt_document_markdown(BatchModules(case, run, smoke, stored))


def _write_prompt_document(out: Path) -> int:
    """Write `prompt-engineering.generated.md` into the folder; it needs no data package."""
    from mra.prompt_document import FILE_NAME

    text = prompt_document_text()
    try:
        write_texts(out, ((FILE_NAME, text),))
    except OSError:
        print(f"error: cannot write {out}", file=sys.stderr)
        return EXIT_CANNOT_WRITE
    print(f"PROMPT DOCUMENT WRITTEN: {FILE_NAME}")
    return EXIT_OK


def _check(dataset: Dataset, root: Path) -> int:
    forecasts: dict[OrderId, Forecast] = {f.order_id: f for _, f in _forecast_all(dataset)}
    practice = load_practice_set(root)
    mismatches: list[str] = []
    net_ok = date_ok = 0
    for row in practice:
        f = forecasts.get(row.order_id)
        if f is None:
            mismatches.append(f"MISMATCH {row.order_id}: not in the data")
            continue
        net = None if Label.ASSUMED_CARD_RAIL in f.labels else f.contractual_net_vnd
        day = f.expected_payout_date
        net_ok += net == row.contractual_net_vnd
        date_ok += day == row.expected_payout_date
        if net != row.contractual_net_vnd or day != row.expected_payout_date:
            mismatches.append(
                f"MISMATCH {row.order_id}: net {net} (expected {row.contractual_net_vnd}), "
                f"date {day} (expected {row.expected_payout_date})"
            )
    n = len(practice)
    print(f"PRACTICE SET GATE: net {net_ok} of {n}, date {date_ok} of {n}")
    for line in mismatches:
        print(line)
    return EXIT_OK if net_ok == n and date_ok == n else EXIT_GATE_FAILED


def _serve(host: str, port: int, reload: bool) -> int:
    import uvicorn  # imported here so the other commands do not load the web stack

    uvicorn.run("mra.api.app:app_from_env", factory=True, host=host, port=port, reload=reload)
    return EXIT_OK


def _write_openapi(out: Path) -> int:
    import json

    from mra.api.app import create_app  # imported here for the same reason

    text = json.dumps(create_app(None).openapi(), indent=2, ensure_ascii=False) + "\n"
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    except OSError:
        print(f"error: cannot write {out}", file=sys.stderr)
        return EXIT_CANNOT_WRITE
    return EXIT_OK


def _merchant_problem(trail: Sequence[TrailEvent], merchant: str, expect: ChainHead) -> str | None:
    """Whether the merchant's own trail still holds the head (`<position>:<hash>`): None when it
    does, otherwise what is wrong with it."""
    if expect.sequence > len(trail):
        return f"expected event is missing from the trail of merchant {merchant}; it was cut"
    if trail[expect.sequence - 1].hash != expect.hash:
        return (
            f"hash differs from the expected head in the trail of merchant {merchant};"
            " it was changed"
        )
    return None


def _audit_verify(db: Path | None, expect: ChainHead | None, merchant: str | None = None) -> int:
    path = db if db is not None else default_db_path()
    if not path.is_file():
        print(f"no workflow database at {path}")
        return EXIT_NO_DATA
    trail: list[TrailEvent] = []
    try:
        if merchant is None:
            report = verify_file(path, expect)
        else:
            report, trail = verify_file_with_trail(path, merchant)
    except DatabaseUnavailable:
        print(f"workflow database cannot be read now: {path}")
        return EXIT_NO_DATA
    except NotAWorkflowDatabase:
        print(f"not a workflow database: {path}")
        return EXIT_NO_DATA
    if report.ok and merchant is not None and expect is not None:
        problem = _merchant_problem(trail, merchant, expect)
        if problem is not None:
            print(f"AUDIT CHAIN BROKEN: {problem}")
            return EXIT_GATE_FAILED
    if report.ok:
        head = "no head" if report.head is None else f"head {report.head}"
        found = ""
        if expect is not None:
            owner = "" if merchant is None else f" in the trail of merchant {merchant}"
            found = f", expected {expect} found{owner}"
        print(f"AUDIT CHAIN OK: {report.events_checked} events, {head}{found}")
        return EXIT_OK
    where = "" if report.first_bad_sequence is None else f" at sequence {report.first_bad_sequence}"
    print(f"AUDIT CHAIN BROKEN{where}: {report.reason}")
    return EXIT_GATE_FAILED


def _audit_controls(data: Path | None, out: Path) -> int:
    """Write `control-counts.md` and `.json` (see `mra.control_counts`). The proposals are made by
    the creation command in a new database of a temporary folder; no other database is opened."""
    from mra.api.deps import actor_of
    from mra.api.engine import engine_users
    from mra.batch.run import AGENT_ACTOR
    from mra.control_counts import FILE_STEM, holds, markdown, measure

    try:
        dataset = load_dataset(_data_root(data))
    except DatasetError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_NO_DATA
    assurance = run_all(dataset, DEFAULT_PARAMS)
    people: dict[MerchantId, list[Actor]] = {m: [] for m in dataset.merchant_ids()}
    bank: list[Actor] = []
    for user in engine_users(dataset):
        actor = actor_of(user)
        if user.merchant_id is None:
            bank.append(actor)
        else:
            people[MerchantId(user.merchant_id)].append(actor)
    with tempfile.TemporaryDirectory() as folder:
        db = Path(folder) / "controls.sqlite3"
        with contextlib.redirect_stdout(io.StringIO()):
            made = _proposals_create(dataset, db)
        if made != EXIT_OK:
            return made
        report = measure(
            db,
            Path(folder) / "changed.sqlite3",
            assurance.merchant_runs,
            dataset.scope,
            people,
            bank[0],
            AGENT_ACTOR,
            assurance.run_id,
        )
    text = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    try:
        write_texts(out, ((f"{FILE_STEM}.md", markdown(report)), (f"{FILE_STEM}.json", text)))
    except OSError:
        print(f"error: cannot write {out}", file=sys.stderr)
        return EXIT_CANNOT_WRITE
    refusals = report["refusals"].values()
    print(
        f"CONTROL COUNTS WRITTEN: {report['totals']['proposals']} proposals,"
        f" {sum(k['refused'] for k in refusals)} of {sum(k['attempts'] for k in refusals)}"
        f" refused, {report['audit']['events_verified']} events verify, run {assurance.run_id}"
    )
    return EXIT_OK if holds(report) else EXIT_GATE_FAILED


def _model_client() -> "AnthropicClient | int":
    """The client of a command that pays for the model, or the exit code that refuses it. The key
    is checked here and read only by the SDK; it is never printed, nor the value of a variable that
    could send the request elsewhere. Nothing is built before every check has passed."""
    from mra.agent.client import AnthropicClient, ModelUnavailable  # the SDK is an optional extra

    for variable in REDIRECTING_VARIABLES:
        if variable in os.environ:
            print(f"error: {variable} is set; unset it to run the agent", file=sys.stderr)
            return EXIT_NO_MODEL
    if not os.environ.get(KEY_VARIABLE, "").strip():
        print(f"error: {KEY_VARIABLE} is not set or is empty", file=sys.stderr)
        return EXIT_NO_MODEL
    try:
        return AnthropicClient()
    except ModelUnavailable as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_NO_MODEL


def _agent_smoke(data: Path, merchant: str, order: str, tier: str) -> int:
    """One real investigation per tier asked for (the model is paid for). Each tier's block is
    printed as soon as that tier ends, so the figures of a paid run stay on the screen if a later
    step fails."""
    from mra.agent.types import Tier
    from mra.batch.smoke import (
        BOTH_TIERS,
        TierReport,
        render_header,
        render_tier,
        render_total,
        run_smoke,
    )
    from mra.core.pipeline import run_merchant

    client = _model_client()
    if isinstance(client, int):
        return client
    shown: list[TierReport] = []

    def show(tier: TierReport) -> None:
        if not shown:
            print(render_header(OrderId(order), MerchantId(merchant)))
        shown.append(tier)
        print(render_tier(tier), flush=True)

    try:
        scope = load_dataset(_data_root(data)).scope(MerchantId(merchant))
        report = run_smoke(
            run_merchant(scope, DEFAULT_PARAMS),
            scope,
            OrderId(order),
            client=client,
            tiers=BOTH_TIERS if tier == "both" else (Tier(tier),),
            on_tier=show,
        )
    except (DatasetError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_NO_DATA
    print(render_total(report.total_cost_usd))
    return EXIT_OK


def _usd(microcents: int) -> str:
    """Whole micro-cents as US dollars with eight decimals."""
    unit = MICROCENTS_PER_CENT * DEFAULT_AGENT_PARAMS.cents_per_dollar.value
    return f"{Decimal(microcents) / Decimal(unit):.8f}"


def _unusable_database(path: Path) -> int | None:
    """The exit code, with its message printed, when a file at `path` must not be written to: it is
    not a workflow database, or its audit chain is broken. None when there is no file yet."""
    if not path.is_file():
        return None
    try:
        checked = verify_file(path)
    except (DatabaseUnavailable, NotAWorkflowDatabase):
        print(f"error: not a workflow database, or it cannot be read now: {path}", file=sys.stderr)
        return EXIT_NO_DATA
    if not checked.ok:
        where = (
            ""
            if checked.first_bad_sequence is None
            else f" at sequence {checked.first_bad_sequence}"
        )
        print(f"error: audit chain broken{where}: {checked.reason}", file=sys.stderr)
        return EXIT_GATE_FAILED
    return None


def _agent_run(
    data: Path,
    merchant: str,
    order: str | None,
    limit: int | None,
    pool: int,
    force: bool,
    db: Path | None,
) -> int:
    """Investigate one order or a merchant's exceptions with the real model and store each case as
    it finishes (design 4.5). Prints labels and plain figures only: no text the model wrote, no
    record value, no key."""
    from mra.agent.types import InvestigationSource
    from mra.batch.case import RunRecord
    from mra.batch.run import BatchSettings as Settings
    from mra.batch.run import CaseOutcome, run_batch, select_orders

    client = _model_client()
    if isinstance(client, int):
        return client
    params = DEFAULT_AGENT_PARAMS
    try:
        dataset = load_dataset(_data_root(data))
        scope = dataset.scope(MerchantId(merchant))
        run = run_merchant(scope, DEFAULT_PARAMS)
        orders = select_orders(run, None if order is None else OrderId(order))
    except (DatasetError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_NO_DATA
    path = db if db is not None else default_db_path()
    unusable = _unusable_database(path)
    if unusable is not None:
        return unusable
    run_id = run_identity(dataset.manifest_digest, DEFAULT_PARAMS)
    settings = Settings(
        pool=pool,
        limit=limit,
        force=force,
        budget_microcents=params.run_budget_cents.value * MICROCENTS_PER_CENT,
        reserve_microcents=params.case_cost_reserve_cents.value * MICROCENTS_PER_CENT,
        stop_after_failed_cases=params.stop_after_failed_cases.value,
    )

    def run_text(each: RunRecord) -> str:
        investigation = each.investigation
        tier = "rules" if investigation.source is InvestigationSource.DETERMINISTIC else None
        label = tier or str(investigation.tier)
        text = f"{label}:{investigation.status.value}/{each.check.disposition.value}"
        return text + (" reused" if each.reused else "")

    def show(outcome: CaseOutcome) -> None:
        case = outcome.case
        runs = [*case.live_runs, *([case.rules_only] if case.rules_only is not None else [])]
        print(
            f"case {case.order_id}: shown {case.shown.value}, agreement {case.agreement.value},"
            f" runs {', '.join(run_text(each) for each in runs)},"
            f" cost USD {_usd(outcome.cost_microcents)}"
            + ("" if outcome.recorded.stored else ", unchanged"),
            flush=True,
        )

    try:
        opened = WorkflowStore(path)
    except (sqlite3.Error, OSError, WorkflowError):
        print(f"error: the workflow database cannot be opened: {path}", file=sys.stderr)
        return EXIT_NO_DATA
    with opened as store:
        report = run_batch(
            store,
            run,
            scope,
            orders,
            client=client,
            run_id=run_id,
            settings=settings,
            agent_params=params,
            on_case=show,
        )
    return _print_run_summary(report, settings)


def _agent_rules_only(data: Path | None, db: Path | None) -> int:
    """Store the rules' own reading of every exception that has no case yet, merchant by merchant,
    and print counts only. No model is asked and no key is needed. Running it again stores
    nothing."""
    from mra.batch.rules_only import store_rules_only
    from mra.core.policy_table import PolicyError

    try:
        dataset = load_dataset(_data_root(data))
    except DatasetError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_NO_DATA
    path = db if db is not None else default_db_path()
    unusable = _unusable_database(path)
    if unusable is not None:
        return unusable
    run_id = run_identity(dataset.manifest_digest, DEFAULT_PARAMS)
    try:
        opened = WorkflowStore(path)
    except (sqlite3.Error, OSError, WorkflowError):
        print(f"error: the workflow database cannot be opened: {path}", file=sys.stderr)
        return EXIT_NO_DATA
    stored = kept = not_shown = 0
    merchants = sorted(dataset.merchant_ids())
    with opened as store:
        for merchant_id in merchants:
            scope = dataset.scope(merchant_id)
            try:
                report = store_rules_only(
                    store, run_merchant(scope, DEFAULT_PARAMS), scope, run_id, SYSTEM_ACTOR
                )
            except PolicyError:
                print(f"error: policy refused an order of merchant {merchant_id}", file=sys.stderr)
                return EXIT_GATE_FAILED
            stored += report.stored
            kept += report.kept
            not_shown += report.not_shown
    print(f"Run {run_id}: {len(merchants)} merchants")
    print(f"Stored {stored} rules-only cases; {kept} exceptions already had a case")
    if not_shown:
        print(f"Not shown, because the checker did not accept the text: {not_shown}")
    return EXIT_OK


def _agent_controls(
    data: Path | None, results: Path, budget_cents: int, pool: int, out: Path
) -> int:
    """Ask what is not in the results file yet, then write `agent-controls.md` and `.json`. With
    every call in the file no model is asked and no key is needed."""
    from mra.agent_controls import compute, markdown, select
    from mra.batch.controls import ask_all, read_results

    try:
        dataset = load_dataset(_data_root(data))
    except DatasetError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_NO_DATA
    assurance = run_all(dataset, DEFAULT_PARAMS)
    asks = select(assurance.merchant_runs, dataset.scope)
    left = [ask for ask in asks if ask.key not in read_results(results)]
    if left:
        client = _model_client()
        if isinstance(client, int):
            return client
        ask_all(
            asks, assurance, dataset.scope, client, results, pool=pool, budget_cents=budget_cents
        )
    report = compute(asks, read_results(results), assurance.run_id)
    out.mkdir(parents=True, exist_ok=True)
    (out / "agent-controls.md").write_text(markdown(report), encoding="utf-8")
    (out / "agent-controls.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"calls {report['calls']} of {len(asks)}, cost USD {_usd(report['cost_microcents'])}")
    return EXIT_OK


def _agent_eval(data: Path | None, db: Path | None, out: Path) -> int:
    """Write `agent-eval.md` and `agent-eval.json` from the stored runs (design 4.10). The store is
    opened read-only, no model is asked and no key is needed. The report describes one rule run:
    it is refused when the store holds cases of another run and not every exception order of this
    one."""
    from mra.agent_eval import CoreView, EvalInput, compute, refusal, texts
    from mra.agent_eval_store import StoreUnreadable, read_store
    from mra.batch.case import EscalationReason
    from mra.batch.run import select_orders

    try:
        dataset = load_dataset(_data_root(data))
    except DatasetError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_NO_DATA
    assurance = run_all(dataset, DEFAULT_PARAMS)
    exceptions = {
        (str(merchant_id), str(order)): CoreView(
            found.assessments[order].primary, found.assessments[order].difference_type.value
        )
        for merchant_id, found in assurance.merchant_runs.items()
        for order in select_orders(found, None)
    }
    path = db if db is not None else default_db_path()
    if not path.is_file():
        print(f"error: the workflow database does not exist: {path}", file=sys.stderr)
        return EXIT_NO_DATA
    try:
        stored = read_store(path, assurance.run_id)
    except StoreUnreadable as exc:
        print(f"error: {exc}: {path}", file=sys.stderr)
        return EXIT_NO_DATA
    covered = sum(1 for key in exceptions if key in stored.latest)
    refused = refusal(assurance.run_id, stored.run_ids, len(exceptions), covered)
    if refused is not None:
        print(f"error: {refused}", file=sys.stderr)
        return EXIT_NO_DATA
    report = compute(
        EvalInput(
            assurance.run_id,
            exceptions,
            stored.latest,
            stored.earlier,
            tuple(reason.value for reason in EscalationReason),
        ),
        DEFAULT_PARAMS,
        DEFAULT_AGENT_PARAMS,
    )
    try:
        write_texts(out, texts(report, DEFAULT_AGENT_PARAMS))
    except OSError:
        print(f"error: cannot write {out}", file=sys.stderr)
        return EXIT_CANNOT_WRITE
    print(f"AGENT EVALUATION WRITTEN: {covered} of {len(exceptions)} cases, run {assurance.run_id}")
    return EXIT_OK


def _agent_cases(data: Path | None, db: Path | None, orders: Sequence[str], out: Path) -> int:
    """Write `agent-cases.md`: the stored runs of the named orders, told case by case. The store is
    opened read-only and no model is asked."""
    from mra.agent_cases import FILE_NAME, RulesView, read_runs, render
    from mra.agent_eval_store import StoreUnreadable

    try:
        dataset = load_dataset(_data_root(data))
    except DatasetError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_NO_DATA
    assurance = run_all(dataset, DEFAULT_PARAMS)
    views: dict[str, RulesView] = {}
    for merchant_id, found in assurance.merchant_runs.items():
        for order_id in found.assessments.keys() & set(orders):
            seen = found.assessments[order_id]
            decision = decide(found, order_id, DEFAULT_PARAMS)
            if isinstance(decision, ProposalPlan):
                action = "action " + ", ".join(f"`{c.kind.value}`" for c in decision.components)
            elif isinstance(decision, Wait):
                again = decision.waiting.recheck_date
                action = "wait" if again is None else f"wait, review again on {format_day(again)}"
            else:
                action = "no action"
            views[order_id] = RulesView(
                merchant_id,
                order_id,
                seen.primary or "none",
                seen.difference_type.value,
                seen.exposure_vnd,
                action,
            )
    unknown = [order for order in orders if order not in views]
    if unknown:
        print(f"error: not in the data package: {', '.join(unknown)}", file=sys.stderr)
        return EXIT_NO_DATA
    path = db if db is not None else default_db_path()
    if not path.is_file():
        print(f"error: the workflow database does not exist: {path}", file=sys.stderr)
        return EXIT_NO_DATA
    named = [views[order] for order in dict.fromkeys(orders)]
    try:
        text = render(assurance.run_id, named, read_runs(path, assurance.run_id, named))
        write_texts(out, [(FILE_NAME, text)])
    except StoreUnreadable as exc:
        print(f"error: {exc}: {path}", file=sys.stderr)
        return EXIT_NO_DATA
    except OSError:
        print(f"error: cannot write {out}", file=sys.stderr)
        return EXIT_CANNOT_WRITE
    print(f"AGENT CASES WRITTEN: {len(named)} orders, run {assurance.run_id}")
    return EXIT_OK


def _print_run_summary(report: "BatchReport", settings: "BatchSettings") -> int:
    """The counts, tokens and cost of a run, and its exit code."""
    from mra.agent.types import Tier
    from mra.batch.case import Shown
    from mra.batch.run import StopReason, service_failed

    outcomes = report.outcomes
    stored = sum(1 for o in outcomes if o.recorded.stored)
    shown = {kind: sum(1 for o in outcomes if o.case.shown is kind) for kind in Shown}
    live = [r for o in outcomes for r in o.case.live_runs]
    asked = [r for r in live if not r.reused]
    failures: dict[str, int] = {}
    for each in asked:
        failed = each.investigation.failure_class
        if failed is not None:
            failures[failed.value] = failures.get(failed.value, 0) + 1
    usage = report.usage
    for order in report.refused:
        print(f"case {order}: refused by the rules")
    print(f"run: {report.run_id}")
    print(f"merchant: {report.merchant_id}")
    print(f"selected: {report.selected}")
    print(f"refused: {len(report.refused)}")
    print(
        f"stored: {stored}, unchanged: {len(outcomes) - stored}, not started: {report.not_started}"
    )
    print("shown: " + ", ".join(f"{kind.value} {count}" for kind, count in shown.items()))
    print(
        f"runs: new routine {sum(1 for r in asked if r.investigation.tier is Tier.ROUTINE)},"
        f" new upper {sum(1 for r in asked if r.investigation.tier is Tier.UPPER)},"
        f" reused {len(live) - len(asked)},"
        f" escalated {sum(1 for o in outcomes if o.case.escalation)}"
    )
    print(
        "failures: "
        + (", ".join(f"{name} {count}" for name, count in sorted(failures.items())) or "none")
    )
    print(
        f"tokens: input {usage.input_tokens}, output {usage.output_tokens},"
        f" cache read {usage.cache_read_input_tokens},"
        f" cache write {usage.cache_creation_input_tokens}"
    )
    print(f"cost USD: {_usd(report.cost_microcents)}")
    print(
        f"budget USD: {_usd(settings.budget_microcents)},"
        f" reserve per case USD: {_usd(settings.reserve_microcents)},"
        f" over reserve: {report.over_reserve}"
    )
    print(f"stopped: {'none' if report.stopped is None else report.stopped.value}")
    print("note: cache writes are priced at the input price")
    incomplete = report.stopped in (StopReason.BUDGET, StopReason.FAILURES) or any(
        service_failed(o.case) for o in outcomes
    )
    if report.refused:
        return EXIT_NO_DATA  # a data problem: running again does not fix it
    return EXIT_INCOMPLETE if incomplete else EXIT_OK


def _proposals_create(dataset: Dataset, db: Path | None) -> int:
    """Store the proposals the policy plans, merchant by merchant, and print what was done: ids
    and counts only. Running it again on the same data stores nothing."""
    path = db if db is not None else default_db_path()
    unusable = _unusable_database(path)
    if unusable is not None:
        return unusable
    run_id = run_identity(dataset.manifest_digest, DEFAULT_PARAMS)
    reports: list[CreationReport] = []
    refusals: list[tuple[str, str, str]] = []
    closed = 0
    merchants = sorted(dataset.merchant_ids())
    try:
        opened = WorkflowStore(path)
    except (sqlite3.Error, OSError, WorkflowError):
        print(f"error: the workflow database cannot be opened: {path}", file=sys.stderr)
        return EXIT_NO_DATA
    with opened as store:
        for merchant_id in merchants:
            scope = dataset.scope(merchant_id)
            run = run_merchant(scope, DEFAULT_PARAMS)
            try:
                decisions = decisions_of(run, DEFAULT_PARAMS)
            except DecisionRefused as exc:
                print(
                    f"error: policy refused order {exc.order_id} of merchant {merchant_id}",
                    file=sys.stderr,
                )
                return EXIT_GATE_FAILED
            report = create_proposals(store, run, decisions, run_id, DEFAULT_PARAMS)
            reports.append(report)
            closed += len(close_claims_with_credit(store, scope.bank_lines, run))
            refusals += [(merchant_id, subject, error) for subject, error in report.refused]
    held = sum(len(r.held) for r in reports)
    print(f"Run {run_id}: {len(merchants)} merchants")
    created = sum(len(r.created) for r in reports)
    print(f"Created {created} proposals, {held} of them held for a determination")
    print(
        f"Superseded {sum(len(r.superseded) for r in reports)} proposals whose finding changed or"
        f" is no longer found ({sum(r.replaced for r in reports)} of them replaced)"
    )
    print(f"Already stored and unchanged: {sum(r.unchanged for r in reports)}")
    print(
        f"Not stored: {sum(r.waits for r in reports)} waits,"
        f" {sum(r.awaiting_answer for r in reports)} awaiting a person's answer,"
        f" {sum(r.deferred for r in reports)} deferred"
    )
    print(f"Closed {closed} sent claims on a matching bank credit")
    print(f"Reworded the draft of {sum(r.reworded for r in reports)} proposals awaiting a decision")
    print(f"Refused: {len(refusals)}")
    for owner, subject, error in refusals:
        print(f"  {owner} {subject}: {error}")
    return EXIT_GATE_FAILED if refusals else EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    load_env_file()
    parser = build_parser()
    args = parser.parse_args(argv)
    verifying = args.command == "audit" and args.audit_command == "verify"
    if verifying and args.merchant is not None and args.expect is None:
        parser.error("--merchant needs --expect <position>:<hash>")
    if args.command == "agent":
        if args.agent_command == "run":
            return _agent_run(
                args.data, args.merchant, args.order, args.limit, args.pool, args.force, args.db
            )
        if args.agent_command == "rules-only":
            return _agent_rules_only(args.data, args.db)
        if args.agent_command == "controls":
            return _agent_controls(args.data, args.results, args.budget_cents, args.pool, args.out)
        if args.agent_command == "cases":
            return _agent_cases(args.data, args.db, args.order, args.out)
        if args.agent_command == "eval":
            return _agent_eval(args.data, args.db, args.out)
        return _agent_smoke(args.data, args.merchant, args.order, args.tier)
    if args.command == "serve":
        return _serve(args.host, args.port, args.reload)
    if args.command == "openapi":
        return _write_openapi(args.out)
    if args.command == "prompt-document":
        return _write_prompt_document(args.out)
    if args.command == "audit" and args.audit_command == "controls":
        return _audit_controls(args.data, args.out)
    if args.command == "audit":
        return _audit_verify(args.db, args.expect, args.merchant)
    try:
        root = _data_root(args.data)
        dataset = load_dataset(root)
        if args.command == "proposals":
            return _proposals_create(dataset, args.db)
        if args.command == "forecast":
            return _write_forecast(dataset, args.out)
        if args.command == "assess":
            return _assess(dataset, args.out)
        if args.command == "figures":
            return _figures(dataset, args.out)
        return _check(dataset, root)
    except DatasetError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_NO_DATA


if __name__ == "__main__":
    sys.exit(main())
