"""AC-3 (and AC-9): business days, expected payout date and overdue test. No data needed."""

from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from mra.core.calendar import Calendar, expected_payout_date, is_overdue

VN = timezone(timedelta(hours=7))
CAL = Calendar()


def vn(y: int, m: int, d: int, h: int = 10, mi: int = 0, s: int = 0) -> datetime:
    return datetime(y, m, d, h, mi, s, tzinfo=VN)


# 2026-09-01 is a Tuesday; 2026-09-02 (Wednesday) is the holiday.


def test_ac3_holiday_is_not_a_business_day() -> None:
    assert not CAL.is_business_day(date(2026, 9, 2))


def test_ac3_weekdays_around_holiday_are_business_days() -> None:
    assert CAL.is_business_day(date(2026, 9, 1))
    assert CAL.is_business_day(date(2026, 9, 3))


@pytest.mark.parametrize("day", [date(2026, 9, 5), date(2026, 9, 6)])
def test_ac3_weekend_is_not_a_business_day(day: date) -> None:
    assert not CAL.is_business_day(day)


def test_ac3_calendar_without_holidays_treats_second_of_september_as_business_day() -> None:
    assert Calendar(holidays=frozenset()).is_business_day(date(2026, 9, 2))


def test_ac3_next_business_day_is_strictly_after() -> None:
    assert CAL.next_business_day(date(2026, 9, 7)) == date(2026, 9, 8)


def test_ac3_next_business_day_skips_weekend() -> None:
    assert CAL.next_business_day(date(2026, 9, 4)) == date(2026, 9, 7)


def test_ac3_next_business_day_skips_holiday() -> None:
    assert CAL.next_business_day(date(2026, 9, 1)) == date(2026, 9, 3)


def test_ac3_add_business_days_skips_weekend_and_holiday() -> None:
    assert CAL.add_business_days(date(2026, 8, 31), 7) == date(2026, 9, 10)


def test_ac3_add_zero_business_days_keeps_a_business_day() -> None:
    assert CAL.add_business_days(date(2026, 9, 7), 0) == date(2026, 9, 7)


def test_ac3_before_cutoff_on_a_business_day_keeps_the_day() -> None:
    assert expected_payout_date(vn(2026, 9, 7, 10), 17, 1, CAL) == date(2026, 9, 8)


def test_ac3_one_second_before_cutoff_keeps_the_day() -> None:
    assert expected_payout_date(vn(2026, 9, 4, 16, 59, 59), 17, 1, CAL) == date(2026, 9, 7)


def test_ac3_exactly_at_cutoff_moves_to_next_business_day() -> None:
    assert expected_payout_date(vn(2026, 9, 4, 17, 0, 0), 17, 1, CAL) == date(2026, 9, 8)


def test_ac3_cutoff_15_one_second_before_and_at() -> None:
    assert expected_payout_date(vn(2026, 9, 7, 14, 59, 59), 15, 0, CAL) == date(2026, 9, 7)
    assert expected_payout_date(vn(2026, 9, 7, 15, 0, 0), 15, 0, CAL) == date(2026, 9, 8)


def test_ac3_cutoff_24_never_moves_a_business_day() -> None:
    assert expected_payout_date(vn(2026, 9, 7, 23, 59, 59), 24, 0, CAL) == date(2026, 9, 7)
    assert expected_payout_date(vn(2026, 9, 4, 23, 59, 59), 24, 1, CAL) == date(2026, 9, 7)


def test_ac3_cutoff_24_does_not_rescue_a_weekend_start() -> None:
    assert expected_payout_date(vn(2026, 9, 5, 0, 0, 0), 24, 0, CAL) == date(2026, 9, 7)


def test_ac3_weekend_start_uses_next_business_day_as_base() -> None:
    assert expected_payout_date(vn(2026, 9, 5, 10), 17, 0, CAL) == date(2026, 9, 7)
    assert expected_payout_date(vn(2026, 9, 5, 10), 17, 1, CAL) == date(2026, 9, 8)


def test_ac3_holiday_start_uses_next_business_day_as_base() -> None:
    assert expected_payout_date(vn(2026, 9, 2, 10), 17, 0, CAL) == date(2026, 9, 3)


