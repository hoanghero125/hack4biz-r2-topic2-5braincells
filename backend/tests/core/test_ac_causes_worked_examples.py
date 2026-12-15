"""The package's worked examples, parsed from `samples/worked_examples.md` (no figure is written
here), pushed through the pipeline as one-order data sets carrying the sample's amounts, the
package's own contract rows for its merchant and rail, and the records that tell its story. The
figure compared is the one the product produces. Skipped without the data package."""

import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import pytest

from mra.core.loader import load_dataset
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_all
from mra.core.sizing import BasisLabel, OrderAssessment
from tests.core.causes_support import rows
from tests.core.mini_scenarios import paid, place, unpaid
from tests.core.mini_world import Amounts, Merchant, PackageBuilder, Rate, T, pct

NOT_TESTABLE = {
    19: "the sample states the shortage and no drawer count (expected and counted cash), so the "
    "drawer figure cannot be rebuilt from it"
}

# Rows whose entitlement is by design not the contractual net: a cancelled order is entitled to
# nothing, a returned order to the net after the refund, an order with no capture to the payable.
OTHER_ENTITLEMENT = {
    7: "REFUND_NOT_SYNCED",
    17: "CANCEL_NOT_REFUNDED",
    18: "FALSE_PAYMENT_SUCCESS",
}


@dataclass(frozen=True)
class Sample:
    number: int
    code: str
    merchant: str
    channel: str
    rail: str
    a: Amounts
    payable: int
    fee: int
    commission: int
    withholding: int
    net: int
    received: int
    exposure: int


def money(text: str) -> int:
    return int(text.replace(".", "").replace("đ", ""))


def parse(text: str) -> list[Sample]:
    samples = []
    for block in re.split(r"\n## SAMPLE-", text)[1:]:
        head = re.match(r"(\d+) — (\w+)", block)
        assert head
        merchant = re.search(r"\((MCH-\d+)\), kênh (\w+), rail (\w+)", block)
        amounts = re.search(
            r"GMV ([\d.]+)đ, giảm giá shop ([\d.]+)đ, trợ giá sàn ([\d.]+)đ, ship khách trả ([\d.]+)đ, "  # noqa: E501
            r"ship shop chịu ([\d.]+)đ, khách phải trả ([\d.]+)đ",
            block,
        )
        costs = re.search(
            r"phí xử lý ([\d.]+)đ, hoa hồng ([\d.]+)đ, khấu trừ payout ([\d.]+)đ", block
        )
        end = re.search(
            r"Net theo hợp đồng (-?[\d.]+)đ\. Tiền quy về đơn trên payout/sao kê (-?[\d.]+)đ\. "
            r"Exposure (-?[\d.]+)đ",
            block,
        )
        assert merchant and amounts and costs and end
        g, dm, dp, sc, sm, payable = (money(x) for x in amounts.groups())
        samples.append(
            Sample(
                number=int(head.group(1)),
                code=head.group(2),
                merchant=merchant.group(1),
                channel=merchant.group(2),
                rail=merchant.group(3),
                a=Amounts(g, dm, dp, sc, sm),
                payable=payable,
                fee=money(costs.group(1)),
                commission=money(costs.group(2)),
                withholding=money(costs.group(3)),
                net=money(end.group(1)),
                received=money(end.group(2)),
                exposure=money(end.group(3)),
            )
        )
    return samples


def package_rates(root: Path, merchant: str) -> list[tuple[str, Rate]]:
    out = []
    for r in rows(root, "reference/merchant_provider_contracts.csv"):
        if r["merchant_id"] == merchant:
            out.append(
                (
                    r["rail_code"],
                    Rate(
                        r["rail_code"],
                        r["provider_code"],
                        r["method_code"],
                        int(r["percent_bps"]),
                        int(r["fixed_fee_vnd"]),
                        int(r["commission_bps"]),
                        int(r["payment_fee_bps"]),
                        int(r["withholding_bps"]),
                        int(r["sla_business_days"]),
                        int(r["cutoff_hour"]),
                        date.fromisoformat(r["effective_from"]),
                        date.fromisoformat(r["effective_to"]) if r["effective_to"] else None,
                    ),
                )
            )
    return out


