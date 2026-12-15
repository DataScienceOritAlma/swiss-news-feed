"""Hebrew search terms per country, for the embassy media-monitoring archive.

Google News matches whole words, so the Hebrew prefixed forms (ב/ל/מ/ו) need their own query.
Keep every query short: each one is a separate request, and Google rate-limits (429).
"""
COUNTRIES = {
    "switzerland": [
        "שווייץ", "שוויץ",
        "לשווייץ OR בשווייץ OR משווייץ OR ושווייץ OR לשוויץ OR בשוויץ OR משוויץ OR ושוויץ",
        "השווייצרי OR השווייצרית OR שווייצרי OR שווייצרית OR שוויצרי OR שוויצרית",
        "ציריך OR ז'נבה OR באזל OR לוזאן OR לוצרן OR לוגאנו",
        'דאבוס OR אינטרלאקן OR צרמט OR "סנט מוריץ"',
    ],
    "austria": [
        "אוסטריה",
        "באוסטריה OR לאוסטריה OR מאוסטריה OR ואוסטריה",
        "האוסטרי OR האוסטרית OR אוסטרי OR אוסטרית OR אוסטרים",
        "וינה OR זלצבורג OR אינסברוק OR טירול OR גראץ",
    ],
    "hungary": [
        "הונגריה",
        "בהונגריה OR להונגריה OR מהונגריה OR והונגריה",
        "ההונגרי OR ההונגרית OR הונגרי OR הונגרית OR הונגרים",
        "בודפשט OR דברצן OR באלטון OR אורבן",
    ],
    "argentina": [
        "ארגנטינה",
        "בארגנטינה OR לארגנטינה OR מארגנטינה OR וארגנטינה",
        "הארגנטינאי OR הארגנטינאית OR ארגנטינאי OR ארגנטינאית OR ארגנטינאים",
        '"בואנוס איירס" OR מיליי OR פטגוניה',
    ],
    "czechia": [
        "צ'כיה OR צ׳כיה",
        "בצ'כיה OR לצ'כיה OR מצ'כיה OR וצ'כיה",
        "הצ'כי OR הצ'כית OR צ'כי OR צ'כית OR צ'כים",
        "פראג OR ברנו OR \"קרלובי וארי\"",
    ],
    "germany": [
        "גרמניה",
        "בגרמניה OR לגרמניה OR מגרמניה OR וגרמניה",
        "הגרמני OR הגרמנית OR גרמני OR גרמנית OR גרמנים",
        "ברלין OR מינכן OR פרנקפורט OR המבורג OR בונדסטאג",
    ],
}
