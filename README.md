# swiss-news-feed

Recent Hebrew headlines about Switzerland, collected from Google News RSS into `feed.json` by GitHub Actions. Each entry has a headline, its outlet, the date and a link. It holds no article text.

`feed.json` is raw search output and includes items that aren't really about Switzerland. `pulled_at` is the time of the last successful pull. If a pull fails, `feed.json` stays as it was. A single failed hour (usually Google's rate limit) passes quietly; the run fails, and GitHub emails the owner, only when there has been no good pull for 6 hours. A Cloudflare Worker (`trigger/`) starts the workflow every hour, because GitHub's own schedule ran only a few times a day.

## Country archives

`countries.py` lists Hebrew search terms per country. Every hourly run, `fetch_countries.py` appends new headlines to `countries/<country>/archive.jsonl`, one JSON object per line. Unlike `feed.json`, the archive only grows. It is raw search output, including noise, and it is filtered at the analysis stage.

## Embassy dashboard

`dashboard/` holds the media-monitoring dashboard for embassies (a demo for Switzerland
and Hungary, compared with Austria, Czechia and Germany). `python dashboard/analyze.py`
reads the country archives and writes `dashboard/data/<country>/` (not committed), one folder
per embassy page: each embassy sees only its own country (plus monthly counts of its comparison
countries). The cloud routine runs it once a day and publishes each folder to its own artifact.
The archives got a one-time year backfill on 16.12.2026 (rows with
`collected_at: "backfill-2026-12-16"`), month-by-month Google News queries from December 2025.
