#!/usr/bin/env python3
"""SQLite store for the Security Policy Manager.

Tables:
    policies         — policy library entries (code, title, category, owner,
                       status, current version, review date)
    policy_versions  — versioned content of each policy (draft/review/
                       approved/retired lifecycle lives on the policy, the
                       version keeps the text that was approved)
    employees        — staff who must acknowledge policies
    acknowledgements — per-employee, per-policy-version acknowledgement
                       records (pending / acknowledged / overdue)
    frameworks       — compliance frameworks (CIS IG1, Cyber Essentials,
                       Morocco CNDP Law 09-08)
    controls         — individual controls inside a framework
    policy_controls  — many-to-many mapping policy <-> control
    exceptions       — exception requests with an approval workflow
"""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "spm.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS policies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    owner TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft',
    current_version INTEGER NOT NULL DEFAULT 1,
    effective_date TEXT,
    review_date TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS policy_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    policy_id INTEGER NOT NULL REFERENCES policies(id),
    version INTEGER NOT NULL,
    content TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft',
    approved_by TEXT,
    approved_at TEXT,
    created_at TEXT NOT NULL,
    UNIQUE(policy_id, version)
);
CREATE TABLE IF NOT EXISTS employees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    department TEXT NOT NULL,
    role TEXT,
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS acknowledgements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id INTEGER NOT NULL REFERENCES employees(id),
    policy_id INTEGER NOT NULL REFERENCES policies(id),
    version INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    due_date TEXT,
    acknowledged_at TEXT,
    created_at TEXT NOT NULL,
    UNIQUE(employee_id, policy_id, version)
);
CREATE TABLE IF NOT EXISTS frameworks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS controls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    framework_id INTEGER NOT NULL REFERENCES frameworks(id),
    code TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    UNIQUE(framework_id, code)
);
CREATE TABLE IF NOT EXISTS policy_controls (
    policy_id INTEGER NOT NULL REFERENCES policies(id),
    control_id INTEGER NOT NULL REFERENCES controls(id),
    PRIMARY KEY (policy_id, control_id)
);
CREATE TABLE IF NOT EXISTS exceptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    policy_id INTEGER NOT NULL REFERENCES policies(id),
    employee_id INTEGER NOT NULL REFERENCES employees(id),
    reason TEXT NOT NULL,
    risk TEXT NOT NULL DEFAULT 'low',
    status TEXT NOT NULL DEFAULT 'pending',
    requested_at TEXT NOT NULL,
    decided_by TEXT,
    decided_at TEXT,
    expires_at TEXT
);
"""


def get_db(path=None):
    db_path = Path(path) if path else DB_PATH
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    conn.commit()
    return conn


def row_to_dict(row):
    return dict(row) if row is not None else None


def rows_to_dicts(rows):
    return [dict(r) for r in rows]