def chosen_rate(s: Sample, rates: list[tuple[str, Rate]]) -> Rate:
    """The row of the sample's rail whose deductions are the ones the sample states."""
    candidates = [r for rail, r in rates if rail == s.rail]
    for r in candidates:
        if (
            r.fee(s.payable) == s.fee
            and s.a.commission(r) == s.commission
            and s.a.withheld(r) == s.withholding
        ):
            return r
    return candidates[0]


def start_of(r: Rate) -> datetime:
    return T(r.frm.month, r.frm.day + 5, 10) if r.frm > date(2026, 1, 1) else T(9, 8, 10)


def build(s: Sample, root: Path, dest: Path) -> str:
    """Write a one-merchant, one-order package for the sample and return the order id."""
    rates = package_rates(root, s.merchant)
    r = chosen_rate(s, rates)
    same = {
        f"{n}-{i}": x
        for i, (n, x) in enumerate(rates)
        if (x.provider, x.method) == (r.provider, r.method)
    }
    b = PackageBuilder()
    ctx: Merchant = b.merchant(
        "S", "household" if r.withholding else "company", 0, s.channel, same, merchant_id=s.merchant
    )
    a, ch, start = s.a, s.channel, start_of(r)
    net, received = s.net, s.received
    escrow = r.method == "ESCROW"
    code = s.code
    if code == "NONE":
        o, _, _ = paid(b, ctx, r, a, channel=ch, start=start)
    elif code == "IN_TRANSIT":
        o = unpaid(b, ctx, r, a, channel=ch, start=T(12, 1, 10))
    elif code == "FEE_NOT_ACCRUED":
        o, _, _ = paid(
            b, ctx, r, a, channel=ch, start=start, books={"fee": 0, "open_ar": r.fee(a.payable)}
        )
    elif code == "FEE_OVERCHARGE":
        charged = r.fee(a.payable) + (net - received)
        o, _, _ = paid(
            b,
            ctx,
            r,
            a,
            channel=ch,
            start=start,
            fee_line=charged,
            pay_fee=None if escrow else charged,
        )
    elif code == "STALE_FEE_SCHEDULE":
        old = next(x for x in same.values() if x.to is not None)
        o, _, _ = paid(
            b,
            ctx,
            r,
            a,
            channel=ch,
            start=start,
            books={"fee": old.fee(a.payable), "open_ar": r.fee(a.payable) - old.fee(a.payable)},
        )
    elif code == "SETTLEMENT_LATE":
        o = unpaid(b, ctx, r, a, channel=ch, start=start)
    elif code == "REFUND_NOT_SYNCED":
        o, pay, lines = place(b, ctx, r, a, channel=ch, start=start, status="returned")
        b.payout(ctx, r.provider, r.expected(pay.done or start), [(pay, lines)])
        b.refund(o, pay, a.payable, start.replace(day=start.day + 2))
        b.payout(
            ctx,
            r.provider,
            r.expected(start.replace(day=start.day + 3)),
            [(pay, [("refund", -a.payable)])],
        )
        b.books(o, bank=sum(x for _, x in lines))
    elif code == "COD_NOT_REMITTED":
        o = b.order(ctx, ch, start, a, r, oms=("cod_collected", "unsettled", a.payable))
        b.payment(
            o, r, status="collected_by_carrier", start=T(9, 9, 15), done=T(9, 9, 15), txn=False
        )
        b.shipment(o, r, delivered=T(9, 9, 15))
        b.books(o)
    elif code == "TRANSFER_UNMATCHED":
        o = b.order(ctx, ch, T(9, 9, 10), a, r, oms=("pending_transfer", "unsettled", 0))
        b.payment(o, r, status="pending", txn=False)
        b.books(o)
        b.bank_line(ctx, date(2026, 9, 10), a.payable, "THIRD PARTY", "TRANSFER")
    elif code == "DUPLICATE_CAPTURE":
        o = b.order(ctx, ch, start, a, r)
        p1 = b.payment(o, r)
        p2 = b.payment(o, r, start=start.replace(minute=3), done=start.replace(minute=4))
        lines = b.std_lines(o, r)
        b.payout(ctx, r.provider, r.expected(start), [(p1, lines), (p2, list(lines))])
        b.books(o, bank=net)
    elif code == "PARTIAL_PAYMENT":
        o = b.order(ctx, ch, start, a, r, oms=("partial", "partial", received))
        pay = b.payment(o, r, status="partial", amount=received, fee=0)
        b.payout(ctx, r.provider, r.expected(start), [(pay, [("sale", received)])])
        b.books(o, bank=received)
    elif code == "PLATFORM_SUBSIDY_MISSING":
        o, _, _ = paid(
            b,
            ctx,
            r,
            a,
            channel=ch,
            start=start,
            books={"invoice": a.basis + a.ship_c, "l3387": a.disc_p, "open_ar": 0},
        )
    elif code == "COMMISSION_NOT_ACCRUED":
        o, _, _ = paid(
            b,
            ctx,
            r,
            a,
            channel=ch,
            start=start,
            books={"commission": 0, "open_ar": a.commission(r)},
        )
    elif code == "PROVIDER_HOLD":
        o = unpaid(
            b,
            ctx,
            r,
            a,
            channel=ch,
            start=start,
            status="held",
            oms=("paid", "unsettled", a.payable),
        )
    elif code == "SHIPPING_OMITTED":
        o, _, _ = paid(b, ctx, r, a, channel=ch, start=start, sale=a.payable - a.ship_c)
    elif code == "CHARGEBACK":
        o, _, _ = paid(b, ctx, r, a, channel=ch, start=start)
        b.bank_line(ctx, date(2026, 10, 6), received - net, r.provider, f"CHARGEBACK {o.ref}")
    elif code == "CANCEL_NOT_REFUNDED":
        o, _, _ = paid(
            b,
            ctx,
            r,
            a,
            channel=ch,
            start=start,
            status="cancelled",
            cancelled=start.replace(hour=12),
        )
    elif code == "FALSE_PAYMENT_SUCCESS":
        o = b.order(ctx, ch, start, a, r)
        b.books(o, bank=a.payable)
    elif code == "WITHHOLDING_NOT_ACCRUED":
        o, _, _ = paid(
            b,
            ctx,
            r,
            a,
            channel=ch,
            start=start,
            books={"withholding": 0, "open_ar": a.withheld(r)},
        )
    elif code == "PAYOUT_NETTING":
        penalty = net - received
        o, _, _ = paid(
            b,
            ctx,
            r,
            a,
            channel=ch,
            start=start,
            promise=T(9, 9, 12),
            delivered=T(9, 9, 11, 40),
            attached=[("penalty", -penalty)],
            books={"open_ar": penalty},
        )
    else:  # pragma: no cover
        raise AssertionError(code)
    b.write(dest)
    return o.order_id


