"""Build the embassy media-monitoring dashboard data from the country archives.

Reads ../countries/<country>/archive.jsonl (hourly collection + a one-time year backfill)
and writes data/<country>/dashboard.json + items-<country>.json next to this file,\none folder per embassy page.
Rules, not a model: topics and outlet types come from the keyword lists below,
so every number can be traced back. Run from anywhere: python dashboard/analyze.py
"""
import json, os, re, sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
FEED = os.path.join(HERE, "..", "countries")
OUT = os.path.join(HERE, "data")
START = "2025-12-01"

COUNTRY = {
    "switzerland": {
        "name": "שווייץ",
        # a word starting with one of these, after an optional Hebrew prefix letter
        "terms": ["שווייצ", "שוויצ", "שווייץ", "שוויץ", "ציריך", "ז'נבה", "ז׳נבה", "ג'נבה", "באזל", "לוזאן",
                  "לוצרן", "לוגאנו", "ברן", "דאבוס", "אינטרלאקן", "צרמט", "סנט מוריץ", "יונגפראו",
                  "האלפים השווי"],
        # Hebrew slang: "שוויץ" also means showing off
        "noise": [r"להשוויץ", r"\bשוויצר\b", r"עשה שוויץ", r"עושה שוויץ", r"עשתה שוויץ", r"של שוויץ\b(?! )",
                  r"משוויצ(ה|ים|ות)\b", r"\bמשוויץ ב", r"יער שוו?יי?ץ", r"חוויות שוו?יי?ץ", r"החדשה.?שוו?יי?ץ"],
        "compare": ["austria", "hungary", "czechia", "germany"],
        "extra_topics": {"כלכלה ועסקים": ["UBS", "קרדיט סוויס", "נסטלה", "רולקס", "שעון", "שעונים", "פרנק"],
                         "מדע, בריאות וטכנולוגיה": ["CERN", "סרן"],
                         "דיפלומטיה ויחסים בינלאומיים": ["אונר\"א", "מועצת זכויות האדם", "אמנת ז'נבה"]},
    },
    "hungary": {
        "name": "הונגריה",
        "terms": ["הונגרי", "הונגר", "בודפשט", "דברצן", "באלטון", "אורבן", "מדיאר", "מגיאר"],
        "noise": [r"קית'? אורבן", r"קית׳ אורבן", r"דוראל אורבן", r"\bאורבני", r"נוף אורבני", r"אורבן ?ספייס",
                  r"אורבן לייף", r"אורבן פיינט", r"ניקול קידמן", r"צים אורבן", r"לונג אורבן", r"Urban", r"ספורטאז",
                  r"MG4"],
        "extra_topics": {},
        "compare": ["switzerland", "austria", "czechia", "germany"],
    },
    # comparison only: monthly headline counts, no tab of their own
    "austria": {"name": "אוסטריה", "compare_only": True, "extra_topics": {},
                "terms": ["אוסטרי", "וינה", "זלצבורג", "אינסברוק", "טירול", "גראץ"], "noise": []},
    "czechia": {"name": "צ'כיה", "compare_only": True, "extra_topics": {},
                "terms": ["צ'כי", "צ׳כי", "פראג", "ברנו", "קרלובי וארי"], "noise": []},
    "germany": {"name": "גרמניה", "compare_only": True, "extra_topics": {},
                "terms": ["גרמני", "ברלין", "מינכן", "פרנקפורט", "המבורג", "בונדסטאג"],
                "noise": [r"המבורגר", r"ישעיהו ברלין"]},
}

