"""Render the page with made-up data and take the screenshots shown in the README.

    pip install playwright && playwright install chromium
    python tools/screenshot.py [--lang en] [--out docs] [--channel chrome]

No server, no Google account and no real visitor is involved: a browser loads
the files of static/ and every /api/ request is answered from the data this
script invents (the same every run). It doubles as a way to look at the page
before setting anything up: add --keep-open.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ORIGIN = "http://sitestats.demo"
SITE = "yourname.github.io"
OWNER = "yourname"
TODAY = date(2026, 6, 30)
FIRST = date(2025, 9, 1)
DAYS = 90

# (country, code, city, region, weight, language, language code)
PLACES = [
    ("United States", "US", "Mountain View", "California", 9, "English", "en-us"),
    ("United States", "US", "Seattle", "Washington", 5, "English", "en-us"),
    ("United States", "US", "Boston", "Massachusetts", 5, "English", "en-us"),
    ("United States", "US", "New York", "New York", 4, "English", "en-us"),
    ("United States", "US", "Austin", "Texas", 2, "English", "en-us"),
    ("United Kingdom", "GB", "London", "England", 6, "English", "en-gb"),
    ("United Kingdom", "GB", "Cambridge", "England", 3, "English", "en-gb"),
    ("Germany", "DE", "Berlin", "Berlin", 4, "German", "de-de"),
    ("Germany", "DE", "Munich", "Bavaria", 3, "German", "de-de"),
    ("China", "CN", "Beijing", "Beijing", 5, "Chinese", "zh-cn"),
    ("China", "CN", "Shanghai", "Shanghai", 4, "Chinese", "zh-cn"),
    ("China", "CN", "Shenzhen", "Guangdong Province", 3, "Chinese", "zh-cn"),
    ("Singapore", "SG", "Singapore", "", 5, "English", "en-sg"),
    ("Japan", "JP", "Tokyo", "Tokyo", 4, "Japanese", "ja"),
    ("India", "IN", "Bengaluru", "Karnataka", 4, "English", "en-in"),
    ("Canada", "CA", "Toronto", "Ontario", 3, "English", "en-ca"),
    ("Australia", "AU", "Sydney", "New South Wales", 3, "English", "en-au"),
    ("Australia", "AU", "Melbourne", "Victoria", 2, "English", "en-au"),
    ("France", "FR", "Paris", "Île-de-France", 3, "French", "fr-fr"),
    ("Brazil", "BR", "São Paulo", "State of São Paulo", 2, "Portuguese", "pt-br"),
    ("South Korea", "KR", "Seoul", "Seoul", 3, "Korean", "ko-kr"),
    ("Netherlands", "NL", "Amsterdam", "North Holland", 2, "Dutch", "nl-nl"),
]
# (device, browser, system, system with version, screen, phone, weight)
DEVICES = [
    ("desktop", "Chrome", "Macintosh", "Macintosh Intel 10.15", "1512x982", "", 8),
    ("desktop", "Chrome", "Windows", "Windows 11", "1920x1080", "", 9),
    ("desktop", "Edge", "Windows", "Windows 11", "2560x1440", "", 3),
    ("desktop", "Firefox", "Linux", "Linux x86_64", "1920x1080", "", 3),
    ("desktop", "Safari", "Macintosh", "Macintosh Intel 10.15", "1728x1117", "", 3),
    ("mobile", "Safari", "iOS", "iOS 19.5", "393x852", "iPhone", 4),
    ("mobile", "Chrome", "Android", "Android 16", "412x915", "Pixel 9", 2),
]
# (page, weight, typical seconds)
PAGES = [("/", 10, 25), ("/projects/", 5, 40), ("/projects/paper-notes/", 4, 95), ("/blog/", 3, 20),
         ("/blog/reading-papers-faster/", 5, 140), ("/blog/a-year-of-self-hosting/", 3, 110), ("/cv/", 3, 45)]
# (source, medium, referrer, weight)
SOURCES = [("(direct)", "(none)", "", 10), ("google", "organic", "https://www.google.com/", 6),
           ("github.com", "referral", "https://github.com/", 5), ("scholar.google.com", "referral", "https://scholar.google.com/", 3),
           ("news.ycombinator.com", "referral", "https://news.ycombinator.com/", 2), ("bing", "organic", "https://www.bing.com/", 1),
           ("linkedin.com", "referral", "https://www.linkedin.com/", 2)]
# (page it is on, url, text)
LINKS = [("/", f"https://github.com/{OWNER}", "GitHub"), ("/", f"https://scholar.google.com/citations?user={OWNER}", "Google Scholar"),
         ("/projects/paper-notes/", f"https://github.com/{OWNER}/paper-notes", "Code"), ("/cv/", f"https://www.linkedin.com/in/{OWNER}", "LinkedIn"),
         ("/projects/", f"https://github.com/{OWNER}/dotfiles", "dotfiles"), ("/blog/a-year-of-self-hosting/", "https://www.naturalearthdata.com/", "Natural Earth")]
REPOS = [("paper-notes", 212), ("dotfiles", 48), ("sitestats-demo", 17), (f"{OWNER}.github.io", 3)]
QUERIES = ["yourname", "yourname github", "reading papers faster", "self hosting one year", "paper notes template",
           "how to read research papers quickly", "yourname cv", "personal site visitor statistics"]


def weighted(rng: random.Random, rows: list, weight_at: int):
    return rng.choices(rows, weights=[row[weight_at] for row in rows])[0]


def clock(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def make_visitors(rng: random.Random) -> list[dict]:
    """Every visitor of the last DAYS days, each as the server would send them."""
    people = []  # a person keeps place, device and the first day they were seen

    def new_person(day: date) -> dict:
        person = {"place": weighted(rng, PLACES, 4), "device": weighted(rng, DEVICES, 6), "first": day,
                  "origin": weighted(rng, SOURCES, 3), "returns": rng.choice([0.0] * 120 + [0.03] * 3 + [0.15, 0.4])}
        people.append(person)
        return person

    visits = []
    for back in range(DAYS - 1, -1, -1):
        day = TODAY - timedelta(days=back)
        coming = [p for p in people if rng.random() < p["returns"]]
        fresh = max(2, round(rng.gauss(13, 3.5) * (0.6 if day.weekday() >= 5 else 1) * (1 + (DAYS - back) / 260)))
        if back == 0:  # today is not over yet
            coming, fresh = coming[:1], 5
        for person in coming + [new_person(day) for _ in range(fresh)]:
            visits.append(make_visit(rng, person, day, last_minute=11 * 60 if back == 0 else 24 * 60 - 1))
    by_person = defaultdict(dict)
    for visit in visits:
        by_person[id(visit["person"])][visit["day"]] = len(visit["sessions"])
    for visit in visits:
        on = by_person[id(visit.pop("person"))]
        visit["came"] = {"days": len(on), "sessions": sum(on.values()), "dates": sorted(on)}
    return visits


def make_visit(rng: random.Random, person: dict, day: date, last_minute: int) -> dict:
    country, _, city, region, _, language, code = person["place"]
    device, browser, system, version, screen, phone, _ = person["device"]
    sessions, seconds = [], defaultdict(int)
    minute = rng.randrange(0, max(1, last_minute - 40))
    for index in range(rng.choice([1, 1, 1, 1, 2])):
        source, medium, referrer, _ = person["origin"] if index == 0 and person["first"] == day else weighted(rng, SOURCES, 3)
        page = weighted(rng, PAGES, 1)
        steps, start, came_from = [], minute, referrer
        for _ in range(rng.choice([1, 1, 1, 2, 2, 3])):
            step = {"time": clock(minute), "kind": "view", "page": page[0], "count": 1}
            if came_from:
                step["referrer"] = came_from
            steps.append(step)
            stay = max(0, round(rng.gauss(page[2], page[2] * 0.6))) if rng.random() < 0.7 else 0
            seconds[page[0]] += stay
            for on_page, url, text in LINKS:
                if on_page == page[0] and rng.random() < 0.22:
                    steps.append({"time": clock(minute), "kind": "click", "url": url, "count": 1, "text": text})
            minute = min(last_minute, minute + max(1, stay // 60))
            if stay > page[2] * 0.9 and rng.random() < 0.6:
                steps.append({"time": clock(minute), "kind": "scroll", "page": page[0], "count": 1})
            came_from = f"https://{SITE}{page[0]}"
            page = weighted(rng, PAGES, 1)
        sessions.append({"start": clock(start), "end": clock(minute), "source": source, "medium": medium, "steps": steps})
        minute = min(last_minute, minute + rng.randrange(45, 400))
    every = [step for session in sessions for step in session["steps"]]
    views = Counter(step["page"] for step in every if step["kind"] == "view")
    return {
        "person": person, "day": day.isoformat(), "start": sessions[0]["start"], "end": sessions[-1]["end"],
        "country": country, "city": city, "browser": browser, "system": system, "screen": screen,
        "device": device, "language": language, "engaged_seconds": sum(seconds.values()), "first_visit": person["first"] == day,
        "region": region, "language_code": code, "system_version": version,
        "first_source": f"{person['origin'][0]} / {person['origin'][1]}",
        "pages": sorted(({"page": p, "views": n, "seconds": seconds[p]} for p, n in views.items()), key=lambda p: -p["seconds"]),
        "views": sum(views.values()), "clicks": sum(1 for step in every if step["kind"] == "click"),
        "sessions": sessions, "first_seen": person["first"].isoformat(), "phone": phone,
    }


def ranked(counter: Counter) -> list[dict]:
    return [{"label": label, "value": value} for label, value in counter.most_common()]


def make_payloads(rng: random.Random, visits: list[dict], language: str) -> dict[str, dict]:
    """The answers of /api/stats, /api/visitors, /api/github, /api/search and /api/realtime for the 30-day view."""
    start = TODAY - timedelta(days=29)
    inside = [v for v in visits if v["day"] >= start.isoformat()]
    local = {"pulled_at": 0, "pulling": False, "error": None, "today": TODAY.isoformat(), "site": SITE,
             "timezone": "London", "pages_note": ""}
    days = [start + timedelta(days=n) for n in range(30)]
    stamp = f"{TODAY.isoformat()}T11:42:00+01:00"

    def numbers(rows: list[dict]) -> dict:
        return {"visitors": len(rows), "views": sum(v["views"] for v in rows)}

    codes = {place[0]: place[1] for place in PLACES}
    countries = Counter(v["country"] for v in inside)
    views, people, seconds, scrolls, landing, sources, links = Counter(), Counter(), Counter(), Counter(), Counter(), Counter(), Counter()
    for v in inside:
        for page in v["pages"]:
            views[page["page"]] += page["views"]
            people[page["page"]] += 1
            seconds[page["page"]] += page["seconds"]
        for session in v["sessions"]:
            sources[(session["source"], session["medium"])] += 1
            landing[session["steps"][0]["page"].rstrip("/") or "/"] += 1
            on_page = "/"
            for step in session["steps"]:
                on_page = step.get("page", on_page)
                if step["kind"] == "scroll":
                    scrolls[step["page"]] += 1
                if step["kind"] == "click":
                    links[(on_page, step["url"], step["text"])] += 1
    sessions = sum(len(v["sessions"]) for v in inside)
    returning = sum(1 for v in inside if v["first_seen"] < start.isoformat())
    stats = {
        "fetched_at": stamp, "local": dict(local),
        "range": {"key": "30d", "start": start.isoformat(), "end": TODAY.isoformat(), "first": FIRST.isoformat(), "today": TODAY.isoformat()},
        "headline": {"today": numbers([v for v in visits if v["day"] == TODAY.isoformat()]),
                     "last7": numbers([v for v in visits if v["day"] >= (TODAY - timedelta(days=6)).isoformat()]), "last30": numbers(inside)},
        "totals": {**numbers(inside), "new_visitors": len(inside) - returning, "sessions": sessions},
        "series": {"unit": "day", "points": [{"label": d.isoformat(), **numbers([v for v in inside if v["day"] == d.isoformat()])} for d in days]},
        "engagement": {"rate": sum(1 for v in inside if v["engaged_seconds"] > 10) / len(inside),
                       "session_seconds": round(sum(v["engaged_seconds"] for v in inside) / sessions),
                       "views_per_session": sum(v["views"] for v in inside) / sessions, "new": len(inside) - returning, "returning": returning},
        "countries": [{"label": c, "code": codes[c], "value": n} for c, n in countries.most_common()],
        "country_count": len(countries),
        "country_map": [{"label": c, "code": codes[c], "value": n} for c, n in countries.most_common()],
        "cities": [{"label": city, "country": country, "value": n}
                   for (country, city), n in Counter((v["country"], v["city"]) for v in inside).most_common()],
        "pages": [{"label": p, "value": n, "visitors": people[p]} for p, n in views.most_common()],
        "page_time": sorted(({"label": p, "visitors": people[p], "value": round(seconds[p] / people[p])} for p in views), key=lambda r: -r["value"]),
        "scrolls": [{"label": p, "value": n, "views": views[p]} for p, n in scrolls.most_common()],
        "landing": ranked(landing),
        "languages": ranked(Counter(v["language"] for v in inside)),
        "browsers": ranked(Counter(v["browser"] for v in inside)),
        "systems": ranked(Counter(v["system"] for v in inside)),
        "sources": [{"source": s, "medium": m, "value": n} for (s, m), n in sources.most_common()],
        "devices": ranked(Counter(v["device"] for v in inside)),
        "outbound": [{"page": p, "url": u, "text": t, "value": n} for (p, u, t), n in links.most_common()],
        "outbound_total": sum(links.values()), "outbound_cutover": FIRST.isoformat(),
    }

    def person(v: dict) -> tuple:
        return (v["country"], v["city"], v["browser"], v["system"], v["screen"], v["first_seen"])

    latest = {person(v): v for v in visits}
    regulars = sorted((v for v in latest.values() if v["came"]["days"] > 1), key=lambda v: (-v["came"]["days"], -v["came"]["sessions"]))
    listing = sorted(inside, key=lambda v: (v["day"], v["start"]), reverse=True)
    visitors = {
        "live": [{"day": TODAY.isoformat(), "start": "11:31", "end": "11:39", "country": "Germany", "city": "Berlin", "device": "desktop",
                  "steps": [{"time": "11:31", "kind": "view", "title": "Reading papers faster", "count": 1},
                            {"time": "11:39", "kind": "scroll", "title": "", "count": 1}]}],
        "regulars": regulars[:15], "regular_count": len(regulars), "kept_since": (TODAY - timedelta(days=DAYS - 1)).isoformat(),
        "range": {"start": start.isoformat(), "end": TODAY.isoformat()}, "first_day": start.isoformat(),
        "total": len(inside), "ga_visitors": len(inside) - 7, "visitors": listing, "local": dict(local),
    }

    traffic = {d: {name: (max(0, round(rng.gauss(9, 4) * weight)), max(0, round(rng.gauss(4, 2) * weight)))
                   for (name, _), weight in zip(REPOS, (1, 0.35, 0.2, 0.1))} for d in days}
    repos = [{"label": name, "stars": stars, "views": sum(traffic[d][name][0] for d in days),
              "views_daily_uniques": sum(round(traffic[d][name][0] * 0.55) for d in days),
              "clones": sum(traffic[d][name][1] for d in days), "clones_daily_uniques": sum(round(traffic[d][name][1] * 0.8) for d in days)}
             for name, stars in REPOS]
    github = {
        "fetched_at": "2026-06-30T10:00:00+00:00", "local": dict(local), "owner": OWNER,
        "range": {"start": start.isoformat(), "end": TODAY.isoformat()}, "first_day": start.isoformat(),
        "series": {"unit": "day", "points": [{"label": d.isoformat(), "views": sum(v[0] for v in traffic[d].values()),
                                              "clones": sum(v[1] for v in traffic[d].values())} for d in days]},
        "repos": repos, "views_total": sum(r["views"] for r in repos), "clones_total": sum(r["clones"] for r in repos),
        "referrers": [{"label": label, "repo": repo, "value": value, "visitors": people_}
                      for label, repo, value, people_ in (("github.com", "paper-notes", 61, 38), ("Google", "paper-notes", 44, 31),
                                                          (SITE, "paper-notes", 29, 21), ("news.ycombinator.com", "paper-notes", 18, 16),
                                                          (SITE, "dotfiles", 9, 7), ("Bing", "paper-notes", 6, 6))],
    }

    def search_row(label: str, impressions: int, position: float) -> dict:
        clicks = round(impressions * min(0.6, 0.9 / position) * rng.uniform(0.6, 1.1))
        return {"label": label, "clicks": clicks, "impressions": impressions, "ctr": clicks / impressions, "position": position}

    queries = sorted((search_row(q, rng.randrange(20, 420), round(rng.uniform(1.2, 14), 1)) for q in QUERIES), key=lambda r: (-r["clicks"], -r["impressions"]))
    pages = sorted((search_row(f"https://{SITE}{p[0]}", rng.randrange(60, 900), round(rng.uniform(2, 12), 1)) for p in PAGES), key=lambda r: -r["clicks"])
    points = [{"label": d.isoformat(), "clicks": max(0, round(rng.gauss(7, 3))), "impressions": max(0, round(rng.gauss(95, 25)))} for d in days[:-2]]
    clicks, impressions = sum(p["clicks"] for p in points), sum(p["impressions"] for p in points)
    search = {
        "fetched_at": "2026-06-30T10:00:00+00:00", "local": dict(local), "site": f"https://{SITE}/", "added": FIRST.isoformat(),
        "range": {"start": start.isoformat(), "end": TODAY.isoformat()}, "first_day": points[0]["label"], "last_day": points[-1]["label"],
        "totals": {"clicks": clicks, "impressions": impressions, "ctr": clicks / impressions, "position": 6.4},
        "series": {"unit": "day", "points": points}, "queries": queries, "query_count": 37, "pages": pages,
    }

    per_minute = [0] * 30
    for minutes_ago, count in ((0, 1), (1, 2), (3, 1), (8, 1), (9, 2), (15, 1), (22, 1)):
        per_minute[minutes_ago] = count
    realtime = {
        "fetched_at": stamp, "active_users": 3, "per_minute": per_minute,
        "countries": [{"label": "Germany", "value": 1}, {"label": "United States", "value": 1}, {"label": "Japan", "value": 1}],
        "pages": [{"label": "Reading papers faster", "value": 2}, {"label": "Your Name", "value": 2}, {"label": "Projects", "value": 1}],
        "page_views": 5, "outbound_clicks": 1, "reading": {"error": None, "tokens_left": 171000, "every": 300},
    }
    return {"stats": stats, "visitors": visitors, "github": github, "search": search, "realtime": realtime, "pull": {"started": True}}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lang", default="en", help="the page's language (en, zh)")
    ap.add_argument("--out", default=str(REPO / "docs"), help="folder the PNG files go to")
    ap.add_argument("--channel", default=None, help="use an installed browser, e.g. chrome, instead of Playwright's own")
    ap.add_argument("--keep-open", action="store_true", help="open a visible browser and leave it open instead of taking screenshots")
    args = ap.parse_args()
    from playwright.sync_api import sync_playwright  # here, so that --help works without it

    rng = random.Random(7)
    payloads = make_payloads(rng, make_visitors(rng), args.lang)
    types = {".js": "text/javascript", ".css": "text/css", ".json": "application/json"}

    def answer(route) -> None:
        path = route.request.url[len(ORIGIN):].split("?")[0]
        if path == "/":
            page = (REPO / "static" / "index.html").read_text(encoding="utf-8").replace("{{lang}}", args.lang)
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=page)
        elif path.startswith("/static/"):
            file = REPO / path.lstrip("/")
            route.fulfill(status=200, content_type=types.get(file.suffix, "text/plain") + "; charset=utf-8", body=file.read_bytes())
        elif path.startswith("/api/") and path[5:] in payloads:
            route.fulfill(status=200, content_type="application/json", body=json.dumps(payloads[path[5:]]))
        else:
            route.fulfill(status=404, body="")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as play:
        browser = play.chromium.launch(channel=args.channel, headless=not args.keep_open)
        page = browser.new_page(viewport={"width": 1240, "height": 900}, device_scale_factor=2)
        page.route(ORIGIN + "/**", answer)
        page.goto(ORIGIN + "/")
        page.wait_for_function("document.querySelectorAll('#visitors .vr').length > 0 && document.querySelector('#map svg')")
        if args.keep_open:
            page.wait_for_event("close", timeout=0)
            return
        page.wait_for_timeout(500)
        # 1. the overview, from the top down to the end of the map
        bottom = page.evaluate("document.querySelector('.map-card').getBoundingClientRect().bottom + window.scrollY")
        page.screenshot(path=str(out / "overview.png"), full_page=True, clip={"x": 0, "y": 0, "width": 1240, "height": bottom + 24})
        # 2. the visitors, with two of them unfolded
        page.click("button[data-tab='visitors']")
        page.wait_for_timeout(300)
        rows = page.locator("#visitors .vr-head")
        busy = page.evaluate("""[...document.querySelectorAll('#visitors .vr-head')].map((h, i) => [h.querySelectorAll('.v-tag').length, i])
            .filter(x => x[1] < 12).sort((a, b) => b[0] - a[0]).slice(0, 2).map(x => x[1]).sort((a, b) => b - a)""")
        for index in busy:  # from the bottom up, so the rows above do not move
            rows.nth(index).click()
        page.wait_for_timeout(300)
        bottom = page.evaluate("[...document.querySelectorAll('#visitors .vr.open')].pop().getBoundingClientRect().bottom + window.scrollY")
        page.screenshot(path=str(out / "visitors.png"), full_page=True, clip={"x": 0, "y": 0, "width": 1240, "height": bottom + 16})
        browser.close()
    print("wrote", out / "overview.png", "and", out / "visitors.png")


if __name__ == "__main__":
    main()
