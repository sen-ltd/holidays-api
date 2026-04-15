"""Pydantic response models."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class HolidayRow(BaseModel):
    date: str
    name: str
    local_name: str
    type: str = "public"


class HolidaysResponse(BaseModel):
    country: str
    year: int
    count: int
    holidays: list[HolidayRow]


class NextHolidayRow(BaseModel):
    date: str
    name: str
    local_name: str


class NextHolidaysResponse(BaseModel):
    country: str
    after: str
    count: int
    holidays: list[NextHolidayRow]


class CheckResponse(BaseModel):
    country: str
    date: str
    is_holiday: bool
    names: list[str]


class ExcludedHoliday(BaseModel):
    date: str
    name: str


class BusinessDaysResponse(BaseModel):
    country: str = Field(..., description="ISO country code")
    from_: str = Field(..., alias="from")
    to: str
    total_days: int
    business_days: int
    excluded_weekends: int
    excluded_holidays: list[ExcludedHoliday]

    model_config = {"populate_by_name": True}


class CountryInfo(BaseModel):
    code: str
    name: str
    subdivisions: list[str]


class CountriesResponse(BaseModel):
    count: int
    countries: list[CountryInfo]


class HealthResponse(BaseModel):
    status: str
    version: str
    python_holidays_version: str
    countries_count: int


class ErrorResponse(BaseModel):
    error: str
    detail: str
    field: Optional[str] = None
