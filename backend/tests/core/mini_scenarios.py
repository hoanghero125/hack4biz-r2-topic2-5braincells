"""The scenarios of the mini data set: one order per catalogue code, the near-misses that must not
match, orders with two problems and the calendar edges. Every `Expect` is worked out by hand and
its `arithmetic` shows the sum. Run `python -m tests.core.mini_scenarios` from `backend/` to
rewrite `tests/fixtures/mini/`."""

from collections.abc import Iterable
from datetime import date, datetime, timedelta

from tests.core.mini_world import (
    FIXTURE,
    STD,
    Amounts,
    Expect,
    Merchant,
    Ord,
    PackageBuilder,
    Pay,
    Rate,
    T,
)

Lines = list[tuple[str, int]]
DEFAULT_START = T(9, 8, 10)


def ex(
    tag: str,
    o: Ord | str,
    purpose: str,
    primary: str,
    difference: str,
    exposure: int | None,
    *,
    findings: tuple[str, ...] | None = None,
    **kw: object,
) -> Expect:
    order = o if isinstance(o, str) else o.order_id
    codes = (
        findings
        if findings is not None
        else (() if primary in ("NONE", "CAUSE_PENDING") else (primary,))
    )
    return Expect(
        tag=tag,
        order=order,
        purpose=purpose,
        primary=primary,
        findings=codes,
        difference=difference,
        exposure=exposure,
        **kw,  # type: ignore[arg-type]
    )


def place(
    b: PackageBuilder,
    ctx: Merchant,
    rate: Rate,
    a: Amounts,
    *,
    channel: str = "POS",
    start: datetime = DEFAULT_START,
    sale: int | None = None,
    fee_line: int | None = None,
    pay_fee: int | None = None,
    attached: Iterable[tuple[str, int]] = (),
    status: str = "delivered",
    cancelled: datetime | None = None,
    promise: datetime | None = None,
    delivered: datetime | None = None,
    padding: bool = False,
) -> tuple[Ord, Pay, Lines]:
    """An order and its captured payment, with the payout lines that payment brings."""
    o = b.order(
        ctx,
        channel,
        start,
        a,
        rate,
        status=status,
        cancelled=cancelled,
        promise=promise,
        delivered=delivered,
        raw_ref_padding=padding,
    )
    pay = b.payment(o, rate, fee=pay_fee)
    lines = b.std_lines(o, rate, sale=sale, fee=fee_line)
    lines.extend(attached)
    return o, pay, lines


def paid(
    b: PackageBuilder,
    ctx: Merchant,
    rate: Rate,
    a: Amounts,
    *,
    books: dict[str, int] | None = None,
    **kw: object,
) -> tuple[Ord, Pay, int]:
    """Placed, paid out on the expected date, books matching the payout unless overridden."""
    o, pay, lines = place(b, ctx, rate, a, **kw)  # type: ignore[arg-type]
    b.payout(ctx, rate.provider, rate.expected(pay.done or o.placed), [(pay, lines)])
    net = sum(x for _, x in lines)
    fields: dict[str, int] = {"bank": net}
    if kw.get("fee_line") is not None:
        fields["fee"] = int(kw["fee_line"])  # type: ignore[call-overload]
    fields.update(books or {})
    b.books(o, **fields)
    return o, pay, net


def unpaid(
    b: PackageBuilder,
    ctx: Merchant,
    rate: Rate,
    a: Amounts,
    *,
    channel: str = "POS",
    start: datetime,
    status: str = "success",
    oms: tuple[str, str, int] | None = None,
) -> Ord:
    o = b.order(ctx, channel, start, a, rate, oms=oms)
    b.payment(o, rate, status=status, start=start - timedelta(minutes=1), done=start)
    b.books(o)
    return o


def pick(*keys: str) -> dict[str, Rate]:
    return {k: STD[k] for k in keys}


def build_mini() -> PackageBuilder:
    b = PackageBuilder()
    ma = b.merchant(
        "A",
        "household",
        0,
        "POS|WEB|SHOPEE",
        pick("CASH", "VIETQR", "MOMO_OLD", "MOMO_NEW", "VNPAY", "SHOPEE_HH"),
    )
    mb = b.merchant("B", "company", 1000, "POS|WEB|TIKTOK", pick("VIETQR", "VNPAY", "TIKTOK"))
    mc = b.merchant(
        "C",
        "company",
        0,
        "POS|WEB|SHOPEE",
        pick("VIETQR", "VNPAY", "CARD_DOM", "CARD_INT", "TRANSFER", "COD", "SHOPEE_CO"),
    )
    for e in (*merchant_a(b, ma), *merchant_b(b, mb), *merchant_c(b, mc)):
        b.expect(e)
    # Bank lines that belong to no order: interest, account fees, the owner's own money.
    for m in (ma, mb, mc):
        b.bank_line(m, date(2026, 9, 1), 40_000, m.bank, "INTEREST")
        b.bank_line(m, date(2026, 10, 1), 55_000, m.bank, "INTEREST")
        b.bank_line(m, date(2026, 9, 7), -11_000, m.bank, "ACCOUNT FEE")
    b.bank_line(mb, date(2026, 9, 15), 5_000_000, mb.account_name, "CAPITAL")
    return b


