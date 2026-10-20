"""Shared event database; additive schema and truly read-only status connections."""

import fcntl
import sqlite3
from contextlib import contextmanager
from pathlib import Path


class Database:
    def __init__(self, path: Path, *, readonly: bool = False):
        self.path, self.readonly = path, readonly
        if readonly:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        with (path.parent / "schema.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with self.connection() as db:
                if db.execute("PRAGMA user_version").fetchone()[0] > 3:
                    raise RuntimeError("Database created by newer tracker version")
                db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS observations(key TEXT PRIMARY KEY,source TEXT,active INTEGER,payload TEXT);
                CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY,payload TEXT);
                CREATE TABLE IF NOT EXISTS health(source TEXT PRIMARY KEY,payload TEXT);
                CREATE TABLE IF NOT EXISTS reviews(source TEXT,payload TEXT,UNIQUE(source,payload));
                CREATE TABLE IF NOT EXISTS rule_reports(event_id TEXT PRIMARY KEY,payload TEXT);
                CREATE TABLE IF NOT EXISTS fact_observations(id TEXT PRIMARY KEY,event_id TEXT,payload TEXT);
                CREATE TABLE IF NOT EXISTS field_checks(id TEXT PRIMARY KEY,event_id TEXT,payload TEXT);
                CREATE TABLE IF NOT EXISTS resolved_facts(event_id TEXT PRIMARY KEY,payload TEXT);
                CREATE TABLE IF NOT EXISTS event_records(event_id TEXT PRIMARY KEY,payload TEXT);
                CREATE TABLE IF NOT EXISTS policy_versions(id TEXT PRIMARY KEY,payload TEXT);
                CREATE TABLE IF NOT EXISTS policy_bindings(id TEXT PRIMARY KEY,event_id TEXT,payload TEXT);
                CREATE TABLE IF NOT EXISTS enrichment_jobs(id TEXT PRIMARY KEY,kind TEXT,owner TEXT,status TEXT,created REAL,eligible REAL,lease_until REAL,token TEXT,payload TEXT);
                CREATE TABLE IF NOT EXISTS job_dependencies(job_id TEXT,dependency TEXT,PRIMARY KEY(job_id,dependency));
                CREATE TABLE IF NOT EXISTS enrichment_results(id TEXT PRIMARY KEY,payload TEXT);
                CREATE TABLE IF NOT EXISTS scheduler_state(key TEXT PRIMARY KEY,value TEXT);
                CREATE INDEX IF NOT EXISTS jobs_ready ON enrichment_jobs(status,eligible,created);
                PRAGMA user_version=3;
                """)

    @contextmanager
    def connection(self):
        if self.readonly and not self.path.exists():
            raise FileNotFoundError(self.path)
        db = sqlite3.connect(
            f"file:{self.path.resolve()}?mode=ro" if self.readonly else self.path,
            uri=self.readonly,
            timeout=30,
        )
        try:
            with db:
                yield db
        finally:
            db.close()

    @contextmanager
    def transaction(self):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            yield db
