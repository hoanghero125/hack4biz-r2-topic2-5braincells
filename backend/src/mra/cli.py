"""Command line: `mra forecast` and `mra check`."""

import argparse
import csv
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from mra.core.forecast import Forecast, Label, forecast_scope
from mra.core.loader import Dataset, DatasetError, load_dataset, load_practice_set
from mra.core.match import match_scope
from mra.core.params import DEFAULT_PARAMS
from mra.core.records import MerchantId, OrderId

EXIT_OK = 0
EXIT_GATE_FAILED = 1
EXIT_NO_DATA = 2
EXIT_CANNOT_WRITE = 3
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
    return parser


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


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        root = _data_root(args.data)
        dataset = load_dataset(root)
        if args.command == "forecast":
            return _write_forecast(dataset, args.out)
        return _check(dataset, root)
    except DatasetError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_NO_DATA


if __name__ == "__main__":
    sys.exit(main())
