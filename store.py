"""Local copies of what was pulled from the remote services.

The page is drawn from these copies only. A copy is pulled when there is none.
A copy that the remote may have moved past (it spans other days than asked for,
or it is not settled and older than its allowed age) is still handed out, and a
new pull starts in the background. A settled copy is never pulled again.

One JSON file per key under the store's folder; the files survive restarts.
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Callable

Pull = Callable[[], dict]  # asks the remote; returns the payload
Settled = Callable[[dict], bool]  # whether a pulled payload can never change again


class LocalStore:
    def __init__(self, folder: Path):
        self._folder = folder
        # key -> {"pulled_at": epoch seconds, "covers": str, "settled": bool, "payload": dict}
        self._records: dict[str, dict] = {}
        self._guard = threading.Lock()
        self._locks: dict[str, threading.Lock] = {}
        self._pulling: set[str] = set()
        self._errors: dict[str, str] = {}

    def read(self, key: str, covers: str, max_age: float, pull: Pull, settled: Settled) -> dict:
        """The local copy of `key`, plus "local": {pulled_at, pulling, error}.

        Blocks only when there is no copy yet (and raises if that pull fails).
        """
        record = self._record(key)
        if record is None:
            record = self._pull(key, covers, pull, settled)
        elif self._behind(record, covers, max_age):
            self._pull_in_background(key, covers, pull, settled)
        with self._guard:
            state = {"pulled_at": record["pulled_at"], "pulling": key in self._pulling, "error": self._errors.get(key)}
        return {**record["payload"], "local": state}

    def has(self, key: str) -> bool:
        return self._record(key) is not None

    def payload(self, key: str) -> dict | None:
        """The local copy as it is, without pulling anything; None when there is none."""
        record = self._record(key)
        return record["payload"] if record else None

    def keys(self, prefix: str) -> list[str]:
        """Every key with a local copy under `prefix` (a folder, e.g. "visitors"), sorted."""
        return sorted(f"{prefix}/{path.stem}" for path in (self._folder / prefix).glob("*.json"))

    def put(self, key: str, covers: str, payload: dict, settled: bool) -> None:
        """Keep a payload that was pulled together with others, as if `key` had been pulled on its own just now."""
        self._save(key, {"pulled_at": time.time(), "covers": covers, "settled": settled, "payload": payload})

    def refresh(self, key: str, covers: str, max_age: float, pull: Pull, settled: Settled) -> None:
        """Pull `key` now, in this thread, unless its local copy is up to date. Failures stay in the copy's state."""
        record = self._record(key)
        if record is None or self._behind(record, covers, max_age):
            try:
                self._pull(key, covers, pull, settled)
            except Exception as err:  # noqa: BLE001  (already kept as the key's error; the caller pulls ahead, unattended)
                print(f"store: pull of {key} failed: {err}", flush=True)

    # ---- inside ----------------------------------------------------------------

    @staticmethod
    def _behind(record: dict, covers: str, max_age: float) -> bool:
        if record["covers"] != covers:
            return True
        return not record["settled"] and time.time() - record["pulled_at"] > max_age

    def _record(self, key: str) -> dict | None:
        with self._guard:
            if key not in self._records:
                path = self._path(key)
                if not path.is_file():
                    return None
                self._records[key] = json.loads(path.read_text(encoding="utf-8"))
            return self._records[key]

    def _pull(self, key: str, covers: str, pull: Pull, settled: Settled) -> dict:
        with self._guard:
            lock = self._locks.setdefault(key, threading.Lock())
        asked_at = time.time()
        with lock:  # one pull at a time per key
            record = self._record(key)
            if record and record["covers"] == covers and record["pulled_at"] >= asked_at:
                return record  # another thread pulled it while this one waited for the lock
            with self._guard:
                self._pulling.add(key)
            try:
                payload = pull()
            except Exception as err:
                with self._guard:
                    self._errors[key] = str(err)
                raise
            finally:
                with self._guard:
                    self._pulling.discard(key)
            record = {"pulled_at": time.time(), "covers": covers, "settled": bool(settled(payload)), "payload": payload}
            self._save(key, record)
            return record

    def _save(self, key: str, record: dict) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        draft = path.with_suffix(".tmp")
        draft.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
        draft.replace(path)
        with self._guard:
            self._records[key] = record
            self._errors.pop(key, None)

    def _pull_in_background(self, key: str, covers: str, pull: Pull, settled: Settled) -> None:
        with self._guard:
            if key in self._pulling:
                return
            self._pulling.add(key)  # from now on, so the answer that started it already says "pulling"

        def run() -> None:
            try:
                self._pull(key, covers, pull, settled)
            except Exception as err:  # noqa: BLE001  (kept as the key's error; the old copy stays in use)
                print(f"store: pull of {key} failed: {err}", flush=True)
            finally:
                with self._guard:
                    self._pulling.discard(key)

        threading.Thread(target=run, name=f"pull-{key}", daemon=True).start()

    def _path(self, key: str) -> Path:
        return self._folder / f"{key}.json"