def test_ac3_holiday_example_seven_business_days_from_second_of_september() -> None:
    assert expected_payout_date(vn(2026, 9, 2, 9), 17, 7, CAL) == date(2026, 9, 14)


def test_ac3_sla_zero_on_a_business_day_before_cutoff_is_same_day() -> None:
    assert expected_payout_date(vn(2026, 9, 8, 9), 17, 0, CAL) == date(2026, 9, 8)


def test_ac3_sla_seven_counts_business_days() -> None:
    assert expected_payout_date(vn(2026, 9, 7, 10), 17, 7, CAL) == date(2026, 9, 16)


def test_ac3_sla_seven_skips_the_holiday() -> None:
    assert expected_payout_date(vn(2026, 8, 31, 10), 17, 7, CAL) == date(2026, 9, 10)


def test_ac3_custom_calendar_without_holiday_changes_the_result() -> None:
    cal = Calendar(holidays=frozenset())
    assert expected_payout_date(vn(2026, 9, 2, 10), 17, 0, cal) == date(2026, 9, 2)


def test_ac3_utc_timestamp_crossing_midnight_is_read_in_vietnam_time() -> None:
    # 18:00 UTC on Friday 4 September is 01:00 on Saturday 5 September in Vietnam.
    start = datetime(2026, 9, 4, 18, 0, 0, tzinfo=UTC)
    assert expected_payout_date(start, 24, 0, CAL) == date(2026, 9, 7)


def test_ac3_utc_timestamp_landing_on_the_holiday_in_vietnam() -> None:
    # 18:00 UTC on Tuesday 1 September is 01:00 on Wednesday 2 September (holiday) in Vietnam.
    start = datetime(2026, 9, 1, 18, 0, 0, tzinfo=UTC)
    assert expected_payout_date(start, 24, 0, CAL) == date(2026, 9, 3)


def test_ac3_other_zone_is_converted_before_the_cutoff_test() -> None:
    # 12:00 at -05:00 on Friday 4 September is 00:00 on Saturday 5 September in Vietnam.
    start = datetime(2026, 9, 4, 12, 0, 0, tzinfo=timezone(timedelta(hours=-5)))
    assert expected_payout_date(start, 24, 0, CAL) == date(2026, 9, 7)


def test_ac3_utc_timestamp_equivalent_to_vietnam_timestamp() -> None:
    utc = datetime(2026, 9, 7, 9, 59, 59, tzinfo=UTC)  # 16:59:59 in Vietnam
    assert expected_payout_date(utc, 17, 0, CAL) == date(2026, 9, 7)
    utc_at = datetime(2026, 9, 7, 10, 0, 0, tzinfo=UTC)  # 17:00:00 in Vietnam
    assert expected_payout_date(utc_at, 17, 0, CAL) == date(2026, 9, 8)


CUTOFF = date(2026, 12, 2)


def test_ac3_last_overdue_day_with_grace_one() -> None:
    # Expected Monday 30 November plus one business day is Tuesday 1 December: overdue.
    assert is_overdue(date(2026, 11, 30), 1, CUTOFF, CAL)


def test_ac3_expected_first_of_december_is_not_overdue() -> None:
    assert not is_overdue(date(2026, 12, 1), 1, CUTOFF, CAL)


def test_ac3_expected_second_of_december_is_not_overdue() -> None:
    assert not is_overdue(date(2026, 12, 2), 1, CUTOFF, CAL)


def test_ac3_expected_in_the_future_is_not_overdue() -> None:
    assert not is_overdue(date(2026, 12, 10), 1, CUTOFF, CAL)


def test_ac3_grace_skips_weekend() -> None:
    # Expected Friday 27 November plus one business day is Monday 30 November: overdue.
    assert is_overdue(date(2026, 11, 27), 1, CUTOFF, CAL)


def test_ac3_grace_zero_and_two() -> None:
    assert is_overdue(date(2026, 12, 1), 0, CUTOFF, CAL)
    assert not is_overdue(date(2026, 12, 2), 0, CUTOFF, CAL)
    assert not is_overdue(date(2026, 11, 30), 2, CUTOFF, CAL)
    assert is_overdue(date(2026, 11, 27), 2, CUTOFF, CAL)
