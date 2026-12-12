#!/usr/bin/env python3
"""Policy library: CRUD, versioning and the lifecycle.

Lifecycle: draft -> review -> approved -> retired.
A policy can also go back: review -> draft (needs changes).
A new version is created in draft; approving it makes it the current
version and moves the policy to approved.
"""
from datetime import date

from db import row_to_dict, rows_to_dicts

STATUSES = ("draft", "review", "approved", "retired")
CATEGORIES = ("acceptable-use", "password", "remote-work",
              "incident-response", "data-protection", "access-control",
              "other")

# Allowed status transitions for a policy.
TRANSITIONS = {
    "draft": ("review", "retired"),
    "review": ("draft", "approved", "retired"),
    "approved": ("review", "retired"),
    "retired": ("draft",),
}


def validate_policy(code, title, category, owner):
    problems = []
    if not code or not code.strip():
        problems.append("code is required")
    elif not code.replace("-", "").replace("_", "").isalnum():
        problems.append("code must contain only letters, digits, - and _")
    if not title or not title.strip():
        problems.append("title is required")
    if category not in CATEGORIES:
        problems.append("unknown category: %s" % category)
    if not owner or not owner.strip():
        problems.append("owner is required")
    return problems


def create_policy(conn, code, title, category, owner, content,
                  effective_date=None, review_date=None, today=None):
    """Create a policy with its version 1. Returns (policy_id, problems)."""
    problems = validate_policy(code, title, category, owner)
    if not content or not content.strip():
        problems.append("content is required")
    if problems:
        return None, problems
    today = today or date.today().isoformat()
    import sqlite3
    try:
        cur = conn.execute(
            "INSERT INTO policies (code, title, category, owner, status,"
            " current_version, effective_date, review_date, created_at)"
            " VALUES (?, ?, ?, ?, 'draft', 1, ?, ?, ?)",
            (code.strip(), title.strip(), category, owner.strip(),
             effective_date, review_date, today))
    except sqlite3.IntegrityError:
        return None, ["a policy with code %s already exists" % code.strip()]
    policy_id = cur.lastrowid
    conn.execute(
        "INSERT INTO policy_versions (policy_id, version, content,"
        " status, created_at) VALUES (?, 1, ?, 'draft', ?)",
        (policy_id, content.strip(), today))
    conn.commit()
    return policy_id, []


def get_policy(conn, policy_id):
    return row_to_dict(conn.execute(
        "SELECT * FROM policies WHERE id = ?", (policy_id,)).fetchone())


def get_policy_by_code(conn, code):
    return row_to_dict(conn.execute(
        "SELECT * FROM policies WHERE code = ?", (code,)).fetchone())


def list_policies(conn, status=None, category=None):
    sql = "SELECT * FROM policies"
    where, params = [], []
    if status:
        where.append("status = ?")
        params.append(status)
    if category:
        where.append("category = ?")
        params.append(category)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY code"
    return rows_to_dicts(conn.execute(sql, params).fetchall())


def get_versions(conn, policy_id):
    return rows_to_dicts(conn.execute(
        "SELECT * FROM policy_versions WHERE policy_id = ?"
        " ORDER BY version DESC", (policy_id,)).fetchall())


def get_version(conn, policy_id, version):
    return row_to_dict(conn.execute(
        "SELECT * FROM policy_versions WHERE policy_id = ? AND version = ?",
        (policy_id, version)).fetchone())


def change_status(conn, policy_id, new_status, today=None):
    """Move a policy along its lifecycle. Returns (ok, problems)."""
    policy = get_policy(conn, policy_id)
    if not policy:
        return False, ["policy not found"]
    if new_status not in STATUSES:
        return False, ["unknown status: %s" % new_status]
    if new_status not in TRANSITIONS.get(policy["status"], ()):
        return False, ["cannot move %s -> %s"
                       % (policy["status"], new_status)]
    today = today or date.today().isoformat()
    conn.execute("UPDATE policies SET status = ? WHERE id = ?",
                 (new_status, policy_id))
    if new_status == "approved":
        # The current version is the approved one.
        conn.execute(
            "UPDATE policy_versions SET status = 'approved',"
            " approved_at = COALESCE(approved_at, ?) WHERE policy_id = ?"
            " AND version = ?",
            (today, policy_id, policy["current_version"]))
    conn.commit()
    return True, []


def new_version(conn, policy_id, content, today=None):
    """Start a new draft version of a policy. Returns (version, problems)."""
    policy = get_policy(conn, policy_id)
    if not policy:
        return None, ["policy not found"]
    if not content or not content.strip():
        return None, ["content is required"]
    version = policy["current_version"] + 1
    today = today or date.today().isoformat()
    conn.execute(
        "INSERT INTO policy_versions (policy_id, version, content,"
        " status, created_at) VALUES (?, ?, ?, 'draft', ?)",
        (policy_id, version, content.strip(), today))
    conn.execute(
        "UPDATE policies SET current_version = ?, status = 'draft'"
        " WHERE id = ?", (version, policy_id))
    conn.commit()
    return version, []


def approve_version(conn, policy_id, version, approved_by, today=None):
    """Approve a draft version: it becomes current and the policy approved."""
    policy = get_policy(conn, policy_id)
    if not policy:
        return False, ["policy not found"]
    ver = get_version(conn, policy_id, version)
    if not ver:
        return False, ["version %s not found" % version]
    if ver["status"] == "approved":
        return False, ["version %s is already approved" % version]
    if not approved_by or not approved_by.strip():
        return False, ["approver name is required"]
    today = today or date.today().isoformat()
    conn.execute(
        "UPDATE policy_versions SET status = 'approved',"
        " approved_by = ?, approved_at = ? WHERE id = ?",
        (approved_by.strip(), today, ver["id"]))
    conn.execute(
        "UPDATE policies SET current_version = ?, status = 'approved',"
        " effective_date = ? WHERE id = ?",
        (version, today, policy_id))
    conn.commit()
    return True, []


def delete_policy(conn, policy_id):
    policy = get_policy(conn, policy_id)
    if not policy:
        return False
    conn.execute("DELETE FROM policy_controls WHERE policy_id = ?",
                 (policy_id,))
    conn.execute("DELETE FROM acknowledgements WHERE policy_id = ?",
                 (policy_id,))
    conn.execute("DELETE FROM exceptions WHERE policy_id = ?",
                 (policy_id,))
    conn.execute("DELETE FROM policy_versions WHERE policy_id = ?",
                 (policy_id,))
    conn.execute("DELETE FROM policies WHERE id = ?", (policy_id,))
    conn.commit()
    return True


def policies_due_for_review(conn, today=None):
    """Approved policies whose review date has passed (or is today)."""
    today = today or date.today().isoformat()
    return rows_to_dicts(conn.execute(
        "SELECT * FROM policies WHERE status = 'approved'"
        " AND review_date IS NOT NULL AND review_date <= ?"
        " ORDER BY review_date", (today,)).fetchall())


def policies_expiring_soon(conn, days=30, today=None):
    """Approved policies with a review date within the next `days` days."""
    from datetime import timedelta
    today = today or date.today().isoformat()
    limit = (date.fromisoformat(today) + timedelta(days=days)).isoformat()
    return rows_to_dicts(conn.execute(
        "SELECT * FROM policies WHERE status = 'approved'"
        " AND review_date IS NOT NULL AND review_date > ?"
        " AND review_date <= ? ORDER BY review_date",
        (today, limit)).fetchall())