@pytest.fixture(scope="module")
def samples(data_root: Path) -> list[Sample]:
    parsed = parse((data_root / "samples" / "worked_examples.md").read_text(encoding="utf-8"))
    assert len(parsed) == 21
    return parsed


@pytest.fixture(scope="module")
def outcomes(
    samples: list[Sample], data_root: Path, tmp_path_factory: pytest.TempPathFactory
) -> dict[int, OrderAssessment]:
    result: dict[int, OrderAssessment] = {}
    for s in samples:
        if s.number in NOT_TESTABLE:
            continue
        dest = tmp_path_factory.mktemp(f"sample{s.number}")
        order_id = build(s, data_root, dest)
        run = run_all(load_dataset(dest), DEFAULT_PARAMS)
        result[s.number] = next(
            a for m in run.merchant_runs.values() for o, a in m.assessments.items() if o == order_id
        )
    return result


@pytest.mark.data
def test_the_examples_are_parsed_from_the_package_file(samples: list[Sample]) -> None:
    assert [s.number for s in samples] == list(range(1, 22))
    assert {s.code for s in samples} >= {
        "NONE",
        "CHARGEBACK",
        "CASH_DRAWER_SHORT",
        "PAYOUT_NETTING",
    }


@pytest.mark.data
def test_every_stated_contractual_net_is_recomputed_from_the_inputs(
    samples: list[Sample], data_root: Path
) -> None:
    wrong: list[tuple[object, ...]] = []
    for s in samples:
        r = chosen_rate(s, package_rates(data_root, s.merchant))
        parts = (
            pct(s.payable, r.percent) + pct(s.payable, r.pay_fee) + r.fixed,
            s.a.commission(r),
            s.a.withheld(r),
        )
        if (r.fee(s.payable), s.a.commission(r), s.a.withheld(r)) != (
            s.fee,
            s.commission,
            s.withholding,
        ):
            wrong.append((s.number, "deductions", parts))
        if s.a.net(r) != s.net or s.a.payable != s.payable:
            wrong.append((s.number, "net"))
    assert wrong == []