def merchant_a(b: PackageBuilder, m: Merchant) -> list[Expect]:
    """A household business: VietQR, MoMo, VNPay, a marketplace, a cash drawer."""
    out: list[Expect] = []
    vietqr, vnpay = m.rate("VIETQR"), m.rate("VNPAY")
    old, new, shopee = m.rate("MOMO_OLD"), m.rate("MOMO_NEW"), m.rate("SHOPEE_HH")

    o, _, _ = paid(b, m, vietqr, Amounts(200_000))
    out.append(
        ex(
            "matched_plain",
            o,
            "paid at the contractual net, books agree",
            "NONE",
            "NONE",
            0,
            entitlement=200_000,
            received=200_000,
            basis="CONTRACTUAL_NET",
            arithmetic="VietQR fee 0: net 200,000 = payout 200,000",
        )
    )

    o, _, _ = paid(b, m, vietqr, Amounts(95_000), channel="WEB", padding=True)
    out.append(
        ex(
            "matched_padded_reference",
            o,
            "order reference padded with spaces in the order file: trimmed, still matches",
            "NONE",
            "NONE",
            0,
            entitlement=95_000,
            received=95_000,
        )
    )

    # Two marketplace orders paid in one batch that also carries a period cost with no order.
    a3 = Amounts(300_000, disc_m=20_000, disc_p=30_000, ship_m=15_000)
    o3, p3, l3 = place(b, m, shopee, a3, channel="SHOPEE", start=T(9, 8, 10))
    o4, p4, l4 = place(b, m, shopee, Amounts(200_000), channel="SHOPEE", start=T(9, 8, 11))
    b.payout(m, "SHOPEE", date(2026, 9, 10), [(p3, l3), (p4, l4)], [("adjustment", -50_000, "")])
    b.books(o3, bank=264_650)
    b.books(o4, bank=178_000)
    out.append(
        ex(
            "matched_marketplace_with_subsidy",
            o3,
            "ESCROW payment whose fee_vnd is the sum of all deductions: not an overcharge; "
            "its batch carries a period cost that belongs to no order",
            "NONE",
            "NONE",
            0,
            entitlement=264_650,
            received=264_650,
            arithmetic="basis 280,000 + subsidy 30,000 - fee 3,750 - commission 22,400 - "
            "withholding 4,200 - shipping 15,000 = 264,650",
        )
    )
    out.append(
        ex(
            "matched_fee_line_equals_withholding_line",
            o4,
            "fee line 3,000 equals the withholding line 3,000 and both are booked",
            "NONE",
            "NONE",
            0,
            entitlement=178_000,
            received=178_000,
            arithmetic="200,000 - fee 3,000 - commission 16,000 - withholding 3,000 = 178,000",
        )
    )

    o, _, _ = paid(b, m, old, Amounts(300_000), start=T(10, 14, 10))
    out.append(
        ex(
            "matched_row_ends_on_capture_day",
            o,
            "MoMo captured on 14 October: the row that ends that day (110 bps) applies",
            "NONE",
            "NONE",
            0,
            entitlement=296_700,
            received=296_700,
            arithmetic="300,000 x 110 bps = 3,300; net 296,700",
        )
    )
    o, _, _ = paid(b, m, new, Amounts(300_000), start=T(10, 15, 9))
    out.append(
        ex(
            "matched_row_starts_on_capture_day",
            o,
            "MoMo captured on 15 October: the new row (150 bps) applies",
            "NONE",
            "NONE",
            0,
            entitlement=295_500,
            received=295_500,
            arithmetic="300,000 x 150 bps = 4,500; net 295,500",
        )
    )

    o, _, _ = paid(b, m, vnpay, Amounts(120_000), start=T(11, 30, 10))
    out.append(
        ex(
            "matched_paid_inside_window",
            o,
            "captured 30 November, paid 1 December",
            "NONE",
            "NONE",
            0,
            entitlement=118_944,
            received=118_944,
            arithmetic="120,000 x 88 bps = 1,056; net 118,944",
        )
    )

    # DUPLICATE_CAPTURE: two captures three minutes apart, both paid out.
    o = b.order(m, "POS", T(9, 8, 10), Amounts(300_000), vnpay)
    p1 = b.payment(o, vnpay)
    p2 = b.payment(o, vnpay, start=T(9, 8, 10, 3), done=T(9, 8, 10, 4))
    lines = b.std_lines(o, vnpay)
    b.payout(m, "VNPAY", date(2026, 9, 9), [(p1, lines), (p2, list(lines))])
    b.books(o, bank=297_360)
    out.append(
        ex(
            "duplicate_capture",
            o,
            "two captures of one order, both paid out",
            "DUPLICATE_CAPTURE",
            "EXCESS",
            -297_360,
            entitlement=297_360,
            received=594_720,
            is_exception=True,
            arithmetic="300,000 x 88 bps = 2,640; net 297,360; received 2 x 297,360 = "
            "594,720; exposure 297,360 - 594,720 = -297,360",
        )
    )

    # STALE_FEE_SCHEDULE: charged at 150 bps (in force), booked at 110 bps (superseded).
    o, _, _ = paid(
        b, m, new, Amounts(400_000), start=T(10, 20, 10), books={"fee": 4_400, "open_ar": 1_600}
    )
    out.append(
        ex(
            "stale_fee_schedule",
            o,
            "books carry the superseded 110 bps fee",
            "STALE_FEE_SCHEDULE",
            "BOOKKEEPING",
            0,
            entitlement=394_000,
            received=394_000,
            is_exception=True,
            book_gap=1_600,
            arithmetic="400,000 x 150 bps = 6,000 charged; x 110 bps = 4,400 booked; "
            "open receivable 1,600",
        )
    )

    # FEE_NOT_ACCRUED.
    o, _, _ = paid(
        b, m, vnpay, Amounts(250_000), start=T(9, 9, 10), books={"fee": 0, "open_ar": 2_200}
    )
    out.append(
        ex(
            "fee_not_accrued",
            o,
            "fee line 2,200 equals the contract fee, booked fee is 0",
            "FEE_NOT_ACCRUED",
            "BOOKKEEPING",
            0,
            entitlement=247_800,
            received=247_800,
            is_exception=True,
            book_gap=2_200,
            arithmetic="250,000 x 88 bps = 2,200; open receivable 2,200",
        )
    )

    # REFUND_NOT_SYNCED: returned, refunded in full, books unchanged.
    o = b.order(m, "POS", T(9, 8, 10), Amounts(120_000), vietqr, status="returned")
    pay = b.payment(o, vietqr)
    b.payout(m, "VIETQR", date(2026, 9, 9), [(pay, b.std_lines(o, vietqr))])
    b.refund(o, pay, 120_000, T(9, 10, 11))
    b.payout(m, "VIETQR", date(2026, 9, 11), [(pay, [("refund", -120_000)])])
    b.books(o, bank=120_000)
    out.append(
        ex(
            "refund_not_synced",
            o,
            "returned, refunded in full, revenue and receipt still booked",
            "REFUND_NOT_SYNCED",
            "BOOKKEEPING",
            0,
            entitlement=0,
            received=0,
            basis="NET_AFTER_REFUND",
            is_exception=True,
            arithmetic="net 120,000 - refund 120,000 = 0; payout 120,000 - 120,000 = 0",
        )
    )

    # A completed refund on an order that is not returned is not deducted.
    o = b.order(m, "POS", T(9, 9, 10), Amounts(60_000), vietqr)
    pay = b.payment(o, vietqr)
    b.payout(m, "VIETQR", date(2026, 9, 10), [(pay, b.std_lines(o, vietqr))])
    b.refund(o, pay, 10_000, T(9, 10, 11))
    b.books(o, bank=60_000)
    out.append(
        ex(
            "refund_on_a_delivered_order",
            o,
            "a completed refund row on a delivered order: no clean shape, a person decides",
            "CAUSE_PENDING",
            "BOOKKEEPING",
            0,
            entitlement=60_000,
            received=60_000,
            basis="CONTRACTUAL_NET",
            always_review=True,
            is_exception=True,
            arithmetic="net 60,000 (VietQR fee 0); the refund is deducted only on a returned "
            "order; money right, no clean shape",
        )
    )

    # PARTIAL_PAYMENT.
    o = b.order(
        m, "WEB", T(9, 8, 10), Amounts(200_000), vietqr, oms=("partial", "partial", 140_000)
    )
    pay = b.payment(o, vietqr, status="partial", amount=140_000, fee=0)
    b.payout(m, "VIETQR", date(2026, 9, 9), [(pay, [("sale", 140_000)])])
    b.books(o, bank=140_000)
    out.append(
        ex(
            "partial_payment",
            o,
            "customer paid 140,000 of 200,000",
            "PARTIAL_PAYMENT",
            "LOSS",
            60_000,
            entitlement=200_000,
            received=140_000,
            basis="CONTRACTUAL_NET",
            is_exception=True,
            arithmetic="net on the full payable 200,000 (VietQR fee 0) - received 140,000",
        )
    )

    # PROVIDER_HOLD, and a hold still inside its window.
    o = unpaid(
        b,
        m,
        old,
        Amounts(180_000),
        start=T(9, 8, 10),
        status="held",
        oms=("paid", "unsettled", 180_000),
    )
    out.append(
        ex(
            "provider_hold",
            o,
            "held payment long past its projected date",
            "PROVIDER_HOLD",
            "LOSS",
            178_020,
            entitlement=178_020,
            received=0,
            basis="PROJECTED_NET",
            labels=("PROJECTION",),
            is_exception=True,
            arithmetic="180,000 x 110 bps = 1,980; projected net 178,020; expected 9 Sep, "
            "grace 10 Sep, cut-off 2 Dec",
        )
    )
    o = unpaid(
        b,
        m,
        vnpay,
        Amounts(220_000),
        start=T(11, 30, 10),
        status="held",
        oms=("paid", "unsettled", 220_000),
    )
    out.append(
        ex(
            "held_inside_window",
            o,
            "held since 30 November: expected 1 December, grace 2 December",
            "IN_TRANSIT",
            "DELAY",
            0,
            entitlement=218_064,
            received=0,
            basis="PROJECTED_NET",
            labels=("PROJECTION",),
            arithmetic="220,000 x 88 bps = 1,936; projected net 218,064",
        )
    )

    # CANCEL_NOT_REFUNDED, and cancelled and captured twice: sized once, at minus everything.
    o, _, _ = paid(
        b,
        m,
        vnpay,
        Amounts(150_000),
        start=T(9, 10, 10),
        status="cancelled",
        cancelled=T(9, 10, 12),
    )
    out.append(
        ex(
            "cancel_not_refunded",
            o,
            "cancelled after payment, no refund",
            "CANCEL_NOT_REFUNDED",
            "EXCESS",
            -148_680,
            entitlement=0,
            received=148_680,
            basis="ZERO_CANCELLED",
            is_exception=True,
            arithmetic="150,000 x 88 bps = 1,320; received 148,680; exposure 0 - 148,680",
        )
    )
    o = b.order(
        m, "POS", T(9, 10, 10), Amounts(200_000), vnpay, status="cancelled", cancelled=T(9, 10, 12)
    )
    p1 = b.payment(o, vnpay)
    p2 = b.payment(o, vnpay, start=T(9, 10, 10, 3), done=T(9, 10, 10, 4))
    lines = b.std_lines(o, vnpay)
    b.payout(m, "VNPAY", date(2026, 9, 11), [(p1, lines), (p2, list(lines))])
    b.books(o, bank=198_240)
    out.append(
        ex(
            "cancelled_and_captured_twice",
            o,
            "two problems: both findings, sized once",
            "DUPLICATE_CAPTURE",
            "EXCESS",
            -396_480,
            findings=("DUPLICATE_CAPTURE", "CANCEL_NOT_REFUNDED"),
            entitlement=0,
            received=396_480,
            basis="ZERO_CANCELLED",
            is_exception=True,
            arithmetic="200,000 x 88 bps = 1,760; one payout 198,240; two payouts 396,480; "
            "cancelled so entitlement 0; exposure -396,480 (not -198,240)",
        )
    )

    # WITHHOLDING_NOT_ACCRUED.
    o, _, _ = paid(
        b,
        m,
        shopee,
        Amounts(200_000),
        channel="SHOPEE",
        start=T(9, 9, 10),
        books={"withholding": 0, "open_ar": 3_000},
    )
    out.append(
        ex(
            "withholding_not_accrued",
            o,
            "withholding line 3,000 paid, never booked (the fee line is also 3,000)",
            "WITHHOLDING_NOT_ACCRUED",
            "BOOKKEEPING",
            0,
            entitlement=178_000,
            received=178_000,
            is_exception=True,
            book_gap=3_000,
            arithmetic="200,000 x 150 bps = 3,000; open receivable 3,000",
        )
    )

    # PAYOUT_NETTING, a penalty on a late delivery (explained), a late delivery with no penalty.
    net_a = Amounts(250_000)
    o, _, _ = paid(
        b,
        m,
        shopee,
        net_a,
        channel="SHOPEE",
        start=T(9, 10, 10),
        promise=T(9, 10, 11),
        delivered=T(9, 10, 10, 40),
        attached=[("penalty", -15_000)],
        books={"open_ar": 15_000},
    )
    out.append(
        ex(
            "payout_netting",
            o,
            "penalty 15,000 on an order delivered 20 minutes early",
            "PAYOUT_NETTING",
            "LOSS",
            15_000,
            entitlement=222_500,
            received=207_500,
            is_exception=True,
            arithmetic="250,000 - fee 3,750 - commission 20,000 - withholding 3,750 = "
            "222,500; payout 222,500 - 15,000 = 207,500",
        )
    )
    o, _, _ = paid(
        b,
        m,
        shopee,
        net_a,
        channel="SHOPEE",
        start=T(9, 11, 10),
        promise=T(9, 11, 11),
        delivered=T(9, 11, 13),
        attached=[("penalty", -15_000)],
        books={"open_ar": 0},
    )
    out.append(
        ex(
            "penalty_on_a_late_delivery",
            o,
            "the same penalty on a delivery two hours late: an explained deduction, not an "
            "exception",
            "NONE",
            "NONE",
            0,
            received=207_500,
            arithmetic="delivered 13:00, promised 11:00; entitlement is reduced by the "
            "contractual penalty, so 222,500 - 15,000 - 207,500 = 0",
        )
    )
    o, _, _ = paid(
        b,
        m,
        shopee,
        Amounts(100_000),
        channel="SHOPEE",
        start=T(9, 14, 10),
        promise=T(9, 14, 11),
        delivered=T(9, 14, 13),
    )
    out.append(
        ex(
            "late_delivery_without_penalty",
            o,
            "late marketplace delivery, no penalty line",
            "NONE",
            "NONE",
            0,
            entitlement=89_000,
            received=89_000,
            arithmetic="100,000 - fee 1,500 - commission 8,000 - withholding 1,500 = 89,000",
        )
    )

    # Cash: a short day (a tie on the largest payable) and an exact day.
    cash = m.rate("CASH")
    ids: list[Ord] = []
    for hour, gmv in ((10, 80_000), (11, 120_000), (12, 120_000)):
        c = b.order(m, "POS", T(9, 8, hour), Amounts(gmv), cash)
        b.payment(c, cash, txn=False)
        b.books(c, cash=gmv)
        ids.append(c)
    b.cash_day(m, date(2026, 9, 8), 320_000, 290_000)
    out.append(
        ex(
            "cash_day_other_order_1",
            ids[0],
            "cash order of a short day, not the largest",
            "NONE",
            "NONE",
            0,
        )
    )
    out.append(
        ex(
            "cash_day_other_order_2",
            ids[1],
            "tie on payable: not the larger order id",
            "NONE",
            "NONE",
            0,
        )
    )
    out.append(
        ex(
            "cash_drawer_short",
            ids[2],
            "the day's shortage sits on the largest payable, ties to the largest order id",
            "CASH_DRAWER_SHORT",
            "LOSS",
            30_000,
            entitlement=320_000,
            received=290_000,
            basis="DRAWER_COUNT",
            labels=("REPORTING_CONVENTION",),
            is_exception=True,
            arithmetic="expected 80,000 + 120,000 + 120,000 = 320,000; counted 290,000; "
            "shortage 30,000",
        )
    )
    for hour, gmv, tag in ((10, 50_000, "cash_exact_day_1"), (11, 70_000, "cash_exact_day_2")):
        c = b.order(m, "POS", T(9, 9, hour), Amounts(gmv), cash)
        b.payment(c, cash, txn=False)
        b.books(c, cash=gmv)
        out.append(ex(tag, c, "cash day with variance 0", "NONE", "NONE", 0))
    b.cash_day(m, date(2026, 9, 9), 120_000, 120_000)
    return out