TOPICS = {
    "פוליטיקה ובחירות": ["בחירות", "ממשלה", "ממשלת", "ראש הממשלה", "ראש ממשלת", "נשיא", "פרלמנט", "מפלגה",
                         "סקר", "שלטון", "אורבן", "מדיאר", "דמוקרטי", "דיקטט", "משטר", "עצרת", "קלפי", "פוליטי",
                         "ר\"מ", "רה\"מ", "הממשל", "טראמפ", "ימין", "שמאל", "קואליציה", "אופוזיצי", "משאל עם", "שר ה", "שרת ה", "הצבעה", "מהפך"],
    "דיפלומטיה ויחסים בינלאומיים": ["נתניהו", "האג", "צו מעצר", "או\"ם", "האו\"ם", "דיפלומט", "שגריר",
                                   "שגרירות", "איראן", "עזה", "חמאס", "חטופ", "הסכם", "ביקור", "סנקציות",
                                   "פלסטינ", "הכרה", "האיחוד האירופי", "נאט\"ו", "משלחת", "שיחות", "ואנס", "חיזבאללה", "לבנון", "פירוז", "צפון קוריאה", "נציגות", "ניטרלי", "נשק", "הגנה אווירית", "מחאות נגד ישראל"],
    "כלכלה ועסקים": ["בנק", "מניה", "מניית", "משקיע", "השקעה", "שוק ההון", "בורסה", "דולר", "אירו", "מיליארד",
                     "מיליון", "מס ", "מיסוי", "נדל\"ן", "עסקה", "אינפלציה", "ריבית", "יצוא", "יבוא", "חברת",
                     "תקציב", "שכר", "מחירי", "כלכל", "רכישה", "מכרז", "תמ\"ג", "GDP", "תוצר", "ייצור", "מדד", "יקר", "עשיר", "מחיר", "קרן סל", "ביטקוין", "הכנסה", "מע\"מ", "פנסיה", "מיובא"],
    "תיירות וטיסות": ["טיסה", "טיסות", "טיסת", "יעד", "מלון", "חופשה", "טיול", "תיירות", "תיירים", "שווקי",
                      "שוק חג המולד", "כריסמס", "סקי", "אתר סקי", "נופש", "מטיילים", "אל על", "ישראייר",
                      "ויזה", "דרכון", "וויז", "תעופה", "נתב\"ג", "לישראלים", "מסעדה", "נחיתה", "סוף שבוע ב"],
    "ספורט": ["נבחרת", "כדורגל", "כדורסל", "ליגה", "ליגת", "שחקן", "מאמן", "אליפות", "גביע", "טניס", "מונדיאל",
              "יורו", "גול", "אולימפ", "מכבי", "הפועל", "בית\"ר", "שער", "ניצחון", "הפסד", "טורניר", "מרוץ",
              "רוכב", "ספורטאי", "שחמט", "פורמולה", "החלקה", "UEFA", "פיפ\"א", "אופ\"א", "ניצחה", "הדיחה", "הודחה", "פלייאוף", "גומלין", "משחק", "רבע הגמר", "חצי הגמר", "ג'ודו", "גראנד סלאם", "מדליה", "מדליית", "תקציר", "קבוצה", "VAR", "בפנדלים", "ידידות"],
    "תרבות ואמנות": ["סרט", "פסטיבל", "מוזיקה", "מוזיקל", "תערוכה", "אמן", "אמנית", "אמנות", "ספר ", "תיאטרון",
                     "אופרה", "זמר", "זמרת", "אירוויזיון", "מוזיאון", "קונצרט", "תזמורת", "סופר", "שחקנית",
                     "קולנוע", "סדרה", "הרצאה", "רייטינג", "רוקדים", "פס הקול", "משורר"],
    "יהדות, שואה ואנטישמיות": ["יהודי", "יהודים", "יהודית", "אנטישמ", "שואה", "השואה", "ניצול", "קהילה היהודית",
                               "בית כנסת", "הרב ", "רבנים", "חב\"ד", "כשר", "נאצי", "אושוויץ", "סנש", "גטו", "אדמו\"ר", "מו\"צ", "מו\"ץ", "ישיבה", "חרדי", "מקווה", "מנגלה", "בורו פארק"],
    "מדע, בריאות וטכנולוגיה": ["מחקר", "חוקרים", "מדענים", "מדע", "אוניברסיט", "רפואה", "רופא", "בריאות",
                               "בינה מלאכותית", "AI", "סרטן", "תרופה", "טכנולוג", "סטארט", "הייטק", "חלל",
                               "אקלים", "קרחון", "קרחונים", "מחלה", "קנאביס", "פרופ'", "שיא העולם"],
    "פשיעה ומשפט": ["משטרה", "המשטרה", "נעצר", "נעצרה", "רצח", "בית המשפט", "בית משפט", "תביעה", "הונאה",
                    "חקירה", "שוחד", "הלבנת הון", "כתב אישום", "נידון", "מאסר", "פרקליט", "שופט", "גניבה",
                    "פשע", "מעצר", "אישום", "כיסוי פנים", "איסור"],
    "אסונות ותאונות": ["תאונה", "התרסקות", "שריפה", "שרפה", "מפולת", "מפולת שלגים", "נהרג", "נהרגו", "הרוגים",
                       "פצועים", "אסון", "שיטפון", "קרס", "קריסת"],
}
TOPIC_ORDER = list(TOPICS) + ["אחר"]

