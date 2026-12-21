"""A small invented world for the money-to-order tests (F06): one merchant whose orders are
awaiting a bank transfer or a VietQR payment, and customer credits that carry no order id.

Every amount and date is written in the test that uses it; nothing is read back from the code under
test. Credits are written with a neutral counterparty and no description, so no rule could read one.
"""

import tempfile
from datetime import date, datetime
from pathlib import Path

from mra.core.bank_lines import BankLineClass, classify_bank_lines
from mra.core.loader import load_dataset
from mra.core.match import MatchSet, match_scope
from mra.core.params import DEFAULT_PARAMS
from mra.core.scope import MerchantScope
from tests.core.mini_scenarios import paid
from tests.core.mini_world import STD, Amounts, Ord, PackageBuilder, T

TRANSFER = STD["TRANSFER"]
VIETQR = STD["VIETQR"]
CARD = STD["CARD_DOM"]
COD = STD["COD"]
MERCHANT = "MCH-T"


class CreditWorld:
    """One merchant `MCH-T`; build orders and credits, then `scope()`."""

    def __init__(self) -> None:
        self.b = PackageBuilder()
        self.ctx = self.b.merchant(
            "T",
            "household",
            0,
            "POS",
            {"TRANSFER": TRANSFER, "VIETQR": VIETQR, "CARD_DOM": CARD, "COD": COD},
        )

    def awaiting(
        self,
        amount: int,
        placed: datetime,
        *,
        rate: str = "TRANSFER",
        status: str = "pending",
        pay_amount: int | None = None,
        cancelled: datetime | None = None,
    ) -> Ord:
        """An order whose payment is a transfer (or VietQR) that the gateway has not captured."""
        row = {"TRANSFER": TRANSFER, "VIETQR": VIETQR}[rate]
        o = self.b.order(
            self.ctx,
            "POS",
            placed,
            Amounts(amount),
            row,
            oms=("pending_transfer", "unsettled", 0),
            status="cancelled" if cancelled else "delivered",
            cancelled=cancelled,
        )
        self.b.payment(o, row, status=status, amount=pay_amount, txn=False)
        self.b.books(o)
        return o

    def card_paid(self, amount: int, placed: datetime) -> Ord:
        """An order paid by card and paid out: money proven, so not awaiting a transfer."""
        o, _, _ = paid(self.b, self.ctx, CARD, Amounts(amount), start=placed)
        return o

    def credit(self, day: date, amount: int) -> None:
        """A customer's credit: a counterparty that is neither the merchant, its bank nor a
        provider, and no description."""
        self.b.bank_line(self.ctx, day, amount, "A CUSTOMER", "")

    def scope(self) -> MerchantScope:
        root = Path(tempfile.mkdtemp(prefix="credit-world-"))
        self.b.bank_line(self.ctx, date(2026, 9, 1), 1_000, self.ctx.bank, "INTEREST")
        self.b.write(root)
        return load_dataset(root).scope(MERCHANT)  # type: ignore[arg-type]


def classified(scope: MerchantScope) -> tuple[MatchSet, tuple[BankLineClass, ...]]:
    links = match_scope(scope)
    return links, classify_bank_lines(scope, links, DEFAULT_PARAMS)


__all__ = ["VIETQR", "Amounts", "T", "CreditWorld", "classified"]
