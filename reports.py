"""The Google Analytics stats of a view (the realtime block is in live.py).

Each payload is a handful of independent GA reports, fetched in parallel and
shaped into plain lists the page can draw without further arithmetic.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import config
from ga import GA
from views import View

TOP = {"countries": 20, "cities": 1000,  # cities: all of them, the page lists them under their country
        "pages": 30, "sources": 15, "outbound": 60,
       "page_time": 15, "scrolls": 15, "landing": 15, "languages": 10, "browsers": 10, "systems": 10}


def _names(*names: str) -> list[dict]:
    return [{"name": n} for n in names]


def _by(metric: str) -> list[dict]:
    return [{"metric": {"metricName": metric}, "desc": True}]


def _event(name: str) -> dict:
    return {"filter": {"fieldName": "eventName", "stringFilter": {"value": name}}}


def _all_of(*filters: dict) -> dict:
    return {"andGroup": {"expressions": list(filters)}}


# Only hits on the public site count: a local preview of the pages that carries
# the same tag would otherwise show up as visitors.
ON_SITE = {"filter": {"fieldName": "hostName", "stringFilter": {"value": config.SITE_HOST}}}


def _fetch_all(jobs: dict) -> dict:
    """Run every zero-argument job in its own thread; same keys, their results."""
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        futures = {key: pool.submit(job) for key, job in jobs.items()}
        return {key: future.result() for key, future in futures.items()}


class Reports:
    # Raised when the payload gains content, so that copies pulled before are pulled again.
    VERSION = 2

    def __init__(self, ga: GA):
        self._ga = ga
        self._tz = ZoneInfo(config.TIMEZONE)

    # ---- stats of a date range ---------------------------------------------

    def stats(self, view: View) -> dict:
        """The stats of a view: a range ending today, or one calendar day by the hour."""
        key = "day" if view.is_day else view.key
        start, end, unit, today = view.start, view.end, view.unit, view.today
        span = [{"startDate": start.isoformat(), "endDate": end.isoformat()}]
        ga = self._ga

        def ranked(dimensions: tuple, metrics: tuple, order: str, **extra) -> list[dict]:
            return ga.report({"dateRanges": span, "dimensions": _names(*dimensions), "metrics": _names(*metrics),
                              "orderBys": _by(order), "dimensionFilter": ON_SITE, **extra})

        got = _fetch_all({
            "headline": lambda: self._headline(today),
            "totals": lambda: ga.report({"dateRanges": span, "dimensionFilter": ON_SITE,
                                         "metrics": _names("activeUsers", "newUsers", "sessions", "screenPageViews",
                                                           "engagementRate", "averageSessionDuration",
                                                           "screenPageViewsPerSession")}),
            "series": lambda: self._series(start, end, unit),
            "countries": lambda: ranked(("country", "countryId"), ("activeUsers",), "activeUsers"),
            "cities": lambda: ranked(("city", "country"), ("activeUsers",), "activeUsers"),
            "pages": lambda: ranked(("pagePath",), ("screenPageViews", "activeUsers", "userEngagementDuration"),
                                    "screenPageViews"),
            # GA's own `scroll` event: sent once per page view that reaches 90% of the page's height
            "scrolls": lambda: ranked(("pagePath",), ("eventCount",), "eventCount",
                                      dimensionFilter=_all_of(ON_SITE, _event("scroll"))),
            "landing": lambda: ranked(("landingPage",), ("sessions",), "sessions"),
            "visitor_kinds": lambda: ranked(("newVsReturning",), ("activeUsers",), "activeUsers"),
            "languages": lambda: ranked(("language",), ("activeUsers",), "activeUsers"),
            "browsers": lambda: ranked(("browser",), ("activeUsers",), "activeUsers"),
            "systems": lambda: ranked(("operatingSystem",), ("activeUsers",), "activeUsers"),
            "sources": lambda: ranked(("sessionSource", "sessionMedium"), ("sessions",), "sessions"),
            "devices": lambda: ranked(("deviceCategory",), ("activeUsers",), "activeUsers"),
            "outbound": lambda: self._outbound(start, end),
        })
        totals = got["totals"][0] if got["totals"] else {}
        kinds = {r["newVsReturning"]: r["activeUsers"] for r in got["visitor_kinds"]}
        views_of = {r["pagePath"]: r["screenPageViews"] for r in got["pages"]}
        # seconds a visitor spent on a page, for the pages with the most visitors
        most_visited = sorted(got["pages"], key=lambda r: -r["activeUsers"])[:TOP["page_time"]]
        page_time = sorted(({"label": r["pagePath"], "visitors": r["activeUsers"],
                             "value": round(r["userEngagementDuration"] / r["activeUsers"])}
                            for r in most_visited if r["activeUsers"]), key=lambda e: -e["value"])

        def top(rows: list[dict], dimension: str, metric: str, limit: int) -> list[dict]:
            return [{"label": r[dimension], "value": r[metric]} for r in rows][:limit]

        return {
            "fetched_at": self._now().isoformat(timespec="seconds"),
            # first / today: the days a single day can be picked from
            "range": {"key": key, "start": start.isoformat(), "end": end.isoformat(),
                      "first": config.FIRST_DATE, "today": today.isoformat()},
            "headline": got["headline"],
            "totals": {"visitors": totals.get("activeUsers", 0), "new_visitors": totals.get("newUsers", 0),
                       "sessions": totals.get("sessions", 0), "views": totals.get("screenPageViews", 0)},
            "series": got["series"],
            "engagement": {"rate": totals.get("engagementRate", 0),
                           "session_seconds": round(totals.get("averageSessionDuration", 0)),
                           "views_per_session": totals.get("screenPageViewsPerSession", 0),
                           "new": kinds.get("new", 0), "returning": kinds.get("returning", 0)},
            "countries": [{"label": r["country"], "code": r["countryId"], "value": r["activeUsers"]}
                          for r in got["countries"]][:TOP["countries"]],
            "country_count": len(got["countries"]),
            # every country, for the map
            "country_map": [{"code": r["countryId"], "label": r["country"], "value": r["activeUsers"]}
                            for r in got["countries"]],
            "cities": [{"label": r["city"], "country": r["country"], "value": r["activeUsers"]}
                       for r in got["cities"]][:TOP["cities"]],
            "pages": [{"label": r["pagePath"], "value": r["screenPageViews"], "visitors": r["activeUsers"]}
                      for r in got["pages"]][:TOP["pages"]],
            "page_time": page_time,
            "scrolls": [{"label": r["pagePath"], "value": r["eventCount"], "views": views_of.get(r["pagePath"], 0)}
                        for r in got["scrolls"]][:TOP["scrolls"]],
            "landing": top(got["landing"], "landingPage", "sessions", TOP["landing"]),
            "languages": top(got["languages"], "language", "activeUsers", TOP["languages"]),
            "browsers": top(got["browsers"], "browser", "activeUsers", TOP["browsers"]),
            "systems": top(got["systems"], "operatingSystem", "activeUsers", TOP["systems"]),
            "sources": [{"source": r["sessionSource"], "medium": r["sessionMedium"], "value": r["sessions"]}
                        for r in got["sources"]][:TOP["sources"]],
            "devices": [{"label": r["deviceCategory"], "value": r["activeUsers"]} for r in got["devices"]],
            "outbound": got["outbound"][:TOP["outbound"]],
            "outbound_total": sum(r["value"] for r in got["outbound"]),
            "outbound_cutover": config.OUTBOUND_CUTOVER,
        }

    def _headline(self, today: date) -> dict:
        """Visitors and views of today, the last 7 days and the last 30 days."""
        spans = {"today": 1, "last7": 7, "last30": 30}
        rows = self._ga.report({
            "dateRanges": [{"startDate": (today - timedelta(days=n - 1)).isoformat(),
                            "endDate": today.isoformat(), "name": name} for name, n in spans.items()],
            "metrics": _names("activeUsers", "screenPageViews"),
            "dimensionFilter": ON_SITE,
        })
        out = {name: {"visitors": 0, "views": 0} for name in spans}
        for row in rows:
            out[row["dateRange"]] = {"visitors": row["activeUsers"], "views": row["screenPageViews"]}
        return out

    def _series(self, start: date, end: date, unit: str) -> dict:
        """Visitors and views per `unit`, gaps filled with 0.

        unit: "hour" (a single day; today stops at the current hour), "day",
        or "month" (the "all" range).
        """
        dimension = {"hour": "hour", "day": "date", "month": "yearMonth"}[unit]
        rows = self._ga.report({"dateRanges": [{"startDate": start.isoformat(), "endDate": end.isoformat()}],
                                "dimensions": _names(dimension), "metrics": _names("activeUsers", "screenPageViews"),
                                "dimensionFilter": ON_SITE})
        found = {r[dimension].zfill(2): r for r in rows}
        # (key GA uses for the slot, label the page shows)
        slots: list[tuple[str, str]] = []
        if unit == "hour":
            now = self._now()
            last_hour = now.hour if end == now.date() else 23
            slots = [(f"{hour:02d}", f"{hour:02d}:00") for hour in range(last_hour + 1)]
        elif unit == "day":
            cursor = start
            while cursor <= end:
                slots.append((cursor.strftime("%Y%m%d"), cursor.isoformat()))
                cursor += timedelta(days=1)
        else:
            cursor = start.replace(day=1)
            while cursor <= end:
                slots.append((cursor.strftime("%Y%m"), cursor.strftime("%Y-%m")))
                cursor = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1)
        points = [{"label": label, "visitors": found.get(key, {}).get("activeUsers", 0),
                   "views": found.get(key, {}).get("screenPageViews", 0)} for key, label in slots]
        return {"unit": unit, "points": points}

    def _outbound(self, start: date, end: date) -> list[dict]:
        """Clicks on links that leave the site, per (page, link), most clicked first.

        Before config.OUTBOUND_CUTOVER the rows come from GA's built-in `click`
        event (no link text); from that date on, from the site's own
        `outbound_click` event.
        """
        cutover = date.fromisoformat(config.OUTBOUND_CUTOVER)
        jobs = {}
        if start < cutover:
            before = {"startDate": start.isoformat(), "endDate": min(end, cutover - timedelta(days=1)).isoformat()}
            jobs["click"] = lambda: self._ga.report({
                "dateRanges": [before], "dimensions": _names("pagePath", "linkUrl", "outbound"),
                "metrics": _names("eventCount"), "dimensionFilter": _all_of(ON_SITE, _event("click"))})
        if end >= cutover:
            after = {"startDate": max(start, cutover).isoformat(), "endDate": end.isoformat()}
            jobs["outbound_click"] = lambda: self._ga.report({
                "dateRanges": [after], "dimensions": _names("pagePath", "linkUrl", "linkText"),
                "metrics": _names("eventCount"), "dimensionFilter": _all_of(ON_SITE, _event("outbound_click"))})
        got = _fetch_all(jobs)
        merged: dict[tuple, dict] = {}
        for row in got.get("click", []):
            if row["outbound"] != "true":
                continue
            entry = merged.setdefault((row["pagePath"], row["linkUrl"]),
                                      {"page": row["pagePath"], "url": row["linkUrl"], "text": "", "value": 0})
            entry["value"] += row["eventCount"]
        for row in got.get("outbound_click", []):
            entry = merged.setdefault((row["pagePath"], row["linkUrl"]),
                                      {"page": row["pagePath"], "url": row["linkUrl"], "text": "", "value": 0})
            entry["value"] += row["eventCount"]
            if row["linkText"] not in ("", "(not set)"):
                entry["text"] = row["linkText"]
        return sorted(merged.values(), key=lambda e: -e["value"])

    def _now(self) -> datetime:
        return datetime.now(self._tz)
