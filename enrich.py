"""Open each headline's real article and keep the sentences that mention Switzerland.

The cloud routine that builds the news page cannot reach Israeli news sites, and many
real Swiss stories have titles that hide it ("the iconic plane"). So the GitHub run,
which has open internet, resolves each Google News link to the outlet's URL, reads
the article, and stores:
  url          the article's real address ("" if it could not be resolved)
  swiss_hits   how many times a Swiss word appears in the article text (-1 = not read)
  swiss_text   up to 3 short passages around those words
Results are cached by Google link in feed.json, so each article is read only once.
Any failure here is soft: the headline is kept with swiss_hits = -1.
"""
import html
import json
import re
import time
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
SWISS = re.compile(
    r"שוו?ייץ|שוו?יצרי|שוו?ייצרי|ציריך|ז'נבה|ז׳נבה|ג'נבה|ברן\b|באזל|לוזאן|לוצרן|לוגאנו|"
    r"דאבוס|אינטרלאקן|צרמט|סנט מוריץ|מטרהורן|יונגפראו|Edelweiss|SWISS\b|UBS|Swiss|"
    r"Switzerland|Zurich|Zürich|Geneva|Basel|Nestl|Roche|Novartis")
MAX_NEW = 60          # articles read per run at most (the rest wait for the next run)


def _get(url, data=None, headers=None, timeout=20):
    req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read(3_000_000)
        cs = r.headers.get_content_charset() or "utf-8"
        return r.geturl(), raw.decode(cs, "replace")


def resolve(gn_link):
    """Turn a news.google.com/rss/articles/<id> link into the outlet's URL."""
    m = re.search(r"/articles/([^?/]+)", gn_link)
    if not m:
        return ""
    gid = m.group(1)
    _, page = _get(f"https://news.google.com/rss/articles/{gid}")
    sig = re.search(r'data-n-a-sg="([^"]+)"', page)
    ts = re.search(r'data-n-a-ts="([^"]+)"', page)
    if not (sig and ts):
        return ""
    inner = ('["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,'
             'null,null,null,0,1],"X","X",1,[1,1,1],1,1,null,0,0,null,0],'
             f'"{gid}",{ts.group(1)},"{sig.group(1)}"]')
    body = urllib.parse.urlencode(
        {"f.req": json.dumps([[["Fbv4je", inner, None, "generic"]]])}).encode()
    _, resp = _get("https://news.google.com/_/DotsSplashUi/data/batchexecute", data=body,
                   headers={"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})
    u = re.search(r'\\"garturlresp\\",\\"(https?://[^"\\]+)', resp)
    return u.group(1) if u else ""


def article_text(page):
    page = re.sub(r"(?is)<(script|style|noscript|svg|header|footer|nav)[^>]*>.*?</\1>", " ", page)
    # Article bodies are in <p>; og:description / title help when the body is paywalled.
    parts = re.findall(r'(?is)<meta[^>]+(?:og:description|name="description")[^>]+content="([^"]*)"', page)
    parts += re.findall(r"(?is)<h1[^>]*>(.*?)</h1>", page)
    parts += re.findall(r"(?is)<p[^>]*>(.*?)</p>", page)
    text = " ".join(re.sub(r"<[^>]+>", " ", html.unescape(p)) for p in parts)
    return re.sub(r"\s+", " ", text).strip()


def snippets(text, n=3, width=140):
    out, last_end = [], -1
    for m in SWISS.finditer(text):
        if m.start() < last_end:
            continue
        a, b = max(0, m.start() - width), min(len(text), m.end() + width)
        out.append(text[a:b].strip())
        last_end = b
        if len(out) == n:
            break
    return out


def enrich(items, cache):
    """items: new feed items. cache: {google_link: {url, swiss_hits, swiss_text}}."""
    done = 0
    for it in items:
        old = cache.get(it["link"])
        if old and old.get("swiss_hits", -1) >= 0:
            it.update(old)
            continue
        if done >= MAX_NEW:
            it.update(old or {"url": "", "swiss_hits": -1, "swiss_text": []})
            continue
        done += 1
        info = {"url": "", "swiss_hits": -1, "swiss_text": []}
        try:
            info["url"] = resolve(it["link"])
            time.sleep(1)
            if info["url"]:
                _, page = _get(info["url"])
                text = article_text(page)
                if len(text) > 200:
                    info["swiss_hits"] = len(SWISS.findall(text))
                    info["swiss_text"] = snippets(text)
        except Exception as e:
            print(f"enrich failed for {it['title'][:50]}: {e}")
        it.update(info)
    ok = sum(1 for it in items if it.get("swiss_hits", -1) >= 0)
    print(f"enrich: read {done} new articles, {ok}/{len(items)} items have article text")
