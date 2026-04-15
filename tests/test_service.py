"""Pure service-layer tests. No FastAPI, no HTTP."""

from __future__ import annotations

from datetime import date

import pytest

from holidays_api.service import (
    HolidayServiceError,
    business_days,
    check_date,
    countries_count,
    get_holidays,
    list_supported_countries,
    next_holidays,
)


# --- get_holidays ------------------------------------------------------------


def test_jp_2026_contains_known_dates():
    data = get_holidays("JP", 2026)
    dates = {(row["date"], row["name"]) for row in data["holidays"]}
    assert ("2026-01-01", "元日") in dates
    assert ("2026-05-05", "こどもの日") in dates
    assert ("2026-08-11", "山の日") in dates
    assert data["country"] == "JP"
    assert data["year"] == 2026
    assert data["count"] == len(data["holidays"])
    assert data["count"] >= 16  # JP has ~16-18 public holidays/year


def test_us_2026_independence_day():
    data = get_holidays("US", 2026)
    names = {row["name"] for row in data["holidays"]}
    # 2026-07-04 is a Saturday; US observes on the 3rd.
    # Either the observed or the nominal should appear.
    all_text = " ".join(names)
    assert "Independence Day" in all_text


def test_uk_2026_boxing_day_observed():
    """UK 2026 Boxing Day falls on Saturday → observed on Monday Dec 28.
    The `holidays` package surfaces this as '(observed)'. Good test of the
    observed-day adjustment behavior without us having to reimplement it.
    """
    data = get_holidays("GB", 2026)
    names = [row["name"] for row in data["holidays"]]
    assert any("Boxing Day" in n for n in names)
    assert any("observed" in n for n in names)


def test_country_lowercase_accepted():
    data = get_holidays("jp", 2026)
    assert data["country"] == "JP"
    assert data["count"] > 0


def test_unknown_country_raises():
    with pytest.raises(HolidayServiceError, match="unsupported country"):
        get_holidays("XX", 2026)


def test_year_out_of_range_raises():
    with pytest.raises(HolidayServiceError, match="year must be"):
        get_holidays("JP", 1800)
    with pytest.raises(HolidayServiceError, match="year must be"):
        get_holidays("JP", 2200)


# --- check_date --------------------------------------------------------------


def test_check_jp_constitution_day():
    # 2026-05-03 is 憲法記念日 (Constitution Memorial Day).
    r = check_date("JP", date(2026, 5, 3))
    assert r["is_holiday"] is True
    assert "憲法記念日" in r["names"]
    assert r["date"] == "2026-05-03"


def test_check_non_holiday_returns_false():
    # Wednesday 2026-04-15 is an ordinary day in Japan.
    r = check_date("JP", date(2026, 4, 15))
    assert r["is_holiday"] is False
    assert r["names"] == []


# --- multi-name day ----------------------------------------------------------


def test_italy_2026_nov_1_has_multiple_names():
    """Italy 2026-11-01 is both 'Giorno dell'unità nazionale' AND 'Ognissanti'
    (National Unity Day + All Saints). The `holidays` package returns them
    joined with '; '. Our service must split them back into a list.
    """
    r = check_date("IT", date(2026, 11, 1))
    assert r["is_holiday"] is True
    assert len(r["names"]) == 2, f"expected 2 names, got {r['names']}"
    joined = " / ".join(r["names"])
    assert "Ognissanti" in joined
    assert "nazionale" in joined.lower()


def test_italy_2026_listing_has_separate_rows_for_multi_name_day():
    data = get_holidays("IT", 2026)
    nov1_rows = [r for r in data["holidays"] if r["date"] == "2026-11-01"]
    assert len(nov1_rows) == 2


# --- next_holidays -----------------------------------------------------------


def test_next_jp_from_april_15():
    """After 2026-04-15 the next JP holiday is 2026-04-29 (昭和の日)."""
    r = next_holidays("JP", count=1, after=date(2026, 4, 15))
    assert r["count"] == 1
    assert r["holidays"][0]["date"] == "2026-04-29"
    assert r["holidays"][0]["name"] == "昭和の日"


def test_next_jp_strict_after_excludes_anchor_date():
    """If `after` IS a holiday, it must NOT be returned — strictly after."""
    r = next_holidays("JP", count=1, after=date(2026, 5, 3))
    assert r["holidays"][0]["date"] == "2026-05-04"


def test_next_count_3_returns_three():
    r = next_holidays("JP", count=3, after=date(2026, 4, 15))
    assert r["count"] == 3
    assert len(r["holidays"]) == 3


def test_next_crosses_year_boundary():
    r = next_holidays("JP", count=2, after=date(2026, 12, 1))
    # No JP public holidays between 2026-12-01 and year end, so these must
    # both be in 2027.
    years = {row["date"][:4] for row in r["holidays"]}
    assert "2027" in years


# --- business_days -----------------------------------------------------------


def test_business_days_april_2026_jp():
    """April 2026: 30 days, 8 weekend days, 1 holiday (Apr 29 昭和の日, Wed).
    Business days = 30 - 8 - 1 = 21.
    """
    r = business_days("JP", date(2026, 4, 1), date(2026, 4, 30))
    assert r["total_days"] == 30
    assert r["excluded_weekends"] == 8
    assert len(r["excluded_holidays"]) == 1
    assert r["excluded_holidays"][0]["date"] == "2026-04-29"
    assert r["business_days"] == 21


def test_business_days_same_day_weekday():
    r = business_days("JP", date(2026, 4, 15), date(2026, 4, 15))
    assert r["total_days"] == 1
    assert r["business_days"] == 1


def test_business_days_same_day_weekend():
    # 2026-04-18 is a Saturday.
    r = business_days("JP", date(2026, 4, 18), date(2026, 4, 18))
    assert r["business_days"] == 0
    assert r["excluded_weekends"] == 1


def test_business_days_invalid_range_raises():
    with pytest.raises(HolidayServiceError, match="on or after"):
        business_days("JP", date(2026, 4, 30), date(2026, 4, 1))


# --- countries ---------------------------------------------------------------


def test_list_countries_nonempty():
    rows = list_supported_countries()
    assert len(rows) > 100
    codes = {r["code"] for r in rows}
    assert {"JP", "US", "GB"} <= codes
    for row in rows[:5]:
        assert "code" in row
        assert "name" in row
        assert "subdivisions" in row


def test_countries_count_matches():
    assert countries_count() == len(list_supported_countries())
