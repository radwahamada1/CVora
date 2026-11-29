"""Local SQLite storage. One file under the data root; nothing leaves the device.

Thread-safety: each call opens a short-lived connection (WAL mode), so the UI
thread and the pipeline worker can use the same Store safely."""
from __future__ import annotations

import json
import shutil
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

from .. import paths
from ..core.models import JobAnalysis, JobPosting, MasterProfile, now_iso

SCHEMA = """
CREATE TABLE IF NOT EXISTS profile (id INTEGER PRIMARY KEY CHECK (id = 1), json TEXT NOT NULL, version INTEGER NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS profile_history (version INTEGER PRIMARY KEY, json TEXT NOT NULL, saved_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, url TEXT, source TEXT, title TEXT, company TEXT, location TEXT,
    captured_at TEXT, posting_json TEXT NOT NULL, analysis_json TEXT, analysis_notes TEXT);
CREATE TABLE IF NOT EXISTS resumes (id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT NOT NULL REFERENCES jobs(id),
    version INTEGER NOT NULL, created_at TEXT NOT NULL, profile_version INTEGER, score INTEGER, provider TEXT,
    match_json TEXT, draft_json TEXT, changes_json TEXT, rejected_json TEXT DEFAULT '[]', doc_json TEXT,
    tex_path TEXT, pdf_path TEXT, validation_json TEXT, status TEXT NOT NULL, error TEXT,
    overrides_json TEXT DEFAULT '{}', notes_json TEXT DEFAULT '[]');
CREATE INDEX IF NOT EXISTS resumes_job ON resumes(job_id);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ai_cache (key TEXT PRIMARY KEY, value TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ai_usage (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, provider TEXT, model TEXT, task TEXT,
    input_tokens INTEGER, output_tokens INTEGER, cache_read_tokens INTEGER, cost_usd REAL, cached INTEGER);
"""


