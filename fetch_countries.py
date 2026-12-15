"""Add every new Hebrew headline per country to countries/<name>/archive.jsonl (one JSON per line).

Unlike feed.json (last 3 days), the archive only grows: it is the history for the
embassy dashboards. A country whose queries fail this hour is skipped and tried again next hour.
"""
import json
import os
import sys
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from countries import COUNTRIES
from fetch import DROP_SITES, fetch


def pull(name, queries):
    found = {}
    for n, q in enumerate(queries):
        if n:
            time.sleep(4)
        for it in fetch(q):
            src = it.find("source")
            source = (src.text or "").strip() if src is not None else ""
            site = src.get("url", "") if src is not None else ""
            if any(d in site.lower() for d in DROP_SITES):
                continue
            title = (it.findtext("title") or "").strip()
            if source and title.endswith(" - " + source):
                title = title[: -len(" - " + source)].strip()
            link = it.findtext("link")
            date = parsedate_to_datetime(it.findtext("pubDate")).astimezone(timezone.utc).isoformat()
            found[link] = {"title": title, "source": source, "site": site, "date": date,
                           "link": link, "query": q}
    return found


def main():
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    failed = []
    for name, queries in COUNTRIES.items():
        folder = os.path.join("countries", name)
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "archive.jsonl")
        seen = set()
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                seen = {json.loads(line)["link"] for line in f if line.strip()}
        try:
            found = pull(name, queries)
        except Exception as e:
            print(f"{name}: failed ({e}), will retry next run")
            failed.append(name)
            continue
        new = [x for link, x in found.items() if link not in seen]
        new.sort(key=lambda x: x["date"])
        with open(path, "a", encoding="utf-8", newline="\n") as f:
            for x in new:
                f.write(json.dumps({**x, "collected_at": now}, ensure_ascii=False) + "\n")
        print(f"{name}: {len(found)} found, {len(new)} new, {len(seen) + len(new)} in archive")
        time.sleep(4)
    if len(failed) == len(COUNTRIES):
        sys.exit("All countries failed this run")


if __name__ == "__main__":
    main()
