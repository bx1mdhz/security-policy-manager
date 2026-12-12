#!/usr/bin/env python3
"""Exception requests: ask to deviate from a policy, with an approval
workflow. Statuses: pending -> approved / rejected. Approved exceptions
expire (expires_at); expired ones are reported separately.
"""
from datetime import date

from db import row_to_dict, rows_to_dicts

STATUSES = ("pending", "approved", "rejected", "expired")
RISKS = ("low", "medium", "high")


def request_exception(conn, policy_id, employee_id, reason, risk="low",
                      expires_at=None, today=None):
    """Create an exception request. Returns (exception_id, problems)."""
    problems = []
    if not reason or not reason.strip():
        problems.append("reason is required")
    if risk not in RISKS:
        problems.append("unknown risk level: %s" % risk)
    if problems:
        return None, problems
    today = today or date.today().isoformat()
    cur = conn.execute(
        "INSERT INTO exceptions (policy_id, employee_id, reason, risk,"
        " status, requested_at, expires_at)"
        " VALUES (?, ?, ?, ?, 'pending', ?, ?)",
        (policy_id, employee_id, reason.strip(), risk, today, expires_at))
    conn.commit()
    return cur.lastrowid, []


def get_exception(conn, exception_id):
    return row_to_dict(conn.execute(
        "SELECT e.*, p.code AS policy_code, p.title AS policy_title,"
        " emp.name AS employee_name FROM exceptions e"
        " JOIN policies p ON p.id = e.policy_id"
        " JOIN employees emp ON emp.id = e.employee_id"
        " WHERE e.id = ?", (exception_id,)).fetchone())


def list_exceptions(conn, status=None):
    sql = ("SELECT e.*, p.code AS policy_code, p.title AS policy_title,"
           " emp.name AS employee_name FROM exceptions e"
           " JOIN policies p ON p.id = e.policy_id"
           " JOIN employees emp ON emp.id = e.employee_id")
    params = []
    if status:
        sql += " WHERE e.status = ?"
        params.append(status)
    sql += " ORDER BY e.requested_at DESC, e.id DESC"
    return rows_to_dicts(conn.execute(sql, params).fetchall())


def decide_exception(conn, exception_id, decision, decided_by, today=None):
    """Approve or reject a pending exception. Returns (ok, problems)."""
    if decision not in ("approved", "rejected"):
        return False, ["decision must be 'approved' or 'rejected'"]
    exc = conn.execute("SELECT * FROM exceptions WHERE id = ?",
                       (exception_id,)).fetchone()
    if not exc:
        return False, ["exception not found"]
    if exc["status"] != "pending":
        return False, ["exception is already %s" % exc["status"]]
    if not decided_by or not decided_by.strip():
        return False, ["decider name is required"]
    today = today or date.today().isoformat()
    conn.execute(
        "UPDATE exceptions SET status = ?, decided_by = ?, decided_at = ?"
        " WHERE id = ?", (decision, decided_by.strip(), today, exception_id))
    conn.commit()
    return True, []


def expire_old_exceptions(conn, today=None):
    """Mark approved exceptions whose expiry date passed as expired.

    Returns the number of exceptions expired.
    """
    today = today or date.today().isoformat()
    cur = conn.execute(
        "UPDATE exceptions SET status = 'expired' WHERE status = 'approved'"
        " AND expires_at IS NOT NULL AND expires_at < ?", (today,))
    conn.commit()
    return cur.rowcount


def exceptions_expiring_soon(conn, days=14, today=None):
    """Approved exceptions expiring within the next `days` days."""
    from datetime import timedelta
    today = today or date.today().isoformat()
    limit = (date.fromisoformat(today) + timedelta(days=days)).isoformat()
    return rows_to_dicts(conn.execute(
        "SELECT e.*, p.code AS policy_code, p.title AS policy_title,"
        " emp.name AS employee_name FROM exceptions e"
        " JOIN policies p ON p.id = e.policy_id"
        " JOIN employees emp ON emp.id = e.employee_id"
        " WHERE e.status = 'approved' AND e.expires_at IS NOT NULL"
        " AND e.expires_at >= ? AND e.expires_at <= ?"
        " ORDER BY e.expires_at", (today, limit)).fetchall())
