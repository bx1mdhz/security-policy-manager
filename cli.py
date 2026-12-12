#!/usr/bin/env python3
"""Command-line interface for the Security Policy Manager."""
import argparse
import sys

import acknowledgements as ack
import compliance as comp
import db as dbmod
import demo_data
import exceptions as exc
import policies as pol
import reports as rep


def _get_policy(conn, code):
    policy = pol.get_policy_by_code(conn, code)
    if not policy:
        print("No policy with code %s" % code, file=sys.stderr)
        sys.exit(1)
    return policy


def _get_employee(conn, email):
    emp = conn.execute("SELECT * FROM employees WHERE email = ?",
                       (email.lower(),)).fetchone()
    if not emp:
        print("No employee with email %s" % email, file=sys.stderr)
        sys.exit(1)
    return emp


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="cli.py", description="Security Policy Manager CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="Create the database (optionally demo)")
    p.add_argument("--demo", action="store_true")

    p = sub.add_parser("list-policies", help="List policies")
    p.add_argument("--status")
    p.add_argument("--category")

    p = sub.add_parser("add-policy", help="Add a policy (draft, v1)")
    p.add_argument("code")
    p.add_argument("title")
    p.add_argument("--category", default="other")
    p.add_argument("--owner", required=True)
    p.add_argument("--content", required=True)
    p.add_argument("--review-date")

    p = sub.add_parser("show-policy", help="Show a policy and its versions")
    p.add_argument("code")

    p = sub.add_parser("set-status", help="Move a policy along its lifecycle")
    p.add_argument("code")
    p.add_argument("status", choices=pol.STATUSES)

    p = sub.add_parser("approve", help="Approve a version and assign it")
    p.add_argument("code")
    p.add_argument("version", type=int)
    p.add_argument("--by", required=True)
    p.add_argument("--due-date")

    p = sub.add_parser("add-employee", help="Add an employee")
    p.add_argument("name")
    p.add_argument("email")
    p.add_argument("department")
    p.add_argument("--role")

    p = sub.add_parser("list-employees", help="List employees")

    p = sub.add_parser("acknowledge", help="Record an acknowledgement")
    p.add_argument("email")
    p.add_argument("code")
    p.add_argument("--version", type=int, default=None)

    p = sub.add_parser("pending-acks", help="List pending acknowledgements")

    p = sub.add_parser("request-exception", help="Request a policy exception")
    p.add_argument("email")
    p.add_argument("code")
    p.add_argument("reason")
    p.add_argument("--risk", default="low", choices=exc.RISKS)
    p.add_argument("--expires")

    p = sub.add_parser("list-exceptions", help="List exception requests")
    p.add_argument("--status")

    p = sub.add_parser("decide-exception", help="Approve/reject an exception")
    p.add_argument("id", type=int)
    p.add_argument("decision", choices=("approved", "rejected"))
    p.add_argument("--by", required=True)

    p = sub.add_parser("compliance", help="Framework coverage summary")

    p = sub.add_parser("map", help="Map a policy to a control")
    p.add_argument("code")
    p.add_argument("framework")
    p.add_argument("control")

    sub.add_parser("reminders", help="Show review / ack / exception reminders")
    sub.add_parser("dashboard", help="Show dashboard numbers")

    p = sub.add_parser("report", help="Write Markdown + CSV reports")
    p.add_argument("--output", default="policy-report.md")
    p.add_argument("--policies-csv", default="policies.csv")
    p.add_argument("--acks-csv", default="acknowledgements.csv")

    args = parser.parse_args(argv)
    conn = dbmod.get_db()

    if args.cmd == "init":
        if args.demo:
            info = demo_data.load_demo(conn)
            print("Demo data loaded: %(policies)d policies, "
                  "%(employees)d employees, %(frameworks)d frameworks, "
                  "%(controls)d controls" % info)
        else:
            print("Database ready: spm.db")

    elif args.cmd == "list-policies":
        for p_ in pol.list_policies(conn, args.status, args.category):
            done, total, pct = ack.acknowledgement_rate(
                conn, p_["id"], p_["current_version"])
            print("%-14s %-32s %-9s v%d  ack %d/%d (%.1f%%)  review %s"
                  % (p_["code"], p_["title"][:32], p_["status"],
                     p_["current_version"], done, total, pct,
                     p_["review_date"] or "-"))

    elif args.cmd == "add-policy":
        pid, problems = pol.create_policy(
            conn, args.code, args.title, args.category, args.owner,
            args.content, review_date=args.review_date)
        if problems:
            print("Error: " + "; ".join(problems), file=sys.stderr)
            sys.exit(1)
        print("Policy %s created (id %d, draft v1)" % (args.code, pid))

    elif args.cmd == "show-policy":
        policy = _get_policy(conn, args.code)
        print("%s — %s [%s] owner: %s  review: %s"
              % (policy["code"], policy["title"], policy["status"],
                 policy["owner"], policy["review_date"] or "-"))
        for v in pol.get_versions(conn, policy["id"]):
            print("  v%d [%s] approved by %s on %s"
                  % (v["version"], v["status"], v["approved_by"] or "-",
                     v["approved_at"] or "-"))
        for c_ in comp.controls_for_policy(conn, policy["id"]):
            print("  maps to %s %s — %s"
                  % (c_["framework_name"], c_["code"], c_["title"]))

    elif args.cmd == "set-status":
        policy = _get_policy(conn, args.code)
        ok, problems = pol.change_status(conn, policy["id"], args.status)
        if not ok:
            print("Error: " + "; ".join(problems), file=sys.stderr)
            sys.exit(1)
        print("%s is now %s" % (args.code, args.status))

    elif args.cmd == "approve":
        policy = _get_policy(conn, args.code)
        ok, problems = pol.approve_version(
            conn, policy["id"], args.version, args.by)
        if not ok:
            print("Error: " + "; ".join(problems), file=sys.stderr)
            sys.exit(1)
        n = ack.assign_policy(conn, policy["id"], args.version,
                              due_date=args.due_date)
        print("%s v%d approved by %s; assigned to %d employees"
              % (args.code, args.version, args.by, n))

    elif args.cmd == "add-employee":
        emp_id, problems = ack.add_employee(
            conn, args.name, args.email, args.department, args.role)
        if problems:
            print("Error: " + "; ".join(problems), file=sys.stderr)
            sys.exit(1)
        print("Employee %s added (id %d)" % (args.name, emp_id))

    elif args.cmd == "list-employees":
        for e in ack.list_employees(conn, active_only=False):
            done, total, pct = ack.employee_compliance(conn, e["id"])
            print("%-22s %-36s %-12s ack %d/%d (%.1f%%) %s"
                  % (e["name"], e["email"], e["department"], done, total,
                     pct, "" if e["active"] else "[inactive]"))

    elif args.cmd == "acknowledge":
        policy = _get_policy(conn, args.code)
        emp = _get_employee(conn, args.email)
        version = args.version or policy["current_version"]
        ok, problems = ack.acknowledge(conn, emp["id"], policy["id"],
                                       version)
        if not ok:
            print("Error: " + "; ".join(problems), file=sys.stderr)
            sys.exit(1)
        print("%s acknowledged %s v%d" % (emp["name"], args.code, version))

    elif args.cmd == "pending-acks":
        pending = ack.pending_acknowledgements(conn)
        if not pending:
            print("No pending acknowledgements.")
        for a in pending:
            print("%-22s %-14s v%d  due %s"
                  % (a["employee_name"], a["policy_code"], a["version"],
                     a["due_date"] or "-"))

    elif args.cmd == "request-exception":
        policy = _get_policy(conn, args.code)
        emp = _get_employee(conn, args.email)
        exc_id, problems = exc.request_exception(
            conn, policy["id"], emp["id"], args.reason, risk=args.risk,
            expires_at=args.expires)
        if problems:
            print("Error: " + "; ".join(problems), file=sys.stderr)
            sys.exit(1)
        print("Exception #%d requested (pending)" % exc_id)

    elif args.cmd == "list-exceptions":
        for e in exc.list_exceptions(conn, args.status):
            print("#%-3d %-14s %-22s %-7s %-9s expires %s"
                  % (e["id"], e["policy_code"], e["employee_name"],
                     e["risk"], e["status"], e["expires_at"] or "-"))

    elif args.cmd == "decide-exception":
        ok, problems = exc.decide_exception(conn, args.id, args.decision,
                                            args.by)
        if not ok:
            print("Error: " + "; ".join(problems), file=sys.stderr)
            sys.exit(1)
        print("Exception #%d %s by %s" % (args.id, args.decision, args.by))

    elif args.cmd == "compliance":
        for fw in comp.all_frameworks_coverage(conn):
            print("%s: %d/%d controls covered (%.1f%%)"
                  % (fw["framework"]["name"], fw["covered"], fw["total"],
                     fw["percent"]))
            for gap in fw["gaps"]:
                print("   GAP: %s — %s" % (gap["code"], gap["title"]))

    elif args.cmd == "map":
        policy = _get_policy(conn, args.code)
        row = conn.execute(
            "SELECT c.id FROM controls c JOIN frameworks f"
            " ON f.id = c.framework_id WHERE f.name = ? AND c.code = ?",
            (args.framework, args.control)).fetchone()
        if not row:
            print("No control %s in framework %s"
                  % (args.control, args.framework), file=sys.stderr)
            sys.exit(1)
        new = comp.map_policy_to_control(conn, policy["id"], row["id"])
        print("Mapped %s to %s %s%s"
              % (args.code, args.framework, args.control,
                 "" if new else " (already mapped)"))

    elif args.cmd == "reminders":
        lines = rep.reminders(conn)
        print("\n".join(lines) if lines else "No reminders.")

    elif args.cmd == "dashboard":
        stats = rep.dashboard_stats(conn)
        print("Policies: %d (%s)" % (
            stats["total_policies"],
            ", ".join("%s %d" % (k, v)
                      for k, v in sorted(stats["by_status"].items()))))
        print("Employees: %d" % stats["total_employees"])
        print("Acknowledgements: %d/%d (%.1f%%)"
              % (stats["ack_done"], stats["ack_total"],
                 stats["ack_percent"]))
        print("Exceptions: %d pending, %d approved"
              % (stats["pending_exceptions"], stats["approved_exceptions"]))
        print("Reviews due: %d, overdue acks: %d"
              % (len(stats["due_reviews"]), len(stats["overdue_acks"])))
        for fw in stats["frameworks"]:
            print("  %s: %d/%d (%.1f%%)" % (fw["framework"]["name"],
                                            fw["covered"], fw["total"],
                                            fw["percent"]))

    elif args.cmd == "report":
        with open(args.output, "w") as f:
            f.write(rep.markdown_report(conn))
        with open(args.policies_csv, "w") as f:
            f.write(rep.policies_csv(conn))
        with open(args.acks_csv, "w") as f:
            f.write(rep.acknowledgements_csv(conn))
        print("Wrote %s, %s, %s"
              % (args.output, args.policies_csv, args.acks_csv))


if __name__ == "__main__":
    main()
