"""sitestats: who visits a static personal site, on one page.

    python server.py [--host 127.0.0.1] [--port 8137]

INSTALL.md is the way in for a new installation; settings are in config.py.

Reads Google Analytics 4 through a read-only service account and serves the
page in static/. The page is drawn from local copies on disk (store.py): a
view is pulled from Google when there is no copy of it, and again in the
background when Google may have newer numbers; opening the page pulls every
range ahead, and so does a timer. Optionally also reads Google Search Console
with the same service account (search.py) and the traffic of the owner's
public GitHub repositories, whose history it keeps on disk (github.py).

Access: only requests from this machine are answered, unless config.MAY_READ
says who else may read.
"""

from __future__ import annotations

import argparse
import json
import threading
import time
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

import config
from ga import GA, GAError
from github import GitHubTraffic
from live import LiveVisitors
from reports import Reports
from search import SearchConsole, SearchError
from store import LocalStore
from views import RANGES, View
from visitors import Visitors

LOCAL_IPS = {"127.0.0.1", "::1", "::ffff:127.0.0.1"}
# The page a client is shown when config.MAY_READ turns it away and there is a login to send it to.
LOGIN_TEXT = {
    "en": {"title": "Log in first", "before": "Log in on the ", "link": "login page", "after": ", then come back and reload this page."},
    "zh": {"title": "需要先登录", "before": "请先在", "link": "登录页", "after": "登录，再回来刷新本页。"},
}

config.check()

STATIC = Path(__file__).resolve().parent / "static"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8",
         ".svg": "image/svg+xml"}


ANALYTICS = GA(config.PROPERTY_ID, config.KEY_FILE)
REPORTS = Reports(ANALYTICS)
VISITORS = Visitors(ANALYTICS, date.fromisoformat(config.OUTBOUND_CUTOVER), config.TIMEZONE)
# The two optional sections: None while their setting is empty.
GITHUB = GitHubTraffic(config.GITHUB_OWNER, config.GITHUB_STORE, config.GH) if config.GITHUB_OWNER else None
SEARCH = SearchConsole(config.SEARCH_SITE, config.KEY_FILE, config.SEARCH_ADDED) if config.SEARCH_SITE else None
OFF = {"off": True, "local": {"pulling": False, "error": None}}  # what the page gets for a section that is not set up
STORE = LocalStore(config.STORE_DIR)
LIVE = LiveVisitors(ANALYTICS, config.LIVE_STORE, config.TIMEZONE)


