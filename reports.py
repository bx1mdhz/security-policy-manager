#!/usr/bin/env python3
"""Dashboard stats, reminders and Markdown/CSV reports."""
import csv
import io
from datetime import date

import acknowledgements as ack
import compliance as comp
import exceptions as exc
import policies as pol


def dashboard_stats(conn, today=None):
    """Everything the dashboard needs, in one dict."""
    today = today or date.today().isoformat()
    policies_list = pol.list_policies(conn)
    by_status = {}
    for p in policies_list:
        by_status[p["status"]] = by_status.get(p["status"], 0) + 1
    total_acks = conn.execute(
        "SELECT COUNT(*) AS n FROM acknowledgements").fetchone()["n"]
    done_acks = conn.execute(
        "SELECT COUNT(*) AS n FROM acknowledgements"
        " WHERE status = 'acknowledged'").fetchone()["n"]
    ack_pct = round(100.0 * done_acks / total_acks, 1) if total_acks else 0.0
    exc.expire_old_exceptions(conn, today)
    return {
        "total_policies": len(policies_list),
        "by_status": by_status,
        "total_employees": len(ack.list_employees(conn)),
        "ack_done": done_acks,
        "ack_total": total_acks,
        "ack_percent": ack_pct,
        "pending_exceptions": len(exc.list_exceptions(conn, "pending")),
        "approved_exceptions": len(exc.list_exceptions(conn, "approved")),
        "due_reviews": pol.policies_due_for_review(conn, today),
        "expiring_reviews": pol.policies_expiring_soon(conn, 30, today),
        "overdue_acks": ack.overdue_acknowledgements(conn, today),
        "expiring_exceptions": exc.exceptions_expiring_soon(conn, 14, today),
        "frameworks": comp.all_frameworks_coverage(conn),
    }


def reminders(conn, today=None):
    """Human-readable reminder lines for reviews, acks and exceptions."""
    stats = dashboard_stats(conn, today)
    out = []
    for p in stats["due_reviews"]:
        out.append("REVIEW DUE: %s (%s) — review date %s"
                   % (p["code"], p["title"], p["review_date"]))
    for p in stats["expiring_reviews"]:
        out.append("REVIEW SOON: %s (%s) — review date %s"
                   % (p["code"], p["title"], p["review_date"]))
    for a in stats["overdue_acks"]:
        out.append("ACK OVERDUE: %s has not acknowledged %s (due %s)"
                   % (a["employee_name"], a["policy_code"], a["due_date"]))
    for e in stats["expiring_exceptions"]:
        out.append("EXCEPTION EXPIRING: %s's exception to %s expires %s"
                   % (e["employee_name"], e["policy_code"], e["expires_at"]))
    return out


def markdown_report(conn, today=None):
    """Full compliance report as Markdown text."""
    today = today or date.today().isoformat()
    stats = dashboard_stats(conn, today)
    lines = ["# Security Policy Compliance Report",
             "",
             "Generated: %s" % today,
             "",
             "## Summary",
             "",
             "- Policies: %d total (%s)"
             % (stats["total_policies"],
                ", ".join("%s %d" % (k, v)
                          for k, v in sorted(stats["by_status"].items()))),
             "- Employees: %d" % stats["total_employees"],
             "- Acknowledgements: %d / %d (%.1f%%)"
             % (stats["ack_done"], stats["ack_total"],
                stats["ack_percent"]),
             "- Exceptions: %d pending, %d approved"
             % (stats["pending_exceptions"], stats["approved_exceptions"]),
             "",
             "## Policies",
             "",
             "| Code | Title | Status | Version | Owner | Review date | Ack % |",
             "|---|---|---|---|---|---|---|",
             ]
    for p in pol.list_policies(conn):
        _, _, pct = ack.acknowledgement_rate(
            conn, p["id"], p["current_version"])
        lines.append("| %s | %s | %s | v%d | %s | %s | %.1f%% |"
                     % (p["code"], p["title"], p["status"],
                        p["current_version"], p["owner"],
                        p["review_date"] or "-", pct))
    lines += ["",
              "## Framework coverage",
              "",
              "| Framework | Covered | Total | % |",
              "|---|---|---|---|"]
    for fw in stats["frameworks"]:
        lines.append("| %s | %d | %d | %.1f%% |"
                     % (fw["framework"]["name"], fw["covered"],
                        fw["total"], fw["percent"]))
        for gap in fw["gaps"]:
            lines.append("  - GAP: %s — %s" % (gap["code"], gap["title"]))
    lines += ["",
              "## Reviews due",
              ""]
    if stats["due_reviews"]:
        for p in stats["due_reviews"]:
            lines.append("- %s (%s), review date %s"
                         % (p["code"], p["title"], p["review_date"]))
    else:
        lines.append("- None.")
    lines += ["",
              "## Overdue acknowledgements",
              ""]
    if stats["overdue_acks"]:
        for a in stats["overdue_acks"]:
            lines.append("- %s — %s (due %s)"
                         % (a["employee_name"], a["policy_code"],
                            a["due_date"]))
    else:
        lines.append("- None.")
    lines += ["",
              "## Exceptions",
              ""]
    for e in exc.list_exceptions(conn):
        lines.append("- #%d %s — %s (%s, %s)%s"
                     % (e["id"], e["policy_code"], e["employee_name"],
                        e["risk"], e["status"],
                        (" — expires " + e["expires_at"])
                        if e["expires_at"] else ""))
    lines.append("")
    return "\n".join(lines)


def policies_csv(conn):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["code", "title", "category", "status", "version",
                "owner", "effective_date", "review_date"])
    for p in pol.list_policies(conn):
        w.writerow([p["code"], p["title"], p["category"], p["status"],
                    p["current_version"], p["owner"],
                    p["effective_date"] or "", p["review_date"] or ""])
    return buf.getvalue()


def acknowledgements_csv(conn):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["employee", "email", "policy", "version", "status",
                "due_date", "acknowledged_at"])
    rows = conn.execute(
        "SELECT a.*, e.name AS employee_name, e.email, p.code AS policy_code"
        " FROM acknowledgements a JOIN employees e ON e.id = a.employee_id"
        " JOIN policies p ON p.id = a.policy_id"
        " ORDER BY e.name, p.code").fetchall()
    for r in rows:
        w.writerow([r["employee_name"], r["email"], r["policy_code"],
                    r["version"], r["status"], r["due_date"] or "",
                    r["acknowledged_at"] or ""])
    return buf.getvalue()
