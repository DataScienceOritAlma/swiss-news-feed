# swiss-news-feed

Recent Hebrew headlines about Switzerland, collected from Google News RSS into `feed.json` by GitHub Actions. Each entry has a headline, its outlet, the date and a link. It holds no article text.

`feed.json` is raw search output and includes items that aren't really about Switzerland. `pulled_at` is the time of the last successful pull. If a pull fails, the workflow run fails and `feed.json` stays as it was.