@pytest.mark.data
@pytest.mark.parametrize("number", [n for n in range(1, 22) if n not in NOT_TESTABLE])
def test_the_pipeline_reproduces_the_primary_and_the_exposure_of_a_worked_example(
    number: int, samples: list[Sample], outcomes: dict[int, OrderAssessment]
) -> None:
    s = samples[number - 1]
    a = outcomes[number]
    assert (a.primary, a.exposure_vnd) == (s.code, s.exposure)


@pytest.mark.data
def test_the_rows_left_out_of_the_entitlement_check_are_the_ones_named(
    samples: list[Sample],
) -> None:
    assert {s.number: s.code for s in samples if s.number in OTHER_ENTITLEMENT} == OTHER_ENTITLEMENT
    assert [s.code for s in samples if s.code == "TRANSFER_UNMATCHED"] == ["TRANSFER_UNMATCHED"]


@pytest.mark.data
@pytest.mark.parametrize(
    "number",
    [n for n in range(1, 22) if n not in NOT_TESTABLE and n not in OTHER_ENTITLEMENT],
)
def test_the_pipelines_entitlement_is_the_stated_contractual_net_where_the_sale_stands(
    number: int, samples: list[Sample], outcomes: dict[int, OrderAssessment]
) -> None:
    s = samples[number - 1]
    assert outcomes[number].entitlement_vnd == s.net
    if s.code == "TRANSFER_UNMATCHED":
        assert outcomes[number].basis is BasisLabel.CONTRACTUAL_NET


@pytest.mark.data
def test_twenty_of_twenty_testable_examples_reproduce_and_the_cash_example_is_listed(
    samples: list[Sample], outcomes: dict[int, OrderAssessment]
) -> None:
    testable = [s for s in samples if s.number not in NOT_TESTABLE]
    reproduced = [
        s
        for s in testable
        if (outcomes[s.number].primary, outcomes[s.number].exposure_vnd) == (s.code, s.exposure)
    ]
    assert (len(reproduced), len(testable)) == (20, 20)
    (cash,) = [s for s in samples if s.number in NOT_TESTABLE]
    assert (cash.code, cash.rail) == ("CASH_DRAWER_SHORT", "CASH")
    assert cash.net == cash.payable and cash.exposure == 20_000  # only the shortage is stated
    assert "drawer count" in NOT_TESTABLE[cash.number]
