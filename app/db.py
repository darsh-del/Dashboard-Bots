"""This app's OWN sqlite DB: dashboard logins, golden test cases/runs/results, deployment history.

Split out from the combined okghumo-ai-assitant repo's app/db.py: the Okghumo vendor chatbot's own tables
(credentials, tasks, inbox, wa_seen, proposals, wa_account) stayed in that repo, since this dashboard no
longer shares a database file with it.

ponytail: single sqlite file, one process. Move to Postgres if this ever runs on more than one host.
"""
import os
import sqlite3
from contextlib import closing

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(  -- dashboard logins (staff of the company)
  id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL UNIQUE, username TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL DEFAULT '', pw_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'user',
  is_super INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS golden_tests(  -- golden test cases per agent (app/golden_tests.py); edited by admins only
  id INTEGER PRIMARY KEY AUTOINCREMENT, agent_id TEXT NOT NULL, question TEXT NOT NULL,
  expected TEXT NOT NULL DEFAULT '', created_by TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS golden_tests_agent ON golden_tests(agent_id);
CREATE TABLE IF NOT EXISTS golden_test_runs(  -- one row per "run all golden tests" (manual button or deploy webhook)
  id INTEGER PRIMARY KEY AUTOINCREMENT, agent_id TEXT NOT NULL, trigger TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS golden_test_results(  -- one row per test case per run; question/expected snapshotted at run time
  id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER NOT NULL, test_id INTEGER, question TEXT NOT NULL,
  expected TEXT NOT NULL DEFAULT '', answer TEXT, error TEXT, handoff INTEGER NOT NULL DEFAULT 0,
  handoff_reason TEXT, session_capped INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS golden_test_results_run ON golden_test_results(run_id);
CREATE TABLE IF NOT EXISTS deployments(  -- one row per deploy webhook call (app/golden_tests.py); "what's live now"
  id INTEGER PRIMARY KEY AUTOINCREMENT, agent_id TEXT NOT NULL, version TEXT NOT NULL, branch TEXT,
  commit_sha TEXT, notes TEXT, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS deployments_agent ON deployments(agent_id);
"""

MIGRATIONS: list[tuple[str, str, str]] = []  # columns added after first release go here (see original repo's db.py)


def connect() -> sqlite3.Connection:
    path = os.environ.get("DB_PATH", "data/app.db")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    c = sqlite3.connect(path, timeout=10, isolation_level=None)  # autocommit; explicit BEGIN where needed
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.executescript(SCHEMA)
    for table, col, ddl in MIGRATIONS:
        if col not in {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}:
            try:
                c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
            except sqlite3.OperationalError:  # two processes raced to add it
                pass
    return c


def run(sql: str, args: tuple = ()) -> list[sqlite3.Row]:
    with closing(connect()) as c:
        return c.execute(sql, args).fetchall()
