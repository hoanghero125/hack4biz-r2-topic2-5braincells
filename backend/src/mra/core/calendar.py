"""Business days and the expected payout date."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from mra.core.params import DEFAULT_PARAMS
from mra.core.records import PACKAGE_TZ

SATURDAY = 5


@dataclass(frozen=True, slots=True)
class Calendar:
    """Monday to Friday, except the holidays."""

    holidays: frozenset[date] = DEFAULT_PARAMS.holidays.value

    def is_business_day(self, day: date) -> bool:
        return day.weekday() < SATURDAY and day not in self.holidays

    def next_business_day(self, day: date) -> date:
        """The first business day strictly after `day`."""
        day += timedelta(days=1)
        while not self.is_business_day(day):
            day += timedelta(days=1)
        return day

    def add_business_days(self, day: date, n: int) -> date:
        for _ in range(n):
            day = self.next_business_day(day)
        return day


def local_time(ts: datetime) -> datetime:
    """`ts` in package time (UTC+7); a value without an offset is taken to be in package time."""
    if ts.tzinfo is None:
        return ts.replace(tzinfo=PACKAGE_TZ)
    return ts.astimezone(PACKAGE_TZ)


def expected_payout_date(
    start: datetime, cutoff_hour: int, sla_business_days: int, cal: Calendar
) -> date:
    """Base day plus the SLA; the base day moves on when `start` is off-day or past the cut-off."""
    local = local_time(start)
    base = local.date()
    if not cal.is_business_day(base) or local.hour >= cutoff_hour:
        base = cal.next_business_day(base)
    return cal.add_business_days(base, sla_business_days)


def is_overdue(expected: date, grace_business_days: int, cutoff: date, cal: Calendar) -> bool:
    """True when `cutoff` is later than `expected` plus the grace in business days."""
    return cutoff > cal.add_business_days(expected, grace_business_days)
