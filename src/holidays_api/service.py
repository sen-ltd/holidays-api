"""Pure service layer wrapping the `holidays` package.

Functions here take plain arguments and return plain dict/list structures.
No FastAPI, no HTTP. This is what the tests hit directly.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import holidays

# The `holidays` package joins multiple names for the same date with "; ".
# This is the contract we unpack into a list[str] in our API.
NAME_SEPARATOR = "; "

MIN_YEAR = 1900
MAX_YEAR = 2100


class HolidayServiceError(ValueError):
    """Raised when inputs fail validation at the service layer."""


def _validate_year(year: int) -> None:
    if not (MIN_YEAR <= year <= MAX_YEAR):
        raise HolidayServiceError(
            f"year must be in [{MIN_YEAR}, {MAX_YEAR}], got {year}"
        )


def _country_holidays(country: str, years: int | list[int]) -> "holidays.HolidayBase":
    """Wrap holidays.country_holidays with a friendly error on bad country codes."""
    try:
        return holidays.country_holidays(country.upper(), years=years)
    except (NotImplementedError, KeyError) as exc:
        raise HolidayServiceError(f"unsupported country code: {country!r}") from exc


def _split_names(value: str) -> list[str]:
    """Split the `holidays` package's "; "-joined name string into parts."""
    if not value:
        return []
    return [p.strip() for p in value.split(NAME_SEPARATOR) if p.strip()]


def _category_of(h: "holidays.HolidayBase") -> str:
    """Return the dominant category for a HolidayBase instance.

    The `holidays` package exposes a set of categories on each instance
    (e.g. {"public"}, {"bank"}). For the API we surface the single most
    common case, defaulting to "public".
    """
    cats = getattr(h, "categories", None)
    if not cats:
        return "public"
    # Prefer "public" if present; otherwise pick any deterministic element.
    if "public" in cats:
        return "public"
    return sorted(cats)[0]


def list_supported_countries() -> list[dict[str, Any]]:
    """Return all supported country codes with a human name.

    `holidays.list_supported_countries()` returns {code: [subdivisions]}.
    We pull a human name from the class's __name__ via the registry.
    """
    raw = holidays.list_supported_countries()
    out: list[dict[str, Any]] = []
    for code in sorted(raw.keys()):
        # Try to load the class to get its friendly display name.
        try:
            cls = holidays.utils.list_supported_countries  # type: ignore[attr-defined]
            name = code  # fallback
            hcls = getattr(holidays, code, None)
            if hcls is not None and hasattr(hcls, "__name__"):
                name = hcls.__name__
        except Exception:
            name = code
        out.append(
            {
                "code": code,
                "name": name,
                "subdivisions": list(raw[code]) if raw[code] else [],
            }
        )
    return out


def countries_count() -> int:
    return len(holidays.list_supported_countries())


def get_holidays(country: str, year: int) -> dict[str, Any]:
    """List all holidays for a country-year.

    Response includes one row per (date, name) pair — so a multi-name day
    produces multiple rows with the same date.
    """
    _validate_year(year)
    h = _country_holidays(country, years=year)
    category = _category_of(h)
    rows: list[dict[str, Any]] = []
    for d in sorted(h.keys()):
        raw_name = h[d]
        names = _split_names(raw_name)
        for name in names:
            rows.append(
                {
                    "date": d.isoformat(),
                    "name": name,
                    "local_name": name,  # holidays lib returns localized form
                    "type": category,
                }
            )
    return {
        "country": country.upper(),
        "year": year,
        "count": len(rows),
        "holidays": rows,
    }


def check_date(country: str, on: date) -> dict[str, Any]:
    """Return whether a single date is a holiday; names is a list for multi-name days."""
    _validate_year(on.year)
    h = _country_holidays(country, years=on.year)
    value = h.get(on)
    names = _split_names(value) if value else []
    return {
        "country": country.upper(),
        "date": on.isoformat(),
        "is_holiday": bool(names),
        "names": names,
    }


def next_holidays(
    country: str,
    count: int,
    after: date,
) -> dict[str, Any]:
    """Return the next `count` holidays strictly after the given date.

    Walks forward year-by-year (up to +5 years) collecting dates until we
    fill the request or hit MAX_YEAR.
    """
    if count < 1 or count > 50:
        raise HolidayServiceError("count must be in [1, 50]")
    _validate_year(after.year)

    collected: list[dict[str, Any]] = []
    year = after.year
    while len(collected) < count and year <= MAX_YEAR and year <= after.year + 5:
        h = _country_holidays(country, years=year)
        for d in sorted(h.keys()):
            if d <= after:
                continue
            for name in _split_names(h[d]):
                collected.append(
                    {
                        "date": d.isoformat(),
                        "name": name,
                        "local_name": name,
                    }
                )
                if len(collected) >= count:
                    break
            if len(collected) >= count:
                break
        year += 1
    return {
        "country": country.upper(),
        "after": after.isoformat(),
        "count": len(collected),
        "holidays": collected,
    }


def business_days(
    country: str,
    from_date: date,
    to_date: date,
) -> dict[str, Any]:
    """Count business days in [from_date, to_date] inclusive.

    Business day = weekday (Mon-Fri) that is not a public holiday.
    Returns the counts and the list of holidays that were excluded.
    """
    if to_date < from_date:
        raise HolidayServiceError("'to' must be on or after 'from'")
    _validate_year(from_date.year)
    _validate_year(to_date.year)

    years = list(range(from_date.year, to_date.year + 1))
    h = _country_holidays(country, years=years)

    total = 0
    weekends = 0
    holiday_rows: list[dict[str, Any]] = []
    holiday_days_excluded = 0

    current = from_date
    one_day = timedelta(days=1)
    while current <= to_date:
        total += 1
        is_weekend = current.weekday() >= 5  # 5=Sat, 6=Sun
        is_holiday = current in h
        if is_weekend:
            weekends += 1
            if is_holiday:
                # Still record it so the caller sees it, but don't double-count.
                for name in _split_names(h[current]):
                    holiday_rows.append(
                        {"date": current.isoformat(), "name": name}
                    )
        elif is_holiday:
            holiday_days_excluded += 1
            for name in _split_names(h[current]):
                holiday_rows.append(
                    {"date": current.isoformat(), "name": name}
                )
        current += one_day

    business = total - weekends - holiday_days_excluded
    return {
        "country": country.upper(),
        "from": from_date.isoformat(),
        "to": to_date.isoformat(),
        "total_days": total,
        "business_days": business,
        "excluded_weekends": weekends,
        "excluded_holidays": holiday_rows,
    }
