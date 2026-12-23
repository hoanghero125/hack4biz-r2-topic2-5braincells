"""Whole-VND arithmetic. Money is always `int`."""


def pct(amount: int, bps: int) -> int:
    """`amount` times `bps` basis points, rounded half up to a whole VND."""
    return (amount * bps + 5000) // 10000
