"""GA's realtime report (the last 30 minutes): the page's realtime block, and the visitors of the last hours.

Everything the service asks the realtime report goes through one reading here,
done on a timer and never per page request: the realtime report has its own
daily token quota, and asking it per request, plus a second set of questions
for the visitor list, used that quota up (2026-12-14).

A reading does two things:
  - it becomes the realtime block of the page (kept in memory until the next one);
  - it is merged into the visitors seen in the last days (kept on disk). GA's
    standard report, which the visitor list is rebuilt from, is several hours
    behind; the realtime report knows a visit at once but says less: country,
    city, device and the title of the page, no browser, no page path, no link.
    A visitor here is everything from one (country, city) on one day.
"""

from __future__ import annotations

import json
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from ga import GA, GAError
from reports import _names

KEPT_DAYS = 3  # a sighting older than this is dropped: the standard report has long caught up
# Realtime events shown as a step, and how; the rest (session_start, user_engagement, ...) only mark the time.
STEP_KINDS = {"scroll": "scroll", "outbound_click": "click"}
# Seconds between two readings. One reading costs about 190 tokens (measured 2026-12-14), so a
# page left open all day uses 27% of the day's tokens and an idle day 14%.
EVERY_WATCHED = 300  # while a page is open
EVERY_IDLE = 600  # while nobody looks: still well inside the report's 30 minutes
EVERY_LOW = 900  # while little of the day's quota is left
EVERY_EXHAUSTED = 1800  # after GA refused a reading for lack of quota
WATCHED_FOR = 180  # a page counts as open for this long after it last asked (it asks every minute)
LOW_QUOTA = 0.15  # "little" = less than this share of the day's tokens left
DAILY_TOKENS = 200000  # of the realtime report, per property (a standard GA4 property)