class Copies:
    """The local copies the page is drawn from, and when each is pulled from its remote."""

    def __init__(self):
        self._ahead = threading.Lock()  # held while the pull ahead of the page runs
        self._filling = threading.Lock()  # held while days without a visitor copy are pulled together

    def view(self, text: str) -> View:
        today = datetime.now(ZoneInfo(config.TIMEZONE)).date()
        return View.parse(text, today, date.fromisoformat(config.FIRST_DATE))

    def stats(self, view: View) -> dict:
        return STORE.read(*self._stats(view))

    def search(self, view: View) -> dict:
        if SEARCH is None:
            return json.loads(json.dumps(OFF))
        return STORE.read(*self._search(view))

    def github(self, view: View) -> dict:
        if GITHUB is None:
            return json.loads(json.dumps(OFF))
        return GITHUB.report(view.start, view.end, monthly=view.unit == "month")

    def visitors(self, view: View) -> dict:
        """The visitors of every day of the view, most recent first. Kept one copy per day."""
        key = lambda day: f"visitors/{day}"  # noqa: E731
        settled = lambda day: (view.today - day).days >= config.STATS_SETTLED_DAYS  # noqa: E731
        # Every day GA still has is kept locally, not only the days of the view: how often a
        # visitor came is counted over all of them. Days without a copy, or with a copy from
        # before a field was added, are pulled in one go instead of one pull per day.
        kept = [view.today - timedelta(days=n) for n in range(config.VISITORS_KEPT_DAYS, -1, -1)]
        with self._filling:
            missing = [day for day in kept if (STORE.payload(key(day)) or {}).get("version") != Visitors.VERSION]
            if missing:
                pulled = VISITORS.days(missing[0], missing[-1])
                for day in missing:
                    old, new = STORE.payload(key(day)), pulled[day.isoformat()]
                    if old and old["visitors"] and not new["visitors"]:
                        # GA no longer has the day: keep the stored visitors, without the newer fields
                        new = {**old, "version": Visitors.VERSION}
                    STORE.put(key(day), day.isoformat(), new, settled(day))
        days = [view.start + timedelta(days=n) for n in range((view.end - view.start).days + 1)]
        days = [day for day in days if STORE.has(key(day))]
        copies = [STORE.read(key(day), day.isoformat(), config.STATS_MAX_AGE,
                             lambda day=day: VISITORS.days(day, day)[day.isoformat()],
                             lambda payload, day=day: settled(day)) for day in days]

        # The same person on different days: the same traits and the same first day GA saw them.
        person = lambda v: (tuple(v[t] for t in ("country", "city", "browser", "system", "screen", "first_seen"))  # noqa: E731
                            if v.get("first_seen") else None)
        came: dict[tuple, dict[str, int]] = {}  # person -> day -> sessions that day
        latest: dict[tuple, dict] = {}
        for stored in STORE.keys("visitors"):
            for v in STORE.payload(stored)["visitors"]:
                if person(v):
                    came.setdefault(person(v), {})[v["day"]] = len(v["sessions"])
                    latest[person(v)] = v

        def with_history(v: dict) -> dict:
            on = came.get(person(v), {v["day"]: len(v["sessions"])})
            return {**v, "came": {"days": len(on), "sessions": sum(on.values()), "dates": sorted(on)}}

        visitors = [with_history(v) for copy in reversed(copies) for v in reversed(copy["visitors"])]
        regulars = sorted((with_history(latest[who]) for who, on in came.items() if len(on) > 1),
                          key=lambda v: (-v["came"]["days"], -v["came"]["sessions"]))
        # What the realtime report saw later than the standard report reaches, for the two days it can be behind on.
        live = []
        for day, copy in reversed(list(zip(days, copies))):
            if (view.today - day).days <= 1:
                live += LIVE.after(day.isoformat(), max((v["end"] for v in copy["visitors"]), default=None))
        return {
            "live": live,
            # the visitors seen on the most days, over every day kept locally, whatever the view
            "regulars": regulars[:config.REGULARS_SHOWN],
            "regular_count": len(regulars),
            "kept_since": STORE.keys("visitors")[0].split("/")[1] if STORE.keys("visitors") else None,
            "range": {"start": view.start.isoformat(), "end": view.end.isoformat()},
            "first_day": days[0].isoformat() if days else None,  # the first day of the view there is a copy for
            "total": len(visitors),
            # the days' own visitor counts from GA, added up: someone who came on two days counts twice
            "ga_visitors": sum(copy["ga_visitors"] for copy in copies),
            "visitors": visitors[:config.VISITORS_SHOWN],
            "local": {"pulling": any(copy["local"]["pulling"] for copy in copies),
                      "error": next((copy["local"]["error"] for copy in copies if copy["local"]["error"]), None)},
        }

    def pull_ahead(self) -> None:
        """Bring every range, every day's visitors and GitHub up to date, in the background.

        Runs when the page is opened and on a timer (keep_pulling)."""
        def run() -> None:
            if not self._ahead.acquire(blocking=False):
                return
            try:
                if GITHUB:
                    GITHUB.refresh_if_older(config.GITHUB_MAX_AGE)
                for key in RANGES:
                    view = self.view(key)
                    STORE.refresh(*self._stats(view))
                    if SEARCH:
                        STORE.refresh(*self._search(view))
                try:
                    self.visitors(self.view("all"))  # every day's visitors, so no range has to wait for them
                except (GAError, OSError) as err:
                    print(f"pull ahead: visitors failed: {err}", flush=True)
            finally:
                self._ahead.release()
        threading.Thread(target=run, name="pull-ahead", daemon=True).start()

    def keep_pulling(self, every: float) -> None:
        """Pull ahead now and then every `every` seconds, whether or not anybody opens the page."""
        def loop() -> None:
            while True:
                self.pull_ahead()
                time.sleep(every)
        threading.Thread(target=loop, name="keep-pulling", daemon=True).start()

    # (key, covers, max_age, pull, settled) of a view's copy, as LocalStore takes them
    @staticmethod
    def _stats(view: View) -> tuple:
        return (f"stats/{view.key}", f"{view.covers} v{Reports.VERSION}", config.STATS_MAX_AGE, lambda: REPORTS.stats(view),
                lambda payload: view.age_days >= config.STATS_SETTLED_DAYS)

    @staticmethod
    def _search(view: View) -> tuple:
        # An answer without any day is not settled: Google may still fill a new property in.
        return (f"search/{view.key}", view.covers, config.SEARCH_MAX_AGE,
                lambda: SEARCH.report(view.start, view.end, monthly=view.unit == "month"),
                lambda payload: view.age_days >= config.SEARCH_SETTLED_DAYS and payload["first_day"] is not None)