OUTLET_TYPE = {
    "חדשות כללי": ["YNET", "Ynet", "ynet", "מעריב", "וואלה", "הארץ", "היום", "ישראל היום", "זמן ישראל",
                   "מקור ראשון", "ערוץ 7", "אתר החדשות דבר", "דבר", "0404", "JDN", "סרוגים", "N12",
                   "שקוף", "ice", "www.ice.co.il", "אייס", "news1", "חדשות 0404", "ידיעות אחרונות", "מבזקים",
                   "כאן", "Davar", "The Times of Israel", "The Jerusalem Post", "Jerusalem Post", "nziv",
                   "ספוטניק", "TheMarker Online"],
    "טלוויזיה ורדיו": ["mako", "רשת 13", "כאן 11", "i24NEWS", "C14", "עכשיו 14", "103FM", "גלי צה\"ל", "גלצ",
                       "כאן חדשות", "ערוץ 14", "רדיו", "eco99", "eco99fm", "קול ברמה", "רדיו קול חי", "קול חי",
                       "רדיו ללא הפסקה", "BE106"],
    "כלכלה ועסקים": ["TheMarker", "כלכליסט", "גלובס", "ביזפורטל", "מרכז הנדל\"ן", "ice", "Bizportal",
                     "פאנדר", "Funder", "מגדילים", "דבר כלכלה", "כלכלה", "Calcalist", "Investing.com", "פורבס ישראל", "מגזין פורטפוליו -", "קריפטו ג'ונגל"],
    "ספורט": ["Sport5", "ספורט 1", "ONE", "ספורט5", "וואלה ספורט", "ספורט", "SPORT1", "Sport1", "מועדון הכדורגל מכבי תל אביב", "365Scores", "ScoreBat", "ישראל ספורט"],
    "תיירות ופנאי": ["PassportNews", "למטייל", "טיים אאוט", "פנאי פלוס", "National Geographic", "TMI",
                     "תיירות", "טיולים", "Travelist", "lametayel", "גו טרוול", "Go Travel", "פספורטניוז",
                     "השף הלבן", "אוכל", "אוטו", "Gadgety", "אתר הרכב של ישראל", "Wheel חדשות ומבצעי רכב", "EuroMix", "Gplanet", "שוונג", "מגזין קנאביס", "בלינקר"],
    "דתי וחרדי": ["כיכר השבת", "בחדרי חרדים", "חב״ד און ליין", "חב\"ד אינפו", "COL", "קול ברמה", "המבשר",
                  "בהדרי חרדים", "JDN", "אמס", "ערוץ 7", "סרוגים", "הידברות", "בית חב\"ד", "כיפה", "זו הדרך"],
    "מקומי": ["מיינט", "חי פה", "באר שבע נט", "ירוק", "haifa.muni.il", "עיריית", "כפר סבא", "מקומון",
              "שבע", "חיפה", "ירושלים", "בבלי", "פורטל רחובות", "יום יום באילת", "שיחה מקומית", "כפרניק"],
}
TYPE_ORDER = ["חדשות כללי", "טלוויזיה ורדיו", "כלכלה ועסקים", "ספורט", "תיירות ופנאי", "דתי וחרדי", "מקומי", "אחר"]
DROP_SOURCES = {"懂球帝", "All Football"}
SPORT_SITES = ("sport5", "one.co.il", "sport1")


def outlet_type(source, site):
    s = source.strip()
    for t in TYPE_ORDER[:-1]:
        if s in OUTLET_TYPE[t]:
            return t
    low = (site or "").lower()
    if any(x in low for x in SPORT_SITES):
        return "ספורט"
    for t in TYPE_ORDER[:-1]:
        if any(k in s for k in OUTLET_TYPE[t] if len(k) > 3):
            return t
    if ".muni." in low or "gov.il" in low:
        return "מקומי" if ".muni." in low else "אחר"
    return "אחר"


def norm(t):
    t = re.sub(r"\s*[-|]\s*(TheMarker|N12|בעולם|שוק ההון|הארץ|כלכליסט|גלובס)\b.*$", "", t)
    return re.sub(r"[\W_]+", "", t)


PREFIX = "(?:^|[\\s\"'(\\-–:,.״׳])[והבלמשכה]{0,3}"


def mentions(title, terms):
    return any(re.search(PREFIX + re.escape(t), title) for t in terms)


def topics_of(title, extra):
    found = []
    for name in TOPIC_ORDER[:-1]:
        words = TOPICS[name] + extra.get(name, [])
        if any(w in title for w in words):
            found.append(name)
    return found or ["אחר"]


def israel_now():
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("Asia/Jerusalem"))
    except Exception:
        return datetime.now()


def week_start(d):
    return (d - timedelta(days=d.weekday())).date().isoformat()


def load(country):
    rows = {}
    for path in (os.path.join(FEED, country, "archive.jsonl"),):
        if os.path.exists(path):
            for line in open(path, encoding="utf-8"):
                if line.strip():
                    x = json.loads(line)
                    rows.setdefault(x["link"], x)
    return list(rows.values())


