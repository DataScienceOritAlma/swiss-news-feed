"""Collect recent Hebrew headlines about Switzerland from Google News RSS into feed.json.

Exits with an error, leaving feed.json untouched, unless every query succeeds and
at least one headline comes back. A failed pull must never look like a fresh one.
"""
import json
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

from resolve_link import fill

WINDOW = "when:3d"
QUERIES = [
    "שווייץ", "שוויץ",
    # Google matches whole words, so Hebrew prefixes need their own forms.
    "לשווייץ OR בשווייץ OR משווייץ OR ושווייץ OR לשוויץ OR בשוויץ OR משוויץ OR ושוויץ",
    "השווייצרי OR השווייצרית OR שווייצרי OR שווייצרית OR שוויצרי OR שוויצרית",
    "ציריך OR ז'נבה OR באזל OR לוזאן OR לוצרן OR לוגאנו",
    'דאבוס OR אינטרלאקן OR צרמט OR "סנט מוריץ"',
]
DROP_SITES = ("vietnam.vn", "dongqiudi")


def fetch(query):
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": f"{query} {WINDOW}", "hl": "he", "gl": "IL", "ceid": "IL:he"})
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return list(ET.fromstring(r.read()).iter("item"))
        except Exception as e:
            print(f"attempt {attempt + 1} failed: {e}", file=sys.stderr)
            if attempt == 3:
                raise
            time.sleep(20 * (attempt + 1))


QUIET_FOR = timedelta(hours=6)


def main():
    try:
        collect()
    except Exception as e:
        # A single failed hour (usually Google's 429 rate limit) is normal and the next
        # hourly run fixes it, so stay quiet. Fail loudly, which emails the repo owner,
        # only when there has been no good pull for QUIET_FOR.
        last = None
        try:
            with open("feed.json", encoding="utf-8") as f:
                last = datetime.fromisoformat(json.load(f)["pulled_at"])
        except Exception:
            pass
        if last and datetime.now(timezone.utc) - last < QUIET_FOR:
            print(f"Pull failed ({e}); last good pull {last.isoformat()}, keeping feed.json")
            return
        sys.exit(f"Pull failed ({e}) and no good pull since {last}")


def collect():
    found = {}
    for n, query in enumerate(QUERIES):
        if n:
            time.sleep(5)
        items = fetch(query)
        print(f"query {n + 1}/{len(QUERIES)}: {len(items)} items")
        for it in items:
            src = it.find("source")
            name = (src.text or "").strip() if src is not None else ""
            site = src.get("url", "") if src is not None else ""
            if any(d in site.lower() for d in DROP_SITES):
                continue
            title = (it.findtext("title") or "").strip()
            if name and title.endswith(" - " + name):
                title = title[: -len(" - " + name)].strip()
            link = it.findtext("link")
            date = parsedate_to_datetime(it.findtext("pubDate")).astimezone(timezone.utc)
            found[link] = {"title": title, "source": name, "site": site,
                           "date": date.isoformat(), "link": link}
    if not found:
        sys.exit("No headlines found; keeping the previous feed.json")
    # Direct article links: reuse the ones found in earlier runs, resolve the new ones.
    try:
        with open("feed.json", encoding="utf-8") as f:
            known = {x["link"]: x for x in json.load(f)["items"] if "url" in x}
    except Exception:
        known = {}
    for link, x in found.items():
        if link in known:
            x["url"] = known[link]["url"]
            if known[link].get("url_tries"):
                x["url_tries"] = known[link]["url_tries"]
    rows = sorted(found.values(), key=lambda x: x["date"], reverse=True)
    ok, tried = fill(rows, time.monotonic() + 240)
    print(f"direct links: {ok}/{tried} resolved, {sum(1 for x in rows if x.get('url'))}/{len(rows)} have one")
    out = {"pulled_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "items": sorted(found.values(), key=lambda x: x["date"], reverse=True)}
    with open("feed.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"saved {len(found)} headlines")


if __name__ == "__main__":
    main()