COPIES = Copies()


def may_read(ip: str) -> bool:
    """Whether a client may read the page: this machine itself, or whoever config.MAY_READ lets in."""
    return config.MAY_READ(ip) if config.MAY_READ else ip in LOCAL_IPS


class Handler(BaseHTTPRequestHandler):
    server_version = "sitestats"

    def do_GET(self):  # noqa: N802
        parts = urlsplit(self.path)
        if not may_read(self.client_address[0]):
            return self._login_needed()
        if parts.path == "/":
            page = (STATIC / "index.html").read_text(encoding="utf-8")
            return self._send(200, page.replace("{{lang}}", config.LANGUAGE).encode(), TYPES[".html"])
        if parts.path.startswith("/static/") and ".." not in parts.path:
            return self._file(STATIC / parts.path[len("/static/"):])
        if parts.path == "/api/realtime":
            return self._answer(LIVE.block)
        if parts.path == "/api/pull":
            COPIES.pull_ahead()
            return self._json({"started": True})
        copies = {"/api/stats": COPIES.stats, "/api/search": COPIES.search, "/api/github": COPIES.github,
                  "/api/visitors": COPIES.visitors}
        if parts.path in copies:
            text = parse_qs(parts.query).get("view", ["30d"])[0]

            def copy() -> dict:
                view = COPIES.view(text)
                payload = copies[parts.path](view)
                payload["local"].update(today=view.today.isoformat(), site=config.SITE_HOST,
                                        timezone=config.TIMEZONE.split("/")[-1].replace("_", " "),
                                        pages_note=config.PAGES_NOTE)
                return payload
            return self._answer(copy)
        self._json({"error": "not found"}, 404)

    def _answer(self, make) -> None:
        try:
            self._json(make())
        except ValueError as err:  # a request that makes no sense, e.g. a day outside the data
            self._json({"error": str(err)}, 400)
        except GAError as err:
            self._json({"error": f"Google Analytics: {err}"}, 502)
        except SearchError as err:
            self._json({"error": f"Search Console: {err}"}, 502)
        except OSError as err:  # network trouble on the way to Google
            self._json({"error": f"could not reach Google: {err}"}, 502)

    def _login_needed(self) -> None:
        if not config.MAY_READ:
            return self._json({"error": "this page answers only requests from the machine it runs on"}, 403)
        if not config.LOGIN_URL:
            return self._json({"error": "you may not read this page"}, 403)
        host = (self.headers.get("Host") or "localhost").split(":")[0]
        page = (STATIC / "login-needed.html").read_text(encoding="utf-8")
        for name, text in {**LOGIN_TEXT[config.LANGUAGE], "lang": config.LANGUAGE,
                           "login": config.LOGIN_URL.replace("{host}", host)}.items():
            page = page.replace("{{" + name + "}}", text)
        self._send(401, page.encode(), TYPES[".html"])

    def _file(self, path: Path) -> None:
        if not path.is_file():
            return self._json({"error": "not found"}, 404)
        self._send(200, path.read_bytes(), TYPES.get(path.suffix, "application/octet-stream"))

    def _json(self, obj: dict, status: int = 200) -> None:
        self._send(status, json.dumps(obj, ensure_ascii=False).encode(), TYPES[".json"])

    def _send(self, status: int, body: bytes, ctype: str) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except ConnectionError:  # the client went away before the answer was written (a closed tab, a reload)
            pass

    def log_message(self, fmt, *args):  # one line per request on stdout
        print(f"{self.log_date_time_string()} {self.client_address[0]} {fmt % args}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=config.PORT)
    ap.add_argument("--host", default=config.HOST)
    args = ap.parse_args()
    print(f"sitestats on http://{args.host}:{args.port}/  (GA property {config.PROPERTY_ID})", flush=True)
    if GITHUB:
        GITHUB.keep_refreshing(config.GITHUB_EVERY)
    LIVE.keep_reading()
    COPIES.keep_pulling(config.PULL_EVERY)
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