class LiveVisitors:
    def __init__(self, ga: GA, store_file: Path, timezone: str):
        self._ga = ga
        self._file = store_file
        self._tz = ZoneInfo(timezone)
        self._lock = threading.Lock()
        # "day|country|city" -> {"day", "country", "city", "device", "minutes": {"HH:MM": [step, ...]}}
        # step: {"kind": "view" | "scroll" | "click" | "seen", "title": str, "count": int}
        self._seen: dict[str, dict] = json.loads(store_file.read_text(encoding="utf-8")) if store_file.is_file() else {}
        self._block: dict | None = None  # the realtime block of the latest reading
        self._error: str | None = None  # why the latest reading failed, if it did
        self._asked_at = 0.0  # when a page last asked for the block
        self._wake = threading.Event()

    # ---- reading GA -------------------------------------------------------------

    def read(self) -> None:
        """Ask the realtime report once: 5 requests, for the block and the visitors seen."""
        jobs = {
            "total": ((), "activeUsers"),
            "minutes": (("minutesAgo",), "activeUsers"),
            "events": (("minutesAgo", "country", "city", "eventName"), "eventCount"),
            "pages": (("minutesAgo", "country", "city", "unifiedScreenName"), "screenPageViews"),
            "devices": (("country", "city", "deviceCategory"), "activeUsers"),
        }  # the realtime report takes 4 dimensions at most
        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            futures = {name: pool.submit(self._ga.realtime, {"dimensions": _names(*dims), "metrics": _names(metric)})
                       for name, (dims, metric) in jobs.items()}
            got = {name: future.result() for name, future in futures.items()}
        now = datetime.now(self._tz)

        per_minute = [0] * 30
        for row in got["minutes"]:
            if 0 <= int(row["minutesAgo"]) < 30:
                per_minute[int(row["minutesAgo"])] = row["activeUsers"]
        countries, pages, events = Counter(), Counter(), Counter()
        for row in got["devices"]:
            countries[row["country"]] += row["activeUsers"]
        for row in got["pages"]:
            pages[row["unifiedScreenName"]] += row["screenPageViews"]
        for row in got["events"]:
            events[row["eventName"]] += row["eventCount"]
        ranked = lambda counter: [{"label": label, "value": value} for label, value in counter.most_common() if value]  # noqa: E731
        block = {
            "fetched_at": now.isoformat(timespec="seconds"),
            "active_users": got["total"][0]["activeUsers"] if got["total"] else 0,
            "per_minute": per_minute,  # index 0 = the current minute, index 29 = 29 minutes ago
            # someone seen on two devices or in two cities of a country counts twice here
            "countries": ranked(countries),
            "pages": ranked(pages),
            "page_views": events.get("page_view", 0),
            "outbound_clicks": events.get("outbound_click", 0),
        }

        def place(row: dict, minutes_ago: str) -> tuple[dict, str]:
            at = now - timedelta(minutes=int(minutes_ago))
            key = f"{at.date()}|{row['country']}|{row['city']}"
            entry = self._seen.setdefault(key, {"day": at.date().isoformat(), "country": row["country"],
                                                "city": row["city"], "device": "", "minutes": {}})
            return entry, at.strftime("%H:%M")

        with self._lock:
            self._block, self._error = block, None
            for row in got["pages"]:
                if row["screenPageViews"]:
                    entry, clock = place(row, row["minutesAgo"])
                    self._merge(entry, clock, {"kind": "view", "title": row["unifiedScreenName"],
                                               "count": row["screenPageViews"]})
            for row in got["events"]:
                entry, clock = place(row, row["minutesAgo"])
                kind = STEP_KINDS.get(row["eventName"], "seen")
                self._merge(entry, clock, {"kind": kind, "title": "", "count": row["eventCount"] if kind != "seen" else 1})
            for row in got["devices"]:  # no time on these rows: they belong to the latest day the place was seen
                for day in (now.date(), now.date() - timedelta(days=1)):
                    entry = self._seen.get(f"{day}|{row['country']}|{row['city']}")
                    if entry is None:
                        continue
                    if row["deviceCategory"] not in entry["device"].split(" + "):
                        entry["device"] = " + ".join(filter(None, [entry["device"], row["deviceCategory"]]))
                    break
            oldest = (now.date() - timedelta(days=KEPT_DAYS)).isoformat()
            self._seen = {key: entry for key, entry in self._seen.items() if entry["day"] >= oldest}
            self._file.parent.mkdir(parents=True, exist_ok=True)
            draft = self._file.with_suffix(".tmp")
            draft.write_text(json.dumps(self._seen, ensure_ascii=False), encoding="utf-8")
            draft.replace(self._file)

    @staticmethod
    def _merge(entry: dict, clock: str, step: dict) -> None:
        """Add a step unless it is already there. "N minutes ago" is rounded, so the same event
        can land on the neighbouring minute in a later reading; that counts as already there."""
        same = lambda other: other["kind"] == step["kind"] and other["title"] == step["title"]  # noqa: E731
        hour, minute = int(clock[:2]), int(clock[3:])
        near = [f"{(hour * 60 + minute + shift) // 60 % 24:02d}:{(hour * 60 + minute + shift) % 60:02d}" for shift in (0, -1, 1)]
        for at in near:
            for other in entry["minutes"].get(at, []):
                if same(other):
                    other["count"] = max(other["count"], step["count"])
                    return
        entry["minutes"].setdefault(clock, []).append(step)

    def keep_reading(self) -> None:
        """Read now and then on a timer, in a background thread; the pace follows who looks and the quota left."""
        def loop() -> None:
            while True:
                try:
                    self.read()
                except (GAError, OSError) as err:
                    with self._lock:
                        self._error = str(err)
                    print(f"live: reading the realtime report failed: {err}", flush=True)
                self._wake.clear()
                self._wake.wait(timeout=self._pause())
        threading.Thread(target=loop, name="live-visitors", daemon=True).start()

    def _pause(self) -> float:
        """Seconds until the next reading."""
        with self._lock:
            error, asked_at = self._error, self._asked_at
        if error and "RESOURCE_EXHAUSTED" in error:
            return EVERY_EXHAUSTED
        left = self._tokens_left()
        if left is not None and left < LOW_QUOTA * DAILY_TOKENS:
            return EVERY_LOW
        return EVERY_WATCHED if time.time() - asked_at < WATCHED_FOR else EVERY_IDLE

    def _tokens_left(self) -> int | None:
        quota = self._ga.quota.get("runRealtimeReport")
        return quota["tokensPerDay"]["remaining"] if quota else None

    # ---- what the page shows -------------------------------------------------------

    def block(self) -> dict:
        """The realtime block of the latest reading, plus "reading": {error, tokens_left, every}."""
        with self._lock:
            block, error = self._block, self._error
            idle = time.time() - self._asked_at >= WATCHED_FOR
            self._asked_at = time.time()
        if idle and not error:
            self._wake.set()  # a page has just been opened: do not make it wait out the idle pause
        if block is None:
            raise GAError(error or "the realtime report has not been read yet")
        return {**block, "reading": {"error": error, "tokens_left": self._tokens_left(), "every": self._pause()}}

    def after(self, day: str, clock: str | None) -> list[dict]:
        """The visitors seen on `day` whose last event is later than `clock` (all of them if None), latest first."""
        with self._lock:
            entries = json.loads(json.dumps([e for e in self._seen.values() if e["day"] == day]))
        out = []
        for entry in entries:
            minutes = sorted(entry["minutes"])
            if not minutes or (clock is not None and minutes[-1] <= clock):
                continue
            steps = [{"time": at, **step} for at in minutes for step in entry["minutes"][at] if step["kind"] != "seen"]
            out.append({"day": day, "start": minutes[0], "end": minutes[-1], "country": entry["country"],
                        "city": entry["city"], "device": entry["device"], "steps": steps})
        return sorted(out, key=lambda v: v["end"], reverse=True)