def build(country):
    cfg = COUNTRY[country]
    seen_titles = set()
    items, dropped = [], Counter()
    for x in sorted(load(country), key=lambda x: x["date"]):
        if x["date"] < START or x["source"] in DROP_SOURCES:
            continue
        key = norm(x["title"])
        if key in seen_titles:
            dropped["כפילות"] += 1
            continue
        seen_titles.add(key)
        t = x["title"]
        if any(re.search(p, t) for p in cfg["noise"]):
            dropped["לא קשור (שם או מילה זהה)"] += 1
            continue
        d = datetime.fromisoformat(x["date"])
        src = x["source"]
        if src.lower() == "ynet":
            src = "YNET"
        sport = outlet_type(src, x.get("site", "")) == "ספורט"
        tps = topics_of(t, cfg["extra_topics"])
        if sport and "ספורט" not in tps:
            tps = ["ספורט"] + [p for p in tps if p != "אחר"]
        items.append({
            "t": t, "s": src, "d": d.date().isoformat(), "l": x.get("url") or x["link"],
            "h": mentions(t, cfg["terms"]),            # country named in the headline
            "il": "ישראל" in t or "ישראלי" in t or "נתניהו" in t,
            "tp": tps, "ty": outlet_type(src, x.get("site", "")),
        })
    return items, dropped


def summarize(all_items):
    # Charts count only stories with the country in the headline: Google also matches a word
    # deep in the article text, and those body-only hits are often not about the country.
    items = [it for it in all_items if it["h"]]
    by_month = defaultdict(lambda: [0, 0])
    by_week = Counter()
    for it in items:
        m = it["d"][:7]
        by_month[m][0] += 1
        by_week[week_start(datetime.fromisoformat(it["d"]))] += 1
    out_src = Counter(it["s"] for it in items)
    out_type = Counter(it["ty"] for it in items)
    out_topic = Counter(p for it in items for p in it["tp"])
    topic_month = defaultdict(Counter)
    for it in items:
        for p in it["tp"]:
            topic_month[p][it["d"][:7]] += 1
    peaks = []
    for wk, n in by_week.most_common(5):
        s = datetime.fromisoformat(wk).date()
        e = s + timedelta(days=6)
        inside = [it for it in items if s.isoformat() <= it["d"] <= e.isoformat()]
        tc = Counter(p for it in inside for p in it["tp"] if p != "אחר")
        peaks.append({"week": wk, "n": n, "topic": tc.most_common(1)[0][0] if tc else "אחר",
                      "examples": [it["t"] for it in sorted(inside, key=lambda i: i["d"])[:3]]})
    return {
        "total": len(items),
        "body": len(all_items) - len(items),
        "israel": sum(it["il"] for it in items),
        "outlets": len(out_src),
        "months": [[m, *by_month[m]] for m in sorted(by_month)],
        "weeks": sorted(by_week.items()),
        "sources": out_src.most_common(15),
        "types": [[t, out_type[t]] for t in TYPE_ORDER if out_type[t]],
        "topics": [[t, out_topic[t]] for t in TOPIC_ORDER if out_topic[t]],
        "topic_month": {t: dict(topic_month[t]) for t in TOPIC_ORDER if topic_month[t]},
        "peaks": peaks,
    }


def main():
    """One folder per embassy: data/<country>/ holds only that country's dashboard and
    headlines, plus the monthly counts of its comparison countries (counts only, no headlines)."""
    built = israel_now().strftime("%Y-%m-%d %H:%M")
    this_month = israel_now().strftime("%Y-%m")
    compare, dash, all_items = {}, {}, {}
    for c in COUNTRY:
        items, dropped = build(c)
        heads = Counter(it["d"][:7] for it in items if it["h"])
        # full months only: the current month is still running
        compare[c] = {"name": COUNTRY[c]["name"],
                      "months": [[m, heads[m]] for m in sorted(heads) if m < this_month]}
        if COUNTRY[c].get("compare_only"):
            print(c, "compare only:", sum(heads.values()), "headline stories,", dict(dropped))
            continue
        s = summarize(items)
        s["name"] = COUNTRY[c]["name"]
        s["dropped"] = dict(dropped)
        s["compare"] = [c] + COUNTRY[c]["compare"]
        dash[c], all_items[c] = s, items
        print(c, s["total"], "headline stories,", s["body"], "body-only,", s["outlets"], "outlets,",
              "dropped", dict(dropped))
        print("  types", s["types"])
        print("  topics", s["topics"])
    for c, s in dash.items():
        folder = os.path.join(OUT, c)
        os.makedirs(folder, exist_ok=True)
        out = {"built": built, "start": START, "countries": {c: s},
               "compare": {k: compare[k] for k in s["compare"]}}
        with open(os.path.join(folder, "dashboard.json"), "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
        with open(os.path.join(folder, f"items-{c}.json"), "w", encoding="utf-8") as f:
            json.dump(sorted(all_items[c], key=lambda i: i["d"], reverse=True), f,
                      ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