def merchant_b(b: PackageBuilder, m: Merchant) -> list[Expect]:
    """A company with VAT: direct sales and TikTok."""
    out: list[Expect] = []
    vietqr, vnpay, tiktok = m.rate("VIETQR"), m.rate("VNPAY"), m.rate("TIKTOK")

    o, _, _ = paid(b, m, vnpay, Amounts(550_000), channel="WEB", start=T(9, 9, 10))
    out.append(
        ex(
            "matched_with_vat",
            o,
            "VAT merchant: revenue + VAT = invoice (50,000 VAT)",
            "NONE",
            "NONE",
            0,
            entitlement=545_160,
            received=545_160,
            arithmetic="550,000 x 88 bps = 4,840; net 545,160; VAT 550,000 x 1000 / 11000 = 50,000",
        )
    )

    # In transit and the calendar edges around the cut-off (2 December, Wednesday).
    for tag, start, why, gmv, net in (
        ("in_transit", T(12, 1, 10), "captured 1 December: expected 2 December", 160_000, 158_592),
        (
            "inside_window_by_the_grace_day",
            T(11, 30, 10),
            "expected 1 December, inside only through the grace day",
            90_000,
            89_208,
        ),
        (
            "in_transit_capture_at_cutoff_hour",
            T(11, 27, 17, 0, 0),
            "Friday 27 November at exactly 17:00: base day moves to Monday, expected 1 December",
            100_000,
            99_120,
        ),
        (
            "in_transit_captured_on_a_weekend",
            T(11, 28, 10),
            "Saturday 28 November: base day moves to Monday, expected 1 December",
            100_000,
            99_120,
        ),
    ):
        o = unpaid(b, m, vnpay, Amounts(gmv), start=start)
        out.append(
            ex(
                tag,
                o,
                why,
                "IN_TRANSIT",
                "DELAY",
                0,
                entitlement=net,
                received=0,
                basis="CONTRACTUAL_NET",
                arithmetic=f"{gmv:,} x 88 bps rounded half up; net {net:,}",
            )
        )
    o = unpaid(b, m, vnpay, Amounts(100_000), start=T(11, 27, 16, 59, 59))
    out.append(
        ex(
            "settlement_late_one_second_before_cutoff_hour",
            o,
            "Friday 27 November at 16:59:59: expected 30 November, grace 1 December, "
            "overdue on 2 December",
            "SETTLEMENT_LATE",
            "LOSS",
            99_120,
            entitlement=99_120,
            received=0,
            is_exception=True,
            arithmetic="100,000 x 88 bps = 880; net 99,120",
        )
    )
    o = unpaid(b, m, vnpay, Amounts(360_000), start=T(9, 8, 10))
    out.append(
        ex(
            "settlement_late",
            o,
            "captured 8 September, never paid out",
            "SETTLEMENT_LATE",
            "LOSS",
            356_832,
            entitlement=356_832,
            received=0,
            is_exception=True,
            arithmetic="360,000 x 88 bps = 3,168; net 356,832",
        )
    )

    # Holiday and weekend before the payout date.
    o, _, _ = paid(b, m, vnpay, Amounts(100_000), start=T(9, 1, 17, 30))
    out.append(
        ex(
            "matched_across_the_holiday",
            o,
            "Tuesday 1 September 17:30: after the cut-off hour, 2 September is a holiday, "
            "base day 3 September, expected 4 September",
            "NONE",
            "NONE",
            0,
            entitlement=99_120,
            received=99_120,
        )
    )
    o, _, _ = paid(b, m, vnpay, Amounts(100_000), start=T(9, 5, 11))
    out.append(
        ex(
            "matched_captured_on_a_saturday",
            o,
            "Saturday 5 September: base day Monday 7, expected Tuesday 8",
            "NONE",
            "NONE",
            0,
            entitlement=99_120,
            received=99_120,
        )
    )

    # ORDER_MAPPING_ERROR: one payment, two orders of one payable.
    oms_order = b.order(m, "POS", T(9, 8, 11), Amounts(150_000), vietqr)
    gw_order = b.order(
        m, "POS", T(9, 8, 11), Amounts(150_000), vietqr, oms=("unpaid", "unsettled", 0)
    )
    pay = b.payment(gw_order, vietqr, oms_order=oms_order.order_id)
    b.payout(m, "VIETQR", date(2026, 9, 9), [(pay, b.std_lines(gw_order, vietqr))])
    b.books(oms_order, bank=150_000)
    b.books(gw_order)
    both = ("ORDER_MAPPING_ERROR",)
    out.append(
        ex(
            "mapping_oms_linked_order",
            oms_order,
            "the payment's OMS link names this order, its gateway reference names the other",
            "ORDER_MAPPING_ERROR",
            "LOSS",
            150_000,
            findings=both,
            entitlement=150_000,
            received=0,
            basis="CUSTOMER_PAYABLE",
            labels=("CONFLICTING_EVIDENCE",),
            always_review=True,
            is_exception=True,
            arithmetic="no capture by reference, OMS paid: entitlement = payable 150,000; "
            "received 0; exposure 150,000 provisionally here",
        )
    )
    out.append(
        ex(
            "mapping_gateway_named_order",
            gw_order,
            "the gateway reference and the payout line name this order",
            "ORDER_MAPPING_ERROR",
            "BOOKKEEPING",
            0,
            findings=both,
            entitlement=150_000,
            received=150_000,
            labels=("CONFLICTING_EVIDENCE",),
            always_review=True,
            is_exception=True,
            arithmetic="net 150,000 (VietQR fee 0) = payout 150,000; exposure 0",
        )
    )

    # FEE_OVERCHARGE.
    o, _, _ = paid(b, m, vnpay, Amounts(500_000), channel="WEB", start=T(9, 9, 10), fee_line=9_400)
    out.append(
        ex(
            "fee_overcharge",
            o,
            "fee line 9,400 against a contract fee of 4,400",
            "FEE_OVERCHARGE",
            "LOSS",
            5_000,
            entitlement=495_600,
            received=490_600,
            is_exception=True,
            arithmetic="500,000 x 88 bps = 4,400; net 495,600; payout 500,000 - 9,400 = "
            "490,600; exposure 5,000",
        )
    )

    # SHIPPING_OMITTED: the payout's sale line is the payable less the customer's shipping.
    o, _, _ = paid(
        b,
        m,
        vnpay,
        Amounts(300_000, ship_c=30_000),
        channel="WEB",
        start=T(9, 10, 10),
        sale=300_000,
    )
    out.append(
        ex(
            "shipping_omitted",
            o,
            "sale line 300,000 on a payable of 330,000",
            "SHIPPING_OMITTED",
            "LOSS",
            30_000,
            entitlement=327_096,
            received=297_096,
            is_exception=True,
            arithmetic="330,000 x 88 bps = 2,904; net 300,000 + 30,000 - 2,904 = 327,096; "
            "payout 300,000 - 2,904 = 297,096",
        )
    )

    # COMMISSION_NOT_ACCRUED.
    o, _, _ = paid(
        b,
        m,
        tiktok,
        Amounts(500_000),
        channel="TIKTOK",
        start=T(9, 8, 10),
        books={"commission": 0, "open_ar": 47_500},
    )
    out.append(
        ex(
            "commission_not_accrued",
            o,
            "commission line 47,500 paid, never booked",
            "COMMISSION_NOT_ACCRUED",
            "BOOKKEEPING",
            0,
            entitlement=442_500,
            received=442_500,
            is_exception=True,
            book_gap=47_500,
            arithmetic="500,000 x 200 bps = 10,000 fee; x 950 bps = 47,500 commission; net 442,500",
        )
    )

    # FALSE_PAYMENT_SUCCESS: no payment at all, and only a failed one.
    o = b.order(m, "POS", T(9, 9, 10), Amounts(130_000), vietqr)
    b.books(o, bank=130_000)
    out.append(
        ex(
            "false_payment_success_no_payment",
            o,
            "OMS paid, no payment row, books show money",
            "FALSE_PAYMENT_SUCCESS",
            "LOSS",
            130_000,
            entitlement=130_000,
            received=0,
            basis="CUSTOMER_PAYABLE",
            is_exception=True,
            arithmetic="entitlement = customer payable 130,000; received 0",
        )
    )
    o = b.order(m, "POS", T(9, 9, 11), Amounts(90_000), vietqr)
    b.payment(o, vietqr, status="failed", fee=0, reason="TIMEOUT_AT_TERMINAL")
    b.books(o, bank=90_000)
    out.append(
        ex(
            "false_payment_success_failed_only",
            o,
            "OMS paid, only a failed payment",
            "FALSE_PAYMENT_SUCCESS",
            "LOSS",
            90_000,
            entitlement=90_000,
            received=0,
            basis="CUSTOMER_PAYABLE",
            is_exception=True,
        )
    )
    return out