class Store:
    def __init__(self, path: Path | None = None):
        self.path = Path(path or paths.db_path())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        with self._conn() as c:
            c.executescript(SCHEMA)
            self._migrate(c)

    @staticmethod
    def _migrate(c) -> None:
        cols = {r["name"] for r in c.execute("PRAGMA table_info(resumes)")}
        if "overrides_json" not in cols:
            c.execute("ALTER TABLE resumes ADD COLUMN overrides_json TEXT DEFAULT '{}'")
        if "notes_json" not in cols:
            c.execute("ALTER TABLE resumes ADD COLUMN notes_json TEXT DEFAULT '[]'")

    @contextmanager
    def _conn(self):
        c = sqlite3.connect(self.path, timeout=10)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA foreign_keys=ON")
        try:
            yield c
            c.commit()
        finally:
            c.close()

    # ---------------- settings
    def get_setting(self, key: str, default=None):
        with self._conn() as c:
            r = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(r["value"]) if r else default

    def set_setting(self, key: str, value) -> None:
        with self._conn() as c:
            c.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                      (key, json.dumps(value)))

    # ---------------- profile
    def get_profile(self) -> tuple[MasterProfile | None, int]:
        with self._conn() as c:
            r = c.execute("SELECT json, version FROM profile WHERE id=1").fetchone()
        if not r:
            return None, 0
        return MasterProfile.model_validate_json(r["json"]), r["version"]

    def save_profile(self, profile: MasterProfile) -> int:
        data = profile.model_dump_json()
        with self._lock, self._conn() as c:
            r = c.execute("SELECT json, version FROM profile WHERE id=1").fetchone()
            if r and r["json"] == data:
                return r["version"]
            v = (r["version"] if r else 0) + 1
            ts = now_iso()
            c.execute("INSERT INTO profile(id,json,version,updated_at) VALUES(1,?,?,?) "
                      "ON CONFLICT(id) DO UPDATE SET json=excluded.json, version=excluded.version, updated_at=excluded.updated_at",
                      (data, v, ts))
            c.execute("INSERT INTO profile_history(version,json,saved_at) VALUES(?,?,?)", (v, data, ts))
            return v

    # ---------------- jobs
    def upsert_job(self, posting: JobPosting) -> tuple[str, bool]:
        """Returns (job_id, is_new)."""
        jid = posting.id
        with self._conn() as c:
            exists = c.execute("SELECT 1 FROM jobs WHERE id=?", (jid,)).fetchone() is not None
            c.execute("INSERT INTO jobs(id,url,source,title,company,location,captured_at,posting_json) VALUES(?,?,?,?,?,?,?,?) "
                      "ON CONFLICT(id) DO UPDATE SET posting_json=excluded.posting_json, title=excluded.title, "
                      "company=excluded.company, location=excluded.location",
                      (jid, posting.url, posting.source, posting.title, posting.company, posting.location,
                       posting.captured_at, posting.model_dump_json()))
        return jid, not exists

    def save_analysis(self, job_id: str, analysis: JobAnalysis, notes: list[str]) -> None:
        with self._conn() as c:
            c.execute("UPDATE jobs SET analysis_json=?, analysis_notes=? WHERE id=?",
                      (analysis.model_dump_json(), json.dumps(notes), job_id))

    def get_job(self, job_id: str) -> dict | None:
        with self._conn() as c:
            r = c.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if not r:
            return None
        d = dict(r)
        d["posting"] = JobPosting.model_validate_json(d.pop("posting_json"))
        aj = d.pop("analysis_json")
        d["analysis"] = JobAnalysis.model_validate_json(aj) if aj else None
        d["analysis_notes"] = json.loads(d["analysis_notes"] or "[]")
        return d

    def delete_job(self, job_id: str) -> None:
        for r in self.list_resumes(job_id):
            for p in (r.get("pdf_path"), r.get("tex_path")):
                if p:
                    Path(p).unlink(missing_ok=True)
        with self._conn() as c:
            c.execute("DELETE FROM resumes WHERE job_id=?", (job_id,))
            c.execute("DELETE FROM jobs WHERE id=?", (job_id,))

    # ---------------- resumes
    def next_version(self, job_id: str) -> int:
        with self._conn() as c:
            r = c.execute("SELECT COALESCE(MAX(version),0)+1 AS v FROM resumes WHERE job_id=?", (job_id,)).fetchone()
        return r["v"]

    def add_resume(self, **fields) -> int:
        cols = ", ".join(fields)
        q = ", ".join("?" for _ in fields)
        with self._conn() as c:
            cur = c.execute(f"INSERT INTO resumes({cols}) VALUES({q})", tuple(fields.values()))
            return cur.lastrowid

    def update_resume(self, rid: int, **fields) -> None:
        sets = ", ".join(f"{k}=?" for k in fields)
        with self._conn() as c:
            c.execute(f"UPDATE resumes SET {sets} WHERE id=?", (*fields.values(), rid))

    def get_resume(self, rid: int) -> dict | None:
        with self._conn() as c:
            r = c.execute("SELECT * FROM resumes WHERE id=?", (rid,)).fetchone()
        return dict(r) if r else None

    def list_resumes(self, job_id: str | None = None) -> list[dict]:
        with self._conn() as c:
            if job_id:
                rows = c.execute("SELECT * FROM resumes WHERE job_id=? ORDER BY version DESC", (job_id,)).fetchall()
            else:
                rows = c.execute("SELECT * FROM resumes ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]

    def history(self, limit: int = 500) -> list[dict]:
        """One row per job: latest resume version, for the History page."""
        with self._conn() as c:
            rows = c.execute("""
                SELECT j.id AS job_id, j.title, j.company, j.source, j.url, j.captured_at,
                       r.id AS resume_id, r.version, r.score, r.status, r.created_at, r.pdf_path
                FROM jobs j LEFT JOIN resumes r ON r.id = (SELECT id FROM resumes WHERE job_id=j.id ORDER BY version DESC LIMIT 1)
                ORDER BY COALESCE(r.created_at, j.captured_at) DESC LIMIT ?""", (limit,)).fetchall()
        return [dict(r) for r in rows]

    # ---------------- AI cache + usage
    def cache_get(self, key: str) -> str | None:
        with self._conn() as c:
            r = c.execute("SELECT value FROM ai_cache WHERE key=?", (key,)).fetchone()
        return r["value"] if r else None

    def cache_put(self, key: str, value: str) -> None:
        with self._conn() as c:
            c.execute("INSERT OR REPLACE INTO ai_cache(key,value,created_at) VALUES(?,?,?)", (key, value, now_iso()))

    def log_usage(self, task: str, u) -> None:
        with self._conn() as c:
            c.execute("INSERT INTO ai_usage(ts,provider,model,task,input_tokens,output_tokens,cache_read_tokens,cost_usd,cached) "
                      "VALUES(?,?,?,?,?,?,?,?,?)",
                      (now_iso(), u.provider, u.model, task, u.input_tokens, u.output_tokens, u.cache_read_tokens,
                       u.cost_usd, int(u.cached)))

    def usage_totals(self) -> dict:
        with self._conn() as c:
            r = c.execute("SELECT COUNT(*) n, COALESCE(SUM(input_tokens),0) i, COALESCE(SUM(output_tokens),0) o, "
                          "COALESCE(SUM(cost_usd),0) cost FROM ai_usage WHERE cached=0").fetchone()
        return dict(r)

    # ---------------- privacy
    def delete_everything(self) -> None:
        """Remove all user data: profile, jobs, resumes, cache, usage, generated files."""
        with self._conn() as c:
            for t in ("resumes", "jobs", "profile_history", "profile", "ai_cache", "ai_usage", "settings"):
                c.execute(f"DELETE FROM {t}")
        c = sqlite3.connect(self.path, timeout=10)
        try:  # rewrite the file so deleted rows can't be recovered from it
            c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            c.execute("VACUUM")
        finally:
            c.close()
        shutil.rmtree(paths.resumes_dir(), ignore_errors=True)
        paths.resumes_dir()
        for f in paths.logs_dir().glob("cvora.log*"):
            try:
                f.write_text("", encoding="utf-8")   # the open log handler keeps the file; empty it
            except OSError:
                pass

    @property
    def cache(self):
        store = self

        class _C:
            def get(self, k):
                return store.cache_get(k)

            def put(self, k, v):
                store.cache_put(k, v)
        return _C()
