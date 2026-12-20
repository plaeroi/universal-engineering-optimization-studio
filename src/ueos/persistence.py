"""SQLite schema v1, serialized transactions, JSON records, no pickle."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any


def dumps(value: Any) -> str:
    return json.dumps(value, allow_nan=False, separators=(",", ":"))


class Store:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lease = open(str(self.path) + ".lock", "a+b")
        try:
            self.lease.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(self.lease.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl  # type: ignore[import-not-found]

                fcntl.flock(self.lease.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)  # type: ignore[attr-defined]
        except OSError as exc:
            self.lease.close()
            raise ValueError("database already owned by another UEOS engine; use its API") from exc
        self.lock = threading.RLock()
        try:
            self._initialize()
        except BaseException:
            if hasattr(self, "db"):
                self.db.close()
            self.lease.close()
            raise

    def _initialize(self) -> None:
        self.db = sqlite3.connect(self.path, check_same_thread=False, timeout=10, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, 1):
            self.db.close()
            raise ValueError("unsupported database schema")
        if version == 0:
            self.db.executescript("""BEGIN IMMEDIATE;
              CREATE TABLE problems(id TEXT PRIMARY KEY,body TEXT NOT NULL);
              CREATE TABLE studies(id TEXT PRIMARY KEY,problem TEXT NOT NULL,state TEXT NOT NULL,
                reason TEXT,calls INTEGER NOT NULL DEFAULT 0,checkpoint TEXT,
                created REAL NOT NULL,updated REAL NOT NULL);
              CREATE TABLE evaluations(study TEXT NOT NULL REFERENCES studies(id),id INTEGER NOT NULL,
                body TEXT NOT NULL,PRIMARY KEY(study,id));
              CREATE TABLE events(id INTEGER PRIMARY KEY,study TEXT NOT NULL REFERENCES studies(id),
                at REAL NOT NULL,state TEXT NOT NULL,detail TEXT);
              CREATE TABLE exports(id INTEGER PRIMARY KEY,study TEXT NOT NULL REFERENCES studies(id),
                at REAL NOT NULL,format TEXT NOT NULL,sha256 TEXT NOT NULL);
              PRAGMA user_version=1;
              COMMIT;""")

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield self.db
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise

    def get(self, sid: str, checkpoint: bool = True) -> dict[str, Any]:
        with self.lock:
            row = self.db.execute("SELECT * FROM studies WHERE id=?", (sid,)).fetchone()
        if row is None:
            raise KeyError(sid)
        result = dict(row)
        result["problem"] = json.loads(result["problem"])
        if checkpoint and result["checkpoint"]:
            result["checkpoint"] = json.loads(result["checkpoint"])
        return result

    def event(self, db: sqlite3.Connection, sid: str, state: str, detail: str | None = None) -> None:
        db.execute(
            "INSERT INTO events(study,at,state,detail) VALUES(?,?,?,?)", (sid, time.time(), state, detail)
        )

    def close(self) -> None:
        with self.lock:
            self.db.close()
            self.lease.close()
