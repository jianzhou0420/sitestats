"""Visitors one by one: what each did on a day, rebuilt from Google Analytics.

GA's reporting API has no "this visitor" dimension. Here a visitor of a day is
everything that shares (country, city, browser, operating system, screen
resolution) and the date GA first saw the browser, on that day; their timeline
is GA's events by the minute. Two people with all of these the same on one day
end up as one visitor, and GA knows the time only to the minute; the day's own
visitor count from GA is kept next to the list so the difference shows.
"""

from __future__ import annotations

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from ga import GA
from reports import ON_SITE, _names

# What tells one visitor of a day from another.
TRAITS = ("country", "city", "browser", "operatingSystem", "screenResolution")
SESSION_GAP = 30  # minutes without an event after which GA itself starts a new session
STEP_ORDER = {"view": 0, "scroll": 1, "click": 2, "event": 3}  # order shown within one minute
# Events that are no step of their own: bookkeeping of GA, or read from the link report instead.
NO_STEP = {"session_start", "first_visit", "user_engagement", "click", "outbound_click"}
UNSET = ("", "(not set)")
CHUNK_DAYS = 60  # GA takes too long to answer by-the-minute reports over longer spans


class Visitors:
    # Raised when a day's payload gains a field, so copies pulled before are pulled again while GA still has the day.
    VERSION = 4

    def __init__(self, ga: GA, outbound_cutover: date, timezone: str):
        self._ga = ga
        # Before this day a click on an outbound link is GA's `click` event, from it on the site's `outbound_click`.
        self._cutover = outbound_cutover
        self._tz = ZoneInfo(timezone)

    def days(self, start: date, end: date) -> dict[str, dict]:
        """One payload per day from `start` to `end`, keyed YYYY-MM-DD; days without visitors included."""
        chunks = []
        cursor = start
        while cursor <= end:
            chunks.append((cursor, min(end, cursor + timedelta(days=CHUNK_DAYS - 1))))
            cursor += timedelta(days=CHUNK_DAYS)
        out: dict[str, dict] = {}
        with ThreadPoolExecutor(max_workers=4) as pool:
            for part in pool.map(lambda chunk: self._days(*chunk), chunks):
                out.update(part)
        return out

    def _days(self, start: date, end: date) -> dict[str, dict]:
        span = [{"startDate": start.isoformat(), "endDate": end.isoformat()}]

        def report(dimensions: tuple, *metrics: str, on_site: bool = True) -> list[dict]:
            body = {"dateRanges": span, "dimensions": _names(*dimensions), "metrics": _names(*metrics)}
            if on_site:
                body["dimensionFilter"] = ON_SITE
            return self._ga.report(body)

        jobs = {
            "events": lambda: report(("dateHourMinute", *TRAITS, "pagePath", "eventName"), "eventCount"),
            # The date GA first saw the browser behind each minute: it tells apart two visitors who
            # share the traits on one day, and it is the same on every later day a visitor comes back.
            "owners": lambda: report(("dateHourMinute", *TRAITS, "firstSessionDate"), "eventCount"),
            # two reports, because one may name 9 dimensions and the host filter counts as one
            # (eventCount is asked for too because GA leaves out a row whose metrics are all 0)
            "devices": lambda: report(("date", *TRAITS, "firstSessionDate", "deviceCategory"),
                                      "userEngagementDuration", "eventCount"),
            "languages": lambda: report(("date", *TRAITS, "firstSessionDate", "language"), "eventCount"),
            "sources": lambda: report(("dateHourMinute", *TRAITS, "sessionSource", "sessionMedium"), "eventCount"),
            # GA allows 9 dimensions and the host filter counts as one, so this one has none;
            # its rows are kept only where `events` (filtered) has the same visitor in the same minute.
            "links": lambda: report(("dateHourMinute", *TRAITS, "eventName", "linkUrl", "linkText"), "eventCount",
                                    on_site=False),
            "counts": lambda: report(("date",), "activeUsers"),
            # More about each visitor of a day, one report per field for the same 9-dimension reason.
            "regions": lambda: report(("date", *TRAITS, "firstSessionDate", "region"), "eventCount"),
            "systems": lambda: report(("date", *TRAITS, "firstSessionDate", "operatingSystemWithVersion"), "eventCount"),
            "codes": lambda: report(("date", *TRAITS, "firstSessionDate", "languageCode"), "eventCount"),
            # where the visitor came from the very first time GA saw them, e.g. "github.com / referral"
            "origins": lambda: report(("date", *TRAITS, "firstSessionDate", "firstUserSourceMedium"), "eventCount"),
            "page_times": lambda: report(("date", *TRAITS, "firstSessionDate", "pagePath"),
                                         "userEngagementDuration", "screenPageViews", "eventCount"),
            # no first-seen date here: a phone model goes to every visitor of the day with these traits
            "phones": lambda: report(("date", *TRAITS, "mobileDeviceModel", "mobileDeviceMarketingName"), "eventCount"),
            # the address each page was opened from; rows without a page view are other events on that page
            "referrers": lambda: report(("dateHourMinute", *TRAITS, "pagePath", "pageReferrer"),
                                        "screenPageViews", "eventCount"),
        }
        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            futures = {name: pool.submit(job) for name, job in jobs.items()}
            got = {name: future.result() for name, future in futures.items()}

        # GA writes an unknown value as "(not set)" on some days and as "" on others; both become "".
        who = lambda row: tuple("" if row[t] in UNSET else row[t] for t in TRAITS)  # noqa: E731
        day_of = lambda stamp: f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}"  # noqa: E731
        minute_of = lambda stamp: int(stamp[8:10]) * 60 + int(stamp[10:12])  # noqa: E731
        first_of = lambda row: "" if row["firstSessionDate"] in UNSET else day_of(row["firstSessionDate"])  # noqa: E731

        # (day, traits, minute) -> first-seen date of the visitor that minute belongs to. Two visitors
        # with the same traits in the same minute cannot be told apart: the busier one gets the minute.
        owner: dict[tuple, str] = {}
        for row in sorted(got["owners"], key=lambda r: r["eventCount"]):
            owner[(day_of(row["dateHourMinute"]), who(row), minute_of(row["dateHourMinute"]))] = first_of(row)

        def visitor_at(row: dict) -> tuple[tuple, int]:
            """The visitor (day, traits, first-seen date) a by-the-minute row belongs to, and its minute."""
            day, minute = day_of(row["dateHourMinute"]), minute_of(row["dateHourMinute"])
            return (day, who(row), owner.get((day, who(row), minute), "")), minute

        # visitor -> minute -> steps; plus what else is known per visitor
        steps: dict[tuple, dict[int, list]] = defaultdict(lambda: defaultdict(list))
        session_starts: dict[tuple, set] = defaultdict(set)
        first_visits: set[tuple] = set()
        for row in got["events"]:
            visitor, minute = visitor_at(row)
            steps[visitor][minute]  # the minute exists even when it holds no step of its own
            name = row["eventName"]
            if name == "session_start":
                session_starts[visitor].add(minute)
            elif name == "first_visit":
                first_visits.add(visitor)
            elif name == "page_view":
                steps[visitor][minute].append({"kind": "view", "page": row["pagePath"], "count": row["eventCount"]})
            elif name == "scroll":
                steps[visitor][minute].append({"kind": "scroll", "page": row["pagePath"], "count": row["eventCount"]})
            elif name not in NO_STEP:
                steps[visitor][minute].append({"kind": "event", "name": name, "page": row["pagePath"],
                                               "count": row["eventCount"]})
        for row in got["links"]:
            visitor, minute = visitor_at(row)
            wanted = "click" if date.fromisoformat(visitor[0]) < self._cutover else "outbound_click"
            if row["eventName"] != wanted or row["linkUrl"] in UNSET:
                continue
            if visitor in steps and minute in steps[visitor]:
                steps[visitor][minute].append({"kind": "click", "url": row["linkUrl"], "count": row["eventCount"],
                                               "text": "" if row["linkText"] in UNSET else row["linkText"]})

        sources: dict[tuple, dict[int, tuple]] = defaultdict(dict)
        for row in sorted(got["sources"], key=lambda r: r["eventCount"]):  # the busiest source of a minute wins
            visitor, minute = visitor_at(row)
            sources[visitor][minute] = (row["sessionSource"], row["sessionMedium"])
        traits: dict[tuple, dict] = defaultdict(lambda: {"engaged_seconds": 0})
        for row in sorted(got["devices"], key=lambda r: r["eventCount"]):  # the most used one wins
            seen = traits[(day_of(row["date"]), who(row), first_of(row))]
            seen["device"] = row["deviceCategory"]
            seen["engaged_seconds"] += round(row["userEngagementDuration"])
        for row in sorted(got["languages"], key=lambda r: r["eventCount"]):
            traits[(day_of(row["date"]), who(row), first_of(row))]["language"] = row["language"]
        for name, field, dimension in (("regions", "region", "region"), ("codes", "language_code", "languageCode"),
                                       ("systems", "system_version", "operatingSystemWithVersion"),
                                       ("origins", "first_source", "firstUserSourceMedium")):
            for row in sorted(got[name], key=lambda r: r["eventCount"]):  # the most used value wins
                if row[dimension] not in UNSET:
                    traits[(day_of(row["date"]), who(row), first_of(row))][field] = row[dimension]
        for row in got["page_times"]:
            pages = traits[(day_of(row["date"]), who(row), first_of(row))].setdefault("pages", [])
            pages.append({"page": row["pagePath"], "views": row["screenPageViews"],
                          "seconds": round(row["userEngagementDuration"])})
        phones: dict[tuple, str] = {}
        for row in sorted(got["phones"], key=lambda r: r["eventCount"]):
            name = next((row[d] for d in ("mobileDeviceMarketingName", "mobileDeviceModel") if row[d] not in UNSET), "")
            if name:
                phones[(day_of(row["date"]), who(row))] = name
        # (visitor, minute, page) -> the address the page was opened from
        came_from: dict[tuple, str] = {}
        for row in got["referrers"]:
            if row["screenPageViews"] and row["pageReferrer"] not in UNSET:
                visitor, minute = visitor_at(row)
                came_from[(visitor, minute, row["pagePath"])] = row["pageReferrer"]
        for visitor, minutes in steps.items():
            for minute, in_minute in minutes.items():
                for step in in_minute:
                    if step["kind"] == "view" and (visitor, minute, step["page"]) in came_from:
                        step["referrer"] = came_from[(visitor, minute, step["page"])]
        ga_visitors = {day_of(row["date"]): row["activeUsers"] for row in got["counts"]}

        fetched_at = datetime.now(self._tz).isoformat(timespec="seconds")
        out = {}
        cursor = start
        while cursor <= end:
            day = cursor.isoformat()
            visitors = [{**self._visitor(day, key[1], minutes, session_starts[key], sources[key], key in first_visits,
                                         traits.get(key, {})), "first_seen": key[2] or None,
                         "phone": phones.get(key[:2], "")}
                        for key, minutes in steps.items() if key[0] == day]
            out[day] = {"day": day, "version": self.VERSION, "fetched_at": fetched_at,
                        "ga_visitors": ga_visitors.get(day, 0),
                        "visitors": sorted(visitors, key=lambda v: v["start"])}
            cursor += timedelta(days=1)
        return out

    @staticmethod
    def _visitor(day: str, who: tuple, minutes: dict[int, list], starts: set, sources: dict[int, tuple],
                 first_visit: bool, traits: dict) -> dict:
        clock = lambda minute: f"{minute // 60:02d}:{minute % 60:02d}"  # noqa: E731
        sessions: list[dict] = []
        last = None
        for minute in sorted(minutes):
            if last is None or minute in starts or minute - last > SESSION_GAP:
                source, medium = sources.get(minute, ("", ""))
                sessions.append({"start": clock(minute), "end": clock(minute), "source": source, "medium": medium,
                                 "steps": []})
            session = sessions[-1]
            session["end"] = clock(minute)
            if not session["source"] and minute in sources:
                session["source"], session["medium"] = sources[minute]
            for step in sorted(minutes[minute], key=lambda s: STEP_ORDER[s["kind"]]):
                session["steps"].append({"time": clock(minute), **step})
            last = minute
        every = [step for session in sessions for step in session["steps"]]
        return {
            "day": day, "start": sessions[0]["start"], "end": sessions[-1]["end"],
            **dict(zip(("country", "city", "browser", "system", "screen"), who)),
            "device": traits.get("device", ""), "language": traits.get("language", ""),
            "engaged_seconds": traits.get("engaged_seconds", 0), "first_visit": first_visit,
            "region": traits.get("region", ""), "language_code": traits.get("language_code", ""),
            "system_version": traits.get("system_version", ""), "first_source": traits.get("first_source", ""),
            # time on each page, longest first; GA counts time only while the page is in the foreground
            "pages": sorted(traits.get("pages", []), key=lambda p: -p["seconds"]),
            "views": sum(s["count"] for s in every if s["kind"] == "view"),
            "clicks": sum(s["count"] for s in every if s["kind"] == "click"),
            "sessions": sessions,
        }
