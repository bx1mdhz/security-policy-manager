#!/usr/bin/env python3
"""Compliance frameworks, controls and policy mapping.

Frameworks shipped in the demo set:
    - CIS IG1 (CIS Controls Implementation Group 1 — basic cyber hygiene)
    - Cyber Essentials (UK NCSC — five technical controls)
    - CNDP Law 09-08 (Morocco — protection of personal data)

A control is "covered" when at least one approved policy is mapped to it.
"""
from db import row_to_dict, rows_to_dicts


def add_framework(conn, name, description=None, today=None):
    from datetime import date
    today = today or date.today().isoformat()
    cur = conn.execute(
        "INSERT OR IGNORE INTO frameworks (name, description, created_at)"
        " VALUES (?, ?, ?)", (name.strip(), description, today))
    conn.commit()
    if cur.lastrowid:
        return cur.lastrowid
    row = conn.execute("SELECT id FROM frameworks WHERE name = ?",
                       (name.strip(),)).fetchone()
    return row["id"]


def list_frameworks(conn):
    return rows_to_dicts(conn.execute(
        "SELECT * FROM frameworks ORDER BY name").fetchall())


def add_control(conn, framework_id, code, title, description=None):
    cur = conn.execute(
        "INSERT OR IGNORE INTO controls (framework_id, code, title,"
        " description) VALUES (?, ?, ?, ?)",
        (framework_id, code.strip(), title.strip(), description))
    conn.commit()
    if cur.lastrowid:
        return cur.lastrowid
    row = conn.execute(
        "SELECT id FROM controls WHERE framework_id = ? AND code = ?",
        (framework_id, code.strip())).fetchone()
    return row["id"]


def list_controls(conn, framework_id=None):
    if framework_id:
        return rows_to_dicts(conn.execute(
            "SELECT c.*, f.name AS framework_name FROM controls c"
            " JOIN frameworks f ON f.id = c.framework_id"
            " WHERE c.framework_id = ? ORDER BY c.code",
            (framework_id,)).fetchall())
    return rows_to_dicts(conn.execute(
        "SELECT c.*, f.name AS framework_name FROM controls c"
        " JOIN frameworks f ON f.id = c.framework_id"
        " ORDER BY f.name, c.code").fetchall())


def map_policy_to_control(conn, policy_id, control_id):
    """Link a policy to a control. Returns True if it was a new link."""
    cur = conn.execute(
        "INSERT OR IGNORE INTO policy_controls (policy_id, control_id)"
        " VALUES (?, ?)", (policy_id, control_id))
    conn.commit()
    return cur.rowcount == 1


def unmap_policy_from_control(conn, policy_id, control_id):
    cur = conn.execute(
        "DELETE FROM policy_controls WHERE policy_id = ? AND control_id = ?",
        (policy_id, control_id))
    conn.commit()
    return cur.rowcount == 1


def controls_for_policy(conn, policy_id):
    return rows_to_dicts(conn.execute(
        "SELECT c.*, f.name AS framework_name FROM controls c"
        " JOIN policy_controls pc ON pc.control_id = c.id"
        " JOIN frameworks f ON f.id = c.framework_id"
        " WHERE pc.policy_id = ? ORDER BY f.name, c.code",
        (policy_id,)).fetchall())


def policies_for_control(conn, control_id):
    return rows_to_dicts(conn.execute(
        "SELECT p.* FROM policies p JOIN policy_controls pc"
        " ON pc.policy_id = p.id WHERE pc.control_id = ? ORDER BY p.code",
        (control_id,)).fetchall())


def framework_coverage(conn, framework_id):
    """(covered, total, percent) for one framework.

    A control counts as covered when at least one *approved* policy
    is mapped to it.
    """
    total = conn.execute(
        "SELECT COUNT(*) AS n FROM controls WHERE framework_id = ?",
        (framework_id,)).fetchone()["n"]
    covered = conn.execute(
        "SELECT COUNT(DISTINCT c.id) AS n FROM controls c"
        " JOIN policy_controls pc ON pc.control_id = c.id"
        " JOIN policies p ON p.id = pc.policy_id"
        " WHERE c.framework_id = ? AND p.status = 'approved'",
        (framework_id,)).fetchone()["n"]
    pct = round(100.0 * covered / total, 1) if total else 0.0
    return covered, total, pct


def uncovered_controls(conn, framework_id):
    """Controls in a framework with no approved policy mapped to them."""
    return rows_to_dicts(conn.execute(
        "SELECT c.* FROM controls c WHERE c.framework_id = ?"
        " AND NOT EXISTS (SELECT 1 FROM policy_controls pc"
        " JOIN policies p ON p.id = pc.policy_id"
        " WHERE pc.control_id = c.id AND p.status = 'approved')"
        " ORDER BY c.code", (framework_id,)).fetchall())


def all_frameworks_coverage(conn):
    """Coverage summary for every framework."""
    out = []
    for fw in list_frameworks(conn):
        covered, total, pct = framework_coverage(conn, fw["id"])
        out.append({"framework": fw, "covered": covered,
                    "total": total, "percent": pct,
                    "gaps": uncovered_controls(conn, fw["id"])})
    return out
