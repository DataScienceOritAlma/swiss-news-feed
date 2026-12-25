"""Turn a Google News redirect link into the outlet's own article address.

Google News RSS gives links like news.google.com/rss/articles/<id>. In a browser they
open a Google page that is meant to forward to the article, but that often fails
(blank page, cookie consent), and the address does not show the outlet. Readers of the
dashboards and the app should get the outlet's link, so every collected headline also
stores "url": the direct address, or "" while it is not known yet.

resolve() returns "" on any failure; callers keep the Google link as a fallback.
"""
import json
import re
import time
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
MAX_TRIES = 3          # give up on a link after this many failed runs


def _get(url, data=None, headers=None, timeout=20):
    req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(2_000_000).decode(r.headers.get_content_charset() or "utf-8", "replace")


def resolve(gn_link):
    """news.google.com/rss/articles/<id> -> the outlet's URL, or "" if it cannot be found."""
    m = re.search(r"news\.google\.com/(?:rss/)?articles/([^?/]+)", gn_link or "")
    if not m:
        return ""
    gid = m.group(1)
    try:
        page = _get(f"https://news.google.com/rss/articles/{gid}")
        sig = re.search(r'data-n-a-sg="([^"]+)"', page)
        ts = re.search(r'data-n-a-ts="([^"]+)"', page)
        if not (sig and ts):
            return ""
        inner = ('["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,'
                 'null,null,null,0,1],"X","X",1,[1,1,1],1,1,null,0,0,null,0],'
                 f'"{gid}",{ts.group(1)},"{sig.group(1)}"]')
        body = urllib.parse.urlencode(
            {"f.req": json.dumps([[["Fbv4je", inner, None, "generic"]]])}).encode()
        resp = _get("https://news.google.com/_/DotsSplashUi/data/batchexecute", data=body,
                    headers={"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})
    except Exception:
        return ""
    u = re.search(r'\\"garturlresp?\\",\\"(https?://[^"\\]+)', resp)
    return u.group(1) if u else ""


def is_google(link):
    return "news.google.com/" in (link or "")


def fill(rows, deadline, pause=0.7):
    """Give rows (dicts with "link") a "url" until the deadline (time.monotonic()).

    A row is tried when it has no url yet and fewer than MAX_TRIES failures.
    Stops early after 8 failures in a row (Google is probably limiting us).
    Returns (resolved, tried)."""
    resolved = tried = fails_in_row = 0
    for row in rows:
        if time.monotonic() > deadline or fails_in_row >= 8:
            break
        if row.get("url") or row.get("url_tries", 0) >= MAX_TRIES:
            continue
        if not is_google(row.get("link")):
            row["url"] = row.get("link", "")
            continue
        tried += 1
        url = resolve(row["link"])
        if url:
            row["url"] = url
            row.pop("url_tries", None)
            resolved += 1
            fails_in_row = 0
        else:
            row["url"] = ""
            row["url_tries"] = row.get("url_tries", 0) + 1
            fails_in_row += 1
        time.sleep(pause)
    return resolved, tried


def best_link(row):
    """The link to show a reader: the direct address when known."""
    return row.get("url") or row.get("link", "")
