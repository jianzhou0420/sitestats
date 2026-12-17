"""Traffic of the owner's public GitHub repositories, kept beyond GitHub's 14 days.

GitHub answers only for the last 14 days, cut into UTC days. Every reading is
merged into one file on disk, so the history grows for as long as this service
keeps running. GitHub is read through the `gh` CLI, which holds the login; no
token lives in this service.
"""

from __future__ import annotations

import json
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

TIMEOUT = 60
WORKERS = 8
TOP_REFERRERS = 15
# The per-day readings of a repository: name in the store -> key in GitHub's answer.
DAILY = {"views": "views", "clones": "clones"}


class GitHubError(RuntimeError):
    """`gh` could not get an answer from GitHub."""


class GitHubTraffic:
    """Views, clones and referrers of every public repository of one owner."""

    def __init__(self, owner: str, store_file: Path, gh: str):
        self._owner = owner
        self._file = store_file
        self._gh = gh
        self._lock = threading.Lock()
        self._reading = threading.Lock()  # held while GitHub is being read
        # {"fetched_at": iso, "repos": {name: {"stars": n, "views": {day: [count, uniques]},
        #                                      "clones": {day: [count, uniques]}, "referrers": [...]}}}
        self._store = json.loads(store_file.read_text(encoding="utf-8")) if store_file.is_file() else {"repos": {}}

    # ---- reading GitHub --------------------------------------------------------

    def refresh(self) -> None:
        """Read every repository's last 14 days and merge them into the store; a no-op while a reading runs."""
        if not self._reading.acquire(blocking=False):
            return
        try:
            self._read()
        finally:
            self._reading.release()

    def refresh_if_older(self, max_age: float) -> None:
        """Start a reading in the background when the last one is older than `max_age` seconds."""
        with self._lock:
            fetched_at = self._store.get("fetched_at")
        age = time.time() - datetime.fromisoformat(fetched_at).timestamp() if fetched_at else float("inf")
        if age > max_age:
            threading.Thread(target=self._refresh_logged, name="github-traffic-now", daemon=True).start()

    def _refresh_logged(self) -> None:
        try:
            self.refresh()
        except (GitHubError, OSError) as err:
            print(f"github: refresh failed: {err}", flush=True)

    def _read(self) -> None:
        repos = {r["name"]: r["stargazers_count"]
                 for r in self._api("user/repos?visibility=public&affiliation=owner&per_page=100")}
        jobs = [(name, kind) for name in repos for kind in (*DAILY, "referrers")]
        paths = {"views": "traffic/views", "clones": "traffic/clones", "referrers": "traffic/popular/referrers"}

        def read(job: tuple[str, str]):
            name, kind = job
            try:
                return self._api(f"repos/{self._owner}/{name}/{paths[kind]}")
            except GitHubError as err:  # one repository failing does not lose the others
                print(f"github: {name} {kind}: {err}", flush=True)
                return None

        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            answers = dict(zip(jobs, pool.map(read, jobs)))

        with self._lock:
            for name, stars in repos.items():
                entry = self._store["repos"].setdefault(name, {"views": {}, "clones": {}, "referrers": []})
                entry["stars"] = stars
                for kind, key in DAILY.items():
                    for row in (answers[(name, kind)] or {}).get(key, []):
                        day = row["timestamp"][:10]
                        seen = entry[kind].get(day, [0, 0])
                        # a day's numbers only ever grow; never let a later, shorter reading lower them
                        entry[kind][day] = [max(seen[0], row["count"]), max(seen[1], row["uniques"])]
                if answers[(name, "referrers")] is not None:
                    entry["referrers"] = answers[(name, "referrers")]
            self._store["fetched_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            self._save()

    def keep_refreshing(self, every: float) -> None:
        """Refresh now and then every `every` seconds, in a background thread."""
        def loop() -> None:
            while True:
                self._refresh_logged()
                time.sleep(every)
        threading.Thread(target=loop, name="github-traffic", daemon=True).start()

    def _api(self, path: str):
        try:
            done = subprocess.run([self._gh, "api", path], capture_output=True, text=True, timeout=TIMEOUT)
        except subprocess.TimeoutExpired as err:
            raise GitHubError(f"no answer within {TIMEOUT}s") from err
        if done.returncode != 0:
            raise GitHubError(done.stderr.strip() or f"gh exited with {done.returncode}")
        return json.loads(done.stdout)

    def _save(self) -> None:
        self._file.parent.mkdir(parents=True, exist_ok=True)
        draft = self._file.with_suffix(".tmp")
        draft.write_text(json.dumps(self._store, ensure_ascii=False, indent=1), encoding="utf-8")
        draft.replace(self._file)

    # ---- the payload the page shows ---------------------------------------------

    def report(self, start: date, end: date, monthly: bool) -> dict:
        """Views and clones from `start` to `end` (UTC days), per repository and over time."""
        with self._lock:
            repos = json.loads(json.dumps(self._store["repos"]))
            fetched_at = self._store.get("fetched_at")
        days = sorted({day for entry in repos.values() for kind in DAILY for day in entry[kind]})
        first_day = days[0] if days else None

        def inside(day: str) -> bool:
            return start.isoformat() <= day <= end.isoformat()

        rows = []
        for name, entry in repos.items():
            row = {"label": name, "stars": entry.get("stars", 0)}
            for kind in DAILY:
                picked = [numbers for day, numbers in entry[kind].items() if inside(day)]
                row[kind] = sum(n[0] for n in picked)
                # one person coming on two days counts twice here
                row[f"{kind}_daily_uniques"] = sum(n[1] for n in picked)
            rows.append(row)

        # Nothing is known before the first stored day, so the series starts there.
        points = []
        cursor = max(start, date.fromisoformat(first_day)) if first_day else end + timedelta(days=1)
        if monthly:
            cursor = cursor.replace(day=1)
        while cursor <= end:
            prefix = cursor.strftime("%Y-%m") if monthly else cursor.isoformat()
            point = {"label": prefix}
            for kind in DAILY:
                point[kind] = sum(numbers[0] for entry in repos.values() for day, numbers in entry[kind].items()
                                  if day.startswith(prefix) and inside(day))
            points.append(point)
            cursor = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1) if monthly else cursor + timedelta(days=1)

        referrers = sorted(({"label": r["referrer"], "repo": name, "value": r["count"], "visitors": r["uniques"]}
                            for name, entry in repos.items() for r in entry["referrers"]), key=lambda r: -r["value"])
        return {
            "fetched_at": fetched_at,
            "local": {"pulling": self._reading.locked(), "error": None},
            "owner": self._owner,
            "range": {"start": start.isoformat(), "end": end.isoformat()},
            "first_day": first_day,
            "series": {"unit": "month" if monthly else "day", "points": points},
            "repos": rows,
            "views_total": sum(r["views"] for r in rows),
            "clones_total": sum(r["clones"] for r in rows),
            # GitHub gives referrers only as one total over its last 14 days
            "referrers": referrers[:TOP_REFERRERS],
        }
