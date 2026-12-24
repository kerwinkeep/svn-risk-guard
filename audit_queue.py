import os
import sqlite3
import time
from contextlib import closing
from typing import NamedTuple


class AuditJob(NamedTuple):
    repo_path: str
    revision: int
    source: str
    detected_at: float
    attempts: int


class AuditQueue:
    def __init__(self, path):
        self.path = path
        with closing(self.connect()) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS audit_jobs (
                repo_path TEXT NOT NULL,
                revision INTEGER NOT NULL,
                source TEXT NOT NULL,
                detected_at REAL NOT NULL,
                priority REAL NOT NULL,
                retry_at REAL NOT NULL DEFAULT 0,
                attempts INTEGER NOT NULL DEFAULT 0,
                done INTEGER NOT NULL DEFAULT 0,
                repo_key TEXT NOT NULL,
                PRIMARY KEY (repo_key, revision)
            )""")
            db.execute("""CREATE INDEX IF NOT EXISTS pending_audits
                          ON audit_jobs(priority DESC) WHERE done = 0""")

    def connect(self):
        return sqlite3.connect(self.path, timeout=5)

    def enqueue(self, repo_path, revisions, source, detected_at):
        key = os.path.normcase(os.path.abspath(repo_path))
        rows = [
            (repo_path, revision, source, detected_at, priority, key)
            for revision, priority in revisions
        ]
        with closing(self.connect()) as db, db:
            db.executemany("""INSERT OR IGNORE INTO audit_jobs
                (repo_path, revision, source, detected_at, priority, repo_key)
                VALUES (?, ?, ?, ?, ?, ?)""", rows)
            if source == "hook":
                db.executemany("""UPDATE audit_jobs SET priority = ?
                    WHERE repo_key = ? AND revision = ? AND done = 0""",
                    [(priority, key, revision) for revision, priority in revisions])

    def next_job(self):
        with closing(self.connect()) as db:
            row = db.execute("""SELECT repo_path, revision, source, detected_at, attempts
                FROM audit_jobs WHERE done = 0 AND retry_at <= ?
                ORDER BY priority DESC, revision DESC LIMIT 1""", (time.time(),)).fetchone()
        return AuditJob(*row) if row else None

    def finish(self, job):
        self._update(job, "done = 1", ())

    def retry(self, job, delay):
        self._update(job, "attempts = attempts + 1, retry_at = ?", (time.time() + delay,))

    def _update(self, job, assignments, values):
        key = os.path.normcase(os.path.abspath(job.repo_path))
        with closing(self.connect()) as db, db:
            db.execute(f"UPDATE audit_jobs SET {assignments} WHERE repo_key = ? AND revision = ?",
                       (*values, key, job.revision))

