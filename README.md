# swiss-news-feed

Recent Hebrew headlines about Switzerland, collected from Google News RSS into `feed.json` by GitHub Actions. Each entry has a headline, its outlet, the date and a link. It holds no article text.

`feed.json` is raw search output and includes items that aren't really about Switzerland. `pulled_at` is the time of the last successful pull. If a pull fails, `feed.json` stays as it was. A single failed hour (usually Google's rate limit) passes quietly; the run fails, and GitHub emails the owner, only when there has been no good pull for 6 hours. A Cloudflare Worker (`trigger/`) starts the workflow every hour, because GitHub's own schedule ran only a few times a day.

## Country archives

`countries.py` lists Hebrew search terms per country. Every hourly run, `fetch_countries.py` appends new headlines to `countries/<country>/archive.jsonl`, one JSON object per line. Unlike `feed.json`, the archive only grows. It is raw search output, including noise, and it is filtered at the analysis stage.
