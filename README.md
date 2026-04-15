# holidays-api

A tiny FastAPI service that answers the "is today a holiday?" question for
Japan, US, UK, and 200+ other countries — powered by the
[`holidays`](https://pypi.org/project/holidays/) Python package.

## Why this exists

Every backend ends up needing a holiday calendar at some point: SLA calculators,
shipping cutoffs, support scheduling, batch jobs that should skip weekends and
national holidays, internal dashboards that want to know "next business day."
The three common approaches all go stale:

1. **Hardcoded list in the app** — forgotten until the Golden Week pager goes off.
2. **Scraping a government website** — brittle, legally murky, and HTML-dependent.
3. **Embedding a holiday library per language** — now every service has its own
   idea of "holiday" and they drift apart.

Shipping it as a small HTTP service gives you one canonical answer that every
backend language can call, one place to upgrade when the library releases a new
version, and one place to test. That's the whole pitch.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/holidays?country=JP&year=2026` | List all holidays for a country-year |
| `GET` | `/holidays/next?country=JP&count=3&after=2026-04-15` | Next N holidays strictly after a date |
| `GET` | `/holidays/check?country=JP&date=2026-05-03` | Is one specific date a holiday? |
| `GET` | `/holidays/business-days?country=JP&from=2026-04-01&to=2026-04-30` | Business days in a range, excluding weekends + holidays |
| `GET` | `/countries` | All supported country codes |
| `GET` | `/health` | Liveness probe |
| `GET` | `/docs` | Swagger UI / OpenAPI |

Country codes are ISO 3166-1 alpha-2. Unknown codes, malformed dates, and years
outside `[1900, 2100]` return **422** with a structured error body.

## Quick start

### Docker

```sh
docker build -t holidays-api .
docker run --rm -p 8000:8000 holidays-api
```

```sh
curl "http://localhost:8000/holidays?country=JP&year=2026" | jq
curl "http://localhost:8000/holidays/check?country=JP&date=2026-05-03" | jq
curl "http://localhost:8000/holidays/business-days?country=JP&from=2026-04-01&to=2026-04-30" | jq
```

### Local dev

```sh
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m holidays_api              # runs on :8000
pytest -q                           # run the test suite
```

## Response shapes

### `/holidays`

```json
{
  "country": "JP",
  "year": 2026,
  "count": 18,
  "holidays": [
    {"date": "2026-01-01", "name": "元日", "local_name": "元日", "type": "public"},
    {"date": "2026-05-03", "name": "憲法記念日", "local_name": "憲法記念日", "type": "public"}
  ]
}
```

### `/holidays/check`

Some dates carry multiple holiday names (e.g. Italy's Nov 1 is both
_Giorno dell'unità nazionale_ and _Ognissanti_). `names` is a list for that
reason — we don't make you parse `"; "`-joined strings.

```json
{
  "country": "IT",
  "date": "2026-11-01",
  "is_holiday": true,
  "names": ["Giorno dell'unità nazionale", "Ognissanti"]
}
```

### `/holidays/business-days`

```json
{
  "country": "JP",
  "from": "2026-04-01",
  "to": "2026-04-30",
  "total_days": 30,
  "business_days": 21,
  "excluded_weekends": 8,
  "excluded_holidays": [
    {"date": "2026-04-29", "name": "昭和の日"}
  ]
}
```

## Notes on correctness

- **Observed-day adjustments** are handled by the `holidays` package — when a
  UK holiday falls on a weekend, the library surfaces the observed weekday
  version (e.g. "Boxing Day (observed)"). We don't re-implement this.
- **Multi-name days** are split into separate list entries — never concatenated.
- **Category** is reported as `public` by default. Regional and bank holidays
  are in scope of the underlying library but not enabled via category filters
  in v0.1.

## License

MIT. See `LICENSE`.

<!-- sen-publish:links -->
## Links

- 📝 dev.to: https://dev.to/sendotltd/a-150-line-fastapi-service-for-is-today-a-holiday-3m8a
<!-- /sen-publish:links -->
