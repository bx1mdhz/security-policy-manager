#!/usr/bin/env python3
"""Employees and acknowledgement tracking.

When a policy version is approved, it is assigned to every active
employee; each employee acknowledges it (or it becomes overdue past
its due date). Compliance rate = acknowledged / assigned.
"""
from datetime import date

from db import row_to_dict, rows_to_dicts


def validate_employee(name, email, department):
    problems = []
    if not name or not name.strip():
        problems.append("name is required")
    if not email or "@" not in email or "." not in email.split("@")[-1]:
        problems.append("a valid email is required")
    if not department or not department.strip():
        problems.append("department is required")
    return problems


def add_employee(conn, name, email, department, role=None, today=None):
    problems = validate_employee(name, email, department)
    if problems:
        return None, problems
    today = today or date.today().isoformat()
    cur = conn.execute(
        "INSERT INTO employees (name, email, department, role, created_at)"
        " VALUES (?, ?, ?, ?, ?)",
        (name.strip(), email.strip().lower(), department.strip(),
         (role or "").strip() or None, today))
    conn.commit()
    return cur.lastrowid, []


def get_employee(conn, employee_id):
    return row_to_dict(conn.execute(
        "SELECT * FROM employees WHERE id = ?", (employee_id,)).fetchone())


def list_employees(conn, active_only=True):
    sql = "SELECT * FROM employees"
    if active_only:
        sql += " WHERE active = 1"
    sql += " ORDER BY name"
    return rows_to_dicts(conn.execute(sql).fetchall())


def deactivate_employee(conn, employee_id):
    conn.execute("UPDATE employees SET active = 0 WHERE id = ?",
                 (employee_id,))
    conn.commit()
    return get_employee(conn, employee_id)


def assign_policy(conn, policy_id, version, due_date=None, today=None):
    """Assign a policy version to every active employee who lacks a record.

    Returns the number of new assignments created.
    """
    today = today or date.today().isoformat()
    created = 0
    for emp in list_employees(conn):
        cur = conn.execute(
            "INSERT OR IGNORE INTO acknowledgements"
            " (employee_id, policy_id, version, status, due_date, created_at)"
            " VALUES (?, ?, ?, 'pending', ?, ?)",
            (emp["id"], policy_id, version, due_date, today))
        created += cur.rowcount
    conn.commit()
    return created


def acknowledge(conn, employee_id, policy_id, version, today=None):
    """Record an employee's acknowledgement. Returns (ok, problems)."""
    today = today or date.today().isoformat()
    rec = row_to_dict(conn.execute(
        "SELECT * FROM acknowledgements WHERE employee_id = ?"
        " AND policy_id = ? AND version = ?",
        (employee_id, policy_id, version)).fetchone())
    if not rec:
        return False, ["no assignment for this employee/policy/version"]
    if rec["status"] == "acknowledged":
        return False, ["already acknowledged"]
    conn.execute(
        "UPDATE acknowledgements SET status = 'acknowledged',"
        " acknowledged_at = ? WHERE id = ?", (today, rec["id"]))
    conn.commit()
    return True, []


def acknowledgement_rate(conn, policy_id, version=None):
    """Return (acknowledged, total, percent) for a policy (and version)."""
    sql = ("SELECT COUNT(*) AS total,"
           " SUM(CASE WHEN status = 'acknowledged' THEN 1 ELSE 0 END)"
           " AS done FROM acknowledgements WHERE policy_id = ?")
    params = [policy_id]
    if version is not None:
        sql += " AND version = ?"
        params.append(version)
    row = conn.execute(sql, params).fetchone()
    total = row["total"] or 0
    done = row["done"] or 0
    pct = round(100.0 * done / total, 1) if total else 0.0
    return done, total, pct


def pending_acknowledgements(conn, employee_id=None, today=None):
    """Pending (or overdue) acknowledgements, oldest due date first."""
    sql = ("SELECT a.*, e.name AS employee_name, p.code AS policy_code,"
           " p.title AS policy_title FROM acknowledgements a"
           " JOIN employees e ON e.id = a.employee_id"
           " JOIN policies p ON p.id = a.policy_id"
           " WHERE a.status = 'pending'")
    params = []
    if employee_id:
        sql += " AND a.employee_id = ?"
        params.append(employee_id)
    sql += " ORDER BY a.due_date IS NULL, a.due_date, a.created_at"
    return rows_to_dicts(conn.execute(sql, params).fetchall())


def overdue_acknowledgements(conn, today=None):
    """Pending acknowledgements whose due date has passed."""
    today = today or date.today().isoformat()
    return rows_to_dicts(conn.execute(
        "SELECT a.*, e.name AS employee_name, p.code AS policy_code,"
        " p.title AS policy_title FROM acknowledgements a"
        " JOIN employees e ON e.id = a.employee_id"
        " JOIN policies p ON p.id = a.policy_id"
        " WHERE a.status = 'pending' AND a.due_date IS NOT NULL"
        " AND a.due_date < ? ORDER BY a.due_date",
        (today,)).fetchall())


def employee_compliance(conn, employee_id):
    """(acknowledged, total, percent) for one employee across all policies."""
    row = conn.execute(
        "SELECT COUNT(*) AS total,"
        " SUM(CASE WHEN status = 'acknowledged' THEN 1 ELSE 0 END) AS done"
        " FROM acknowledgements WHERE employee_id = ?",
        (employee_id,)).fetchone()
    total = row["total"] or 0
    done = row["done"] or 0
    pct = round(100.0 * done / total, 1) if total else 0.0
    return done, total, pct
