"""FastAPI integration tests via TestClient."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from holidays_api.main import app


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert "version" in body
    assert "python_holidays_version" in body
    assert body["countries_count"] > 100


def test_landing_html(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "holidays-api" in r.text
    assert "curl" in r.text


def test_openapi_available(client):
    r = client.get("/openapi.json")
    assert r.status_code == 200
    assert "paths" in r.json()


def test_holidays_jp_2026(client):
    r = client.get("/holidays", params={"country": "JP", "year": 2026})
    assert r.status_code == 200
    body = r.json()
    assert body["country"] == "JP"
    assert body["year"] == 2026
    assert body["count"] >= 16
    dates = {row["date"] for row in body["holidays"]}
    assert "2026-01-01" in dates
    assert "2026-05-05" in dates


def test_holidays_us_2026(client):
    r = client.get("/holidays", params={"country": "US", "year": 2026})
    assert r.status_code == 200
    assert r.json()["count"] > 0


def test_holidays_uk_2026(client):
    r = client.get("/holidays", params={"country": "GB", "year": 2026})
    assert r.status_code == 200
    names = " ".join(row["name"] for row in r.json()["holidays"])
    assert "Boxing Day" in names


def test_check_jp_holiday(client):
    r = client.get("/holidays/check", params={"country": "JP", "date": "2026-05-05"})
    assert r.status_code == 200
    body = r.json()
    assert body["is_holiday"] is True
    assert "こどもの日" in body["names"]


def test_check_non_holiday(client):
    r = client.get("/holidays/check", params={"country": "JP", "date": "2026-04-15"})
    assert r.status_code == 200
    assert r.json()["is_holiday"] is False


def test_check_multi_name_day(client):
    # IT 2026-11-01 = National Unity Day + All Saints.
    r = client.get("/holidays/check", params={"country": "IT", "date": "2026-11-01"})
    assert r.status_code == 200
    body = r.json()
    assert body["is_holiday"] is True
    assert len(body["names"]) == 2


def test_next_holidays(client):
    r = client.get(
        "/holidays/next",
        params={"country": "JP", "count": 3, "after": "2026-04-15"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 3
    assert body["holidays"][0]["date"] == "2026-04-29"
    assert body["holidays"][0]["name"] == "昭和の日"


def test_next_defaults_to_count_1(client):
    r = client.get(
        "/holidays/next",
        params={"country": "JP", "after": "2026-04-15"},
    )
    assert r.status_code == 200
    assert r.json()["count"] == 1


def test_business_days_april_2026(client):
    r = client.get(
        "/holidays/business-days",
        params={"country": "JP", "from": "2026-04-01", "to": "2026-04-30"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["from"] == "2026-04-01"
    assert body["to"] == "2026-04-30"
    assert body["total_days"] == 30
    assert body["business_days"] == 21
    assert body["excluded_weekends"] == 8
    assert len(body["excluded_holidays"]) == 1


def test_countries_list(client):
    r = client.get("/countries")
    assert r.status_code == 200
    body = r.json()
    assert body["count"] > 100
    codes = {c["code"] for c in body["countries"]}
    assert {"JP", "US", "GB"} <= codes


def test_unknown_country_returns_422(client):
    r = client.get("/holidays", params={"country": "XX", "year": 2026})
    assert r.status_code == 422


def test_invalid_date_format_returns_422(client):
    r = client.get(
        "/holidays/check",
        params={"country": "JP", "date": "not-a-date"},
    )
    assert r.status_code == 422


def test_year_out_of_range_returns_422(client):
    r = client.get("/holidays", params={"country": "JP", "year": 1800})
    assert r.status_code == 422


def test_business_days_bad_range_returns_422(client):
    r = client.get(
        "/holidays/business-days",
        params={"country": "JP", "from": "2026-04-30", "to": "2026-04-01"},
    )
    assert r.status_code == 422
