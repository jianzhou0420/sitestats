"""Read-only client of the Google Analytics 4 Data API (v1beta, REST)."""

from __future__ import annotations

import threading
from pathlib import Path

import requests
from google.auth.transport.requests import Request
from google.oauth2 import service_account

SCOPE = "https://www.googleapis.com/auth/analytics.readonly"
API = "https://analyticsdata.googleapis.com/v1beta"
TIMEOUT = 15
# A request that gets no answer in time is sent once more: Google now and then leaves one hanging.
ATTEMPTS = 2
PAGE = 10000  # rows per request
# The Data API refuses more than 10 requests in flight per property; stay under it.
MAX_CONCURRENT = 5


class GAError(RuntimeError):
    """The Data API answered with an error."""


class GA:
    """One GA4 property, queried with a service account key."""

    def __init__(self, property_id: str, key_file: Path):
        self._url = f"{API}/properties/{property_id}"
        self._creds = service_account.Credentials.from_service_account_file(str(key_file), scopes=[SCOPE])
        self._lock = threading.Lock()
        self._slots = threading.BoundedSemaphore(MAX_CONCURRENT)
        # Quota state as GA last reported it, per kind of report: "runReport" and "runRealtimeReport"
        # have separate daily tokens. {"tokensPerDay": {"consumed", "remaining"}, "tokensPerHour": ..., ...}
        self.quota: dict[str, dict] = {}

    def report(self, body: dict) -> list[dict]:
        """Run a standard report; one flat dict per row."""
        return self._run("runReport", body)

    def realtime(self, body: dict) -> list[dict]:
        """Run a realtime report (last 30 minutes); one flat dict per row."""
        return self._run("runRealtimeReport", body)

    def _token(self) -> str:
        with self._lock:
            if not self._creds.valid:
                self._creds.refresh(Request())
            return self._creds.token

    def _run(self, method: str, body: dict) -> list[dict]:
        """Every row of the answer; a standard report longer than one page is read page by page."""
        if method != "runReport" or "limit" in body:
            return self._page(method, {"limit": PAGE, **body})
        rows: list[dict] = []
        while True:
            page = self._page(method, {**body, "limit": PAGE, "offset": len(rows)})
            rows += page
            if len(page) < PAGE:
                return rows

    def _page(self, method: str, body: dict) -> list[dict]:
        for attempt in range(1, ATTEMPTS + 1):
            try:
                with self._slots:
                    resp = requests.post(
                        f"{self._url}:{method}",
                        headers={"Authorization": f"Bearer {self._token()}"},
                        json={**body, "returnPropertyQuota": True},
                        timeout=TIMEOUT,
                    )
                break
            except (requests.Timeout, requests.ConnectionError):
                if attempt == ATTEMPTS:
                    raise
        data = resp.json()
        if "error" in data:
            err = data["error"]
            raise GAError(f"{err.get('status', resp.status_code)}: {err.get('message', '')}")
        if "propertyQuota" in data:
            self.quota[method] = data["propertyQuota"]
        dims = [h["name"] for h in data.get("dimensionHeaders", [])]
        mets = [h["name"] for h in data.get("metricHeaders", [])]
        rows = []
        for row in data.get("rows", []):
            flat = {name: v["value"] for name, v in zip(dims, row.get("dimensionValues", []))}
            flat.update({name: _number(v["value"]) for name, v in zip(mets, row.get("metricValues", []))})
            rows.append(flat)
        return rows


def _number(text: str) -> int | float:
    value = float(text)
    return int(value) if value.is_integer() else value