def merchant_c(b: PackageBuilder, m: Merchant) -> list[Expect]:
    """A company: cash on delivery, cards, transfers and a second marketplace."""
    out: list[Expect] = []
    vnpay, cod, transfer = m.rate("VNPAY"), m.rate("COD"), m.rate("TRANSFER")
    dom, intl, shopee = m.rate("CARD_DOM"), m.rate("CARD_INT"), m.rate("SHOPEE_CO")

    # COD overdue, COD remitted, COD not yet delivered.
    start = T(9, 8, 10)
    o = b.order(m, "WEB", start, Amounts(400_000), cod, oms=("cod_collected", "unsettled", 400_000))
    b.payment(o, cod, status="collected_by_carrier", start=T(9, 9, 15), done=T(9, 9, 15), txn=False)
    b.shipment(o, cod, delivered=T(9, 9, 15))
    b.books(o)
    out.append(
        ex(
            "cod_not_remitted",
            o,
            "collected by the carrier, delivered, never remitted",
            "COD_NOT_REMITTED",
            "LOSS",
            383_000,
            entitlement=383_000,
            received=0,
            is_exception=True,
            arithmetic="400,000 x 150 bps = 6,000 + 11,000 = 17,000; net 383,000; clock = "
            "order time 8 Sep, 7 business days = 17 Sep, grace 18 Sep",
        )
    )
    o = b.order(m, "WEB", start, Amounts(300_000), cod)
    pay = b.payment(o, cod, status="collected_by_carrier", start=T(9, 9, 15), done=T(9, 9, 15))
    b.payout(m, "JNT", date(2026, 9, 17), [(pay, b.std_lines(o, cod))])
    b.shipment(o, cod, delivered=T(9, 9, 15), remitted=T(9, 17, 16))
    b.books(o, bank=284_500)
    out.append(
        ex(
            "matched_cod_remitted",
            o,
            "carrier remitted: payout equals the contractual net",
            "NONE",
            "NONE",
            0,
            entitlement=284_500,
            received=284_500,
            arithmetic="300,000 x 150 bps = 4,500 + 11,000 = 15,500; net 284,500",
        )
    )
    o = b.order(
        m,
        "WEB",
        start,
        Amounts(250_000),
        cod,
        status="in_transit",
        delivered=None,
        oms=("unpaid", "unsettled", 0),
    )
    b.payment(o, cod, status="pending", txn=False)
    b.shipment(o, cod, delivered=None)
    b.books(o)
    out.append(
        ex(
            "cod_undelivered_pending",
            o,
            "undelivered COD with a pending payment: nothing collected, no date",
            "IN_TRANSIT",
            "DELAY",
            0,
            received=0,
        )
    )

    # Cards. The chargeback order, the international-rail near-miss, the assumed rail.
    o, _, _ = paid(b, m, dom, Amounts(250_000), start=T(9, 8, 10))
    b.bank_line(m, date(2026, 10, 6), -350_000, "ONEPAY", f"CHARGEBACK {o.ref}")
    out.append(
        ex(
            "chargeback",
            o,
            "acquirer debit of payable + 100,000, tied by structure; the text names the same order",
            "CHARGEBACK",
            "LOSS",
            350_000,
            entitlement=245_600,
            received=-104_400,
            is_exception=True,
            arithmetic="250,000 x 176 bps = 4,400; net 245,600; debit -350,000 = payable "
            "250,000 + 100,000; received 245,600 - 350,000 = -104,400; exposure 350,000",
        )
    )
    o, _, _ = paid(b, m, intl, Amounts(200_000), start=T(9, 9, 10))
    out.append(
        ex(
            "matched_international_rail",
            o,
            "card fee 5,500 equals the international row",
            "NONE",
            "NONE",
            0,
            entitlement=194_500,
            received=194_500,
            labels=(),
            arithmetic="200,000 x 275 bps = 5,500; net 194,500; no assumption",
        )
    )
    o, _, _ = paid(b, m, dom, Amounts(200_000), start=T(9, 9, 11), fee_line=4_500, pay_fee=4_500)
    out.append(
        ex(
            "fee_overcharge_assumed_card_rail",
            o,
            "charged 4,500 matches neither card row: domestic row assumed",
            "FEE_OVERCHARGE",
            "LOSS",
            980,
            entitlement=196_480,
            received=195_500,
            labels=("ASSUMED_CARD_RAIL",),
            is_exception=True,
            arithmetic="200,000 x 176 bps = 3,520 (x 275 bps = 5,500); net 196,480; payout "
            "195,500; exposure 980, resting on the assumed domestic rail",
        )
    )

    # Marketplace: subsidy missing, and subsidy missing together with a fee overcharge.
    o, _, _ = paid(
        b,
        m,
        shopee,
        Amounts(400_000, disc_p=40_000),
        channel="SHOPEE",
        start=T(9, 8, 10),
        books={"invoice": 400_000, "l3387": 40_000, "open_ar": 0},
    )
    out.append(
        ex(
            "platform_subsidy_missing",
            o,
            "invoice omits the platform subsidy, 3387 holds it",
            "PLATFORM_SUBSIDY_MISSING",
            "BOOKKEEPING",
            0,
            entitlement=402_600,
            received=402_600,
            is_exception=True,
            book_gap=40_000,
            arithmetic="payable 360,000: fee 5,400; commission 400,000 x 800 bps = 32,000; "
            "net 400,000 + 40,000 - 5,400 - 32,000 = 402,600",
        )
    )
    o, _, _ = paid(
        b,
        m,
        shopee,
        Amounts(300_000, disc_p=20_000),
        channel="SHOPEE",
        start=T(9, 9, 10),
        fee_line=7_200,
        books={"invoice": 300_000, "l3387": 20_000, "open_ar": 0},
    )
    out.append(
        ex(
            "fee_overcharge_and_subsidy_missing",
            o,
            "a money cause and a book-only gap on one order: both findings kept",
            "FEE_OVERCHARGE",
            "LOSS",
            3_000,
            findings=("FEE_OVERCHARGE", "PLATFORM_SUBSIDY_MISSING"),
            entitlement=291_800,
            received=288_800,
            is_exception=True,
            arithmetic="payable 280,000: fee 4,200, commission 24,000; net 300,000 + 20,000 "
            "- 4,200 - 24,000 = 291,800; payout 320,000 - 7,200 - 24,000 = 288,800; "
            "exposure 3,000",
        )
    )

    # Bank transfers.
    def pending(gmv: int, when: datetime) -> Ord:
        o = b.order(
            m, "POS", when, Amounts(gmv), transfer, oms=("pending_transfer", "unsettled", 0)
        )
        b.payment(o, transfer, status="pending", txn=False)
        b.books(o)
        return o

    o = pending(200_000, T(9, 9, 10))
    b.bank_line(m, date(2026, 9, 10), 200_000, "THIRD PARTY", "TRANSFER")
    out.append(
        ex(
            "transfer_unmatched",
            o,
            "a pending transfer whose credit reached the bank unapplied",
            "TRANSFER_UNMATCHED",
            "BOOKKEEPING",
            0,
            received=200_000,
            is_exception=True,
            arithmetic="credit 200,000 on 10 Sep, 1 day after initiation, one candidate each "
            "way; money received 200,000 = payable; exposure 0",
        )
    )
    o = pending(150_000, T(9, 14, 10))
    b.bank_line(m, date(2026, 9, 15), 150_000, m.bank, "INTEREST")
    out.append(
        ex(
            "interest_equal_to_an_open_transfer",
            o,
            "an interest credit of the same amount is not a customer transfer: the order is "
            "still unmatched past the window",
            "CAUSE_PENDING",
            "LOSS",
            150_000,
            received=0,
            is_exception=True,
            always_review=True,
            arithmetic="no customer credit; exposure = payable 150,000, no catalogue code",
        )
    )
    o = pending(175_000, T(9, 14, 11))
    b.bank_line(m, date(2026, 9, 14), 175_000, "THIRD PARTY", "TRANSFER")
    b.bank_line(m, date(2026, 9, 15), 175_000, "OTHER PARTY", "TRANSFER")
    out.append(
        ex(
            "transfer_with_two_candidate_credits",
            o,
            "two credits of the payable inside the window: no match, a person decides",
            "CAUSE_PENDING",
            "LOSS",
            175_000,
            received=0,
            is_exception=True,
            always_review=True,
            arithmetic="two candidates: no match; exposure = payable 175,000",
        )
    )
    o = pending(120_000, T(12, 1, 10))
    out.append(
        ex(
            "transfer_pending_inside_window",
            o,
            "pending transfer initiated 1 December",
            "IN_TRANSIT",
            "DELAY",
            0,
            received=0,
        )
    )

    # A chargeback-like debit whose text names an order outside the shortlist.
    o, _, _ = paid(b, m, vnpay, Amounts(80_000), start=T(9, 10, 10))
    b.bank_line(m, date(2026, 10, 8), -777_000, "ONEPAY", f"CHARGEBACK {o.ref}")
    out.append(
        ex(
            "matched_order_named_by_an_untied_debit",
            o,
            "named in the text of a debit that no card payment fits: nothing is classified "
            "from the text",
            "NONE",
            "NONE",
            0,
            entitlement=79_296,
            received=79_296,
            arithmetic="80,000 x 88 bps = 704; net 79,296",
        )
    )
    return out


