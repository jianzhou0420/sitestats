"""Google Search Console: how the site shows up in Google Search.

Read-only client of the Search Console API (searchAnalytics.query), used with
the same service account key as Google Analytics. The account must be an owner
or user of the property in Search Console.

Search Console cuts days in Pacific time, publishes a day about two days late,
keeps 16 months, and leaves out queries too rare to show without identifying
the searcher; the rows of a query list therefore add up to less than the totals.
"""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import requests
from google.auth.transport.requests import Request
from google.oauth2 import service_account

SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"
API = "https://www.googleapis.com/webmasters/v3"
TIMEOUT = 30
TOP = {"queries": 40, "pages": 20}


class SearchError(RuntimeError):
    """The Search Console API answered with an error."""


class SearchConsole:
    """One Search Console property, queried with a service account key."""

    def __init__(self, site_url: str, key_file: Path, added: str):
        self._site = site_url
        self._added = added  # the day the property was added to Search Console
        self._url = f"{API}/sites/{quote(site_url, safe='')}/searchAnalytics/query"
        self._creds = service_account.Credentials.from_service_account_file(str(key_file), scopes=[SCOPE])
        self._lock = threading.Lock()

    def report(self, start: date, end: date, monthly: bool) -> dict:
        """Clicks and impressions from `start` to `end`: totals, over time, per query and per page."""
        jobs = {"totals": (), "date": ("date",), "queries": ("query",), "pages": ("page",)}
        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            futures = {name: pool.submit(self._query, start, end, dims) for name, dims in jobs.items()}
            got = {name: future.result() for name, future in futures.items()}

        def ranked(rows: list[dict], limit: int) -> list[dict]:
            rows = sorted(rows, key=lambda r: (-r["clicks"], -r["impressions"]))[:limit]
            return [{"label": r["keys"][0], **_numbers(r)} for r in rows]

        days = {r["keys"][0]: r for r in got["date"]}
        # Nothing exists before the first day Google has; the series starts there.
        points = []
        if days:
            cursor = date.fromisoformat(min(days))
            last = date.fromisoformat(max(days))
            if monthly:
                cursor = cursor.replace(day=1)
            while cursor <= last:
                prefix = cursor.strftime("%Y-%m") if monthly else cursor.isoformat()
                inside = [r for day, r in days.items() if day.startswith(prefix)]
                points.append({"label": prefix, "clicks": sum(r["clicks"] for r in inside),
                               "impressions": sum(r["impressions"] for r in inside)})
                cursor = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1) if monthly else cursor + timedelta(days=1)
        totals = got["totals"][0] if got["totals"] else {"clicks": 0, "impressions": 0, "ctr": 0, "position": 0}
        return {
            "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "site": self._site,
            "added": self._added,
            "range": {"start": start.isoformat(), "end": end.isoformat()},
            "first_day": min(days) if days else None,
            "last_day": max(days) if days else None,
            "totals": _numbers(totals),
            "series": {"unit": "month" if monthly else "day", "points": points},
            "queries": ranked(got["queries"], TOP["queries"]),
            "query_count": len(got["queries"]),
            "pages": ranked(got["pages"], TOP["pages"]),
        }

    def _query(self, start: date, end: date, dimensions: tuple) -> list[dict]:
        body = {"startDate": start.isoformat(), "endDate": end.isoformat(), "dimensions": list(dimensions),
                "rowLimit": 5000, "dataState": "all"}  # "all": the most recent, not yet final days too
        resp = requests.post(self._url, headers={"Authorization": f"Bearer {self._token()}"}, json=body, timeout=TIMEOUT)
        data = resp.json()
        if "error" in data:
            err = data["error"]
            raise SearchError(f"{err.get('status', resp.status_code)}: {err.get('message', '')}")
        return data.get("rows", [])

    def _token(self) -> str:
        with self._lock:
            if not self._creds.valid:
                self._creds.refresh(Request())
            return self._creds.token


def _numbers(row: dict) -> dict:
    return {"clicks": round(row["clicks"]), "impressions": round(row["impressions"]),
            "ctr": row["ctr"], "position": row["position"]}
