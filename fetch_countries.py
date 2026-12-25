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
from resolve_link import fill

LINK_BUDGET = 600     # seconds per run spent turning Google links into direct ones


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
    add_direct_links()
    if len(failed) == len(COUNTRIES):
        sys.exit("All countries failed this run")


def add_direct_links():
    """Give archive rows their direct article link, newest first, Switzerland and Hungary
    first (they have live embassy pages). Old rows are done a little every run."""
    deadline = time.monotonic() + LINK_BUDGET
    order = ["switzerland", "hungary"] + [c for c in COUNTRIES if c not in ("switzerland", "hungary")]
    for name in order:
        path = os.path.join("countries", name, "archive.jsonl")
        if not os.path.exists(path) or time.monotonic() > deadline:
            continue
        with open(path, encoding="utf-8") as f:
            rows = [json.loads(line) for line in f if line.strip()]
        todo = sorted((r for r in rows if not r.get("url")), key=lambda r: r["date"], reverse=True)
        if not todo:
            continue
        ok, tried = fill(todo, deadline)
        if tried or ok:
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8", newline="\n") as f:
                for r in rows:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
            os.replace(tmp, path)
        left = sum(1 for r in rows if not r.get("url"))
        print(f"{name}: direct links {ok}/{tried} resolved this run, {left} rows still without one")


if __name__ == "__main__":
    main()