MERCHANT_LEVEL = (
    (
        "PERIOD_COST_ADJUSTMENT",
        1,
        -50_000,
        "one advertising-style line with no order reference in a SHOPEE batch of merchant A",
    ),
    (
        "BANK_INTEREST",
        7,
        435_000,
        "3 merchants x (40,000 + 55,000) = 285,000, plus the 150,000 "
        "credit equal to an open transfer order = 435,000",
    ),
    ("BANK_FEE", 3, -33_000, "3 x -11,000"),
    ("OWNER_TOPUP", 1, 5_000_000, "one credit from the account holder's own name, merchant B"),
    (
        "UNEXPLAINED",
        3,
        -427_000,
        "two customer credits that match no order (175,000 each) and one "
        "debit of -777,000 that no card payment fits: 350,000 - 777,000",
    ),
)


def readme(b: PackageBuilder) -> str:
    """The fixture's README: what every order is for and what a correct assessment of it is."""
    lines = [
        "# Mini data set",
        "",
        "A small invented data set in the data package's schema, for tests that must run without the",  # noqa: E501
        "organisers' data. Everything here is made up: three merchants (`MCH-A` a household business,",  # noqa: E501
        "`MCH-B` a VAT-registered company, `MCH-C` a company), their contracts, orders, payments,",
        "payouts, bank lines and books. No personal data: names, phones, addresses and account numbers",  # noqa: E501
        "are empty, and the few free-text cells hold neutral words. Nothing is copied from the",
        "package.",
        "",
        "The files are written by `backend/tests/core/mini_scenarios.py` (run",
        "`python -m tests.core.mini_scenarios` from `backend/`) and a test checks that the files here",  # noqa: E501
        "equal its output, so this README and the data cannot drift apart. The expected result of every",  # noqa: E501
        "order was worked out by hand with the package's rounding rule: a percentage is",
        "`(amount * bps + 5000) // 10000`. The cut-off is the end of 2 December 2026 (a Wednesday), the",  # noqa: E501
        "grace is one business day, 2 September is the one holiday.",
        "",
        "Net = seller basis + platform subsidy + customer shipping - payment fee - commission -",
        "withholding - merchant shipping. Exposure = net (the entitlement) - money received. While",
        "the cut-off is inside the window, money still due is held at 0; money received above the",
        "net shows at once as a negative exposure.",
        "",
        "## Orders",
        "",
        "| Tag | Order | Purpose | Primary | Findings | Type | Exposure | Arithmetic |",
        "|---|---|---|---|---|---|---:|---|",
    ]
    for e in sorted(b.expects, key=lambda x: x.order):
        exposure = "" if e.exposure is None else f"{e.exposure:,}"
        arithmetic = e.arithmetic.replace("|", "/")
        lines.append(
            f"| `{e.tag}` | {e.order} | {e.purpose} | {e.primary} | {', '.join(e.findings) or '-'} "
            f"| {e.difference} | {exposure} | {arithmetic} |"
        )
    lines += [
        "",
        "One order per catalogue code: every code of the catalogue is the primary of at least one order",  # noqa: E501
        "above, and `NONE` is the primary of the matched ones.",
        "",
        "## Merchant level (never spread over orders)",
        "",
        "| Kind | Lines | Amount | Source |",
        "|---|---:|---:|---|",
    ]
    for kind, count, amount, why in MERCHANT_LEVEL:
        lines.append(f"| {kind} | {count} | {amount:,} | {why} |")
    lines += [
        "",
        "## Bank lines",
        "",
        "Payout credits and one payout debit (the refund batch) link to a payout by reference. Besides",  # noqa: E501
        "them: 7 interest credits, 3 account fees, 1 owner top-up, 1 customer transfer that matches",  # noqa: E501
        "its order, 2 customer credits that do not (two candidates for one order), 1 acquirer debit",  # noqa: E501
        "tied to its order (350,000 = 250,000 + 100,000, text naming the same order) and 1 acquirer",  # noqa: E501
        "debit that no card payment fits whose text names another order.",
        "",
        "Not in the fixture on purpose: an order whose books or links cannot be read, personal data.",  # noqa: E501
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    b = build_mini()
    b.write(FIXTURE)
    (FIXTURE / "README.md").write_text(readme(b), encoding="utf-8")


if __name__ == "__main__":
    main()
