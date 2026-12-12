#!/usr/bin/env python3
"""Flask web UI for the Security Policy Manager — port 3131.

Pages: Dashboard · Policies · Employees · Acknowledgements ·
Compliance · Exceptions · Reports.
"""
from datetime import date

from flask import (Flask, abort, redirect, render_template, request,
                   Response, url_for)

import acknowledgements as ack
import compliance as comp
import db as dbmod
import demo_data
import exceptions as exc
import policies as pol
import reports as rep

app = Flask(__name__)


def conn():
    return dbmod.get_db()


def today():
    return date.today().isoformat()


@app.route("/")
def dashboard():
    with conn() as c:
        stats = rep.dashboard_stats(c, today())
    return render_template("dashboard.html", stats=stats, today=today())


@app.route("/demo", methods=["POST"])
def load_demo():
    with conn() as c:
        demo_data.load_demo(c)
    return redirect(url_for("dashboard"))


# ---------------------------------------------------------------------------
# Policies
# ---------------------------------------------------------------------------

@app.route("/policies")
def policy_list():
    status = request.args.get("status") or None
    category = request.args.get("category") or None
    with conn() as c:
        policies_list = pol.list_policies(c, status, category)
        rates = {p["id"]: ack.acknowledgement_rate(
            c, p["id"], p["current_version"]) for p in policies_list}
    return render_template("policies.html", policies=policies_list,
                           rates=rates, status=status, category=category,
                           statuses=pol.STATUSES,
                           categories=pol.CATEGORIES)


@app.route("/policies/<int:policy_id>")
def policy_detail(policy_id):
    with conn() as c:
        policy = pol.get_policy(c, policy_id)
        if not policy:
            abort(404)
        versions = pol.get_versions(c, policy_id)
        controls = comp.controls_for_policy(c, policy_id)
        done, total, pct = ack.acknowledgement_rate(
            c, policy_id, policy["current_version"])
        acks = c.execute(
            "SELECT a.*, e.name AS employee_name FROM acknowledgements a"
            " JOIN employees e ON e.id = a.employee_id"
            " WHERE a.policy_id = ? AND a.version = ?"
            " ORDER BY e.name",
            (policy_id, policy["current_version"])).fetchall()
        all_controls = comp.list_controls(c)
        exceptions_list = exc.list_exceptions(c)
        exceptions_list = [e for e in exceptions_list
                           if e["policy_id"] == policy_id]
    return render_template("policy_detail.html", policy=policy,
                           versions=versions, controls=controls,
                           ack_done=done, ack_total=total, ack_pct=pct,
                           acks=acks, all_controls=all_controls,
                           exceptions=exceptions_list)


@app.route("/policies/add", methods=["POST"])
def policy_add():
    with conn() as c:
        pid, problems = pol.create_policy(
            c, request.form.get("code", ""), request.form.get("title", ""),
            request.form.get("category", "other"),
            request.form.get("owner", ""),
            request.form.get("content", ""),
            effective_date=request.form.get("effective_date") or None,
            review_date=request.form.get("review_date") or None)
        if problems:
            return render_template("policies.html",
                                   policies=pol.list_policies(c),
                                   rates={}, status=None, category=None,
                                   statuses=pol.STATUSES,
                                   categories=pol.CATEGORIES,
                                   error="; ".join(problems)), 400
    return redirect(url_for("policy_detail", policy_id=pid))


@app.route("/policies/<int:policy_id>/status", methods=["POST"])
def policy_status(policy_id):
    new_status = request.form.get("status", "")
    with conn() as c:
        ok, problems = pol.change_status(c, policy_id, new_status)
        if not ok:
            return "; ".join(problems), 400
    return redirect(url_for("policy_detail", policy_id=policy_id))


@app.route("/policies/<int:policy_id>/new-version", methods=["POST"])
def policy_new_version(policy_id):
    with conn() as c:
        version, problems = pol.new_version(
            c, policy_id, request.form.get("content", ""))
        if problems:
            return "; ".join(problems), 400
    return redirect(url_for("policy_detail", policy_id=policy_id))


@app.route("/policies/<int:policy_id>/approve", methods=["POST"])
def policy_approve(policy_id):
    version = int(request.form.get("version", "0"))
    with conn() as c:
        ok, problems = pol.approve_version(
            c, policy_id, version, request.form.get("approved_by", ""))
        if not ok:
            return "; ".join(problems), 400
        due = request.form.get("due_date") or None
        ack.assign_policy(c, policy_id, version, due_date=due)
    return redirect(url_for("policy_detail", policy_id=policy_id))


@app.route("/policies/<int:policy_id>/map", methods=["POST"])
def policy_map(policy_id):
    control_id = int(request.form.get("control_id", "0"))
    with conn() as c:
        comp.map_policy_to_control(c, policy_id, control_id)
    return redirect(url_for("policy_detail", policy_id=policy_id))


@app.route("/policies/<int:policy_id>/unmap", methods=["POST"])
def policy_unmap(policy_id):
    control_id = int(request.form.get("control_id", "0"))
    with conn() as c:
        comp.unmap_policy_from_control(c, policy_id, control_id)
    return redirect(url_for("policy_detail", policy_id=policy_id))


@app.route("/policies/<int:policy_id>/delete", methods=["POST"])
def policy_delete(policy_id):
    with conn() as c:
        pol.delete_policy(c, policy_id)
    return redirect(url_for("policy_list"))


# ---------------------------------------------------------------------------
# Employees & acknowledgements
# ---------------------------------------------------------------------------

@app.route("/employees", methods=["GET", "POST"])
def employee_list():
    with conn() as c:
        if request.method == "POST":
            _, problems = ack.add_employee(
                c, request.form.get("name", ""),
                request.form.get("email", ""),
                request.form.get("department", ""),
                request.form.get("role", ""))
            if problems:
                return "; ".join(problems), 400
            return redirect(url_for("employee_list"))
        employees = ack.list_employees(c, active_only=False)
        rates = {e["id"]: ack.employee_compliance(c, e["id"])
                 for e in employees}
    return render_template("employees.html", employees=employees,
                           rates=rates)


@app.route("/employees/<int:employee_id>/deactivate", methods=["POST"])
def employee_deactivate(employee_id):
    with conn() as c:
        ack.deactivate_employee(c, employee_id)
    return redirect(url_for("employee_list"))


@app.route("/acknowledgements")
def acknowledgement_list():
    employee_id = request.args.get("employee_id", type=int)
    with conn() as c:
        pending = ack.pending_acknowledgements(c, employee_id)
        overdue = ack.overdue_acknowledgements(c, today())
        employees = ack.list_employees(c)
    return render_template("acknowledgements.html", pending=pending,
                           overdue=overdue, employees=employees,
                           employee_id=employee_id)


@app.route("/acknowledge", methods=["POST"])
def acknowledge_one():
    with conn() as c:
        ok, problems = ack.acknowledge(
            c, int(request.form.get("employee_id", "0")),
            int(request.form.get("policy_id", "0")),
            int(request.form.get("version", "0")))
        if not ok:
            return "; ".join(problems), 400
    return redirect(url_for("acknowledgement_list"))


# ---------------------------------------------------------------------------
# Compliance
# ---------------------------------------------------------------------------

@app.route("/compliance")
def compliance_page():
    with conn() as c:
        frameworks = comp.all_frameworks_coverage(c)
    return render_template("compliance.html", frameworks=frameworks)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

@app.route("/exceptions", methods=["GET", "POST"])
def exception_list():
    with conn() as c:
        if request.method == "POST":
            _, problems = exc.request_exception(
                c, int(request.form.get("policy_id", "0")),
                int(request.form.get("employee_id", "0")),
                request.form.get("reason", ""),
                risk=request.form.get("risk", "low"),
                expires_at=request.form.get("expires_at") or None)
            if problems:
                return "; ".join(problems), 400
            return redirect(url_for("exception_list"))
        status = request.args.get("status") or None
        exceptions_list = exc.list_exceptions(c, status)
        policies_list = pol.list_policies(c)
        employees = ack.list_employees(c)
    return render_template("exceptions.html", exceptions=exceptions_list,
                           policies=policies_list, employees=employees,
                           status=status, statuses=exc.STATUSES)


@app.route("/exceptions/<int:exception_id>/decide", methods=["POST"])
def exception_decide(exception_id):
    with conn() as c:
        ok, problems = exc.decide_exception(
            c, exception_id, request.form.get("decision", ""),
            request.form.get("decided_by", ""))
        if not ok:
            return "; ".join(problems), 400
    return redirect(url_for("exception_list"))


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

@app.route("/reports")
def reports_page():
    with conn() as c:
        reminders = rep.reminders(c, today())
        md = rep.markdown_report(c, today())
    return render_template("reports.html", reminders=reminders, report=md)


@app.route("/reports/report.md")
def report_md():
    with conn() as c:
        return Response(rep.markdown_report(c, today()),
                        mimetype="text/markdown",
                        headers={"Content-Disposition":
                                 "attachment; filename=policy-report.md"})


@app.route("/reports/policies.csv")
def report_policies_csv():
    with conn() as c:
        return Response(rep.policies_csv(c), mimetype="text/csv",
                        headers={"Content-Disposition":
                                 "attachment; filename=policies.csv"})


@app.route("/reports/acknowledgements.csv")
def report_acks_csv():
    with conn() as c:
        return Response(rep.acknowledgements_csv(c), mimetype="text/csv",
                        headers={"Content-Disposition":
                                 "attachment; filename=acknowledgements.csv"})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=3131, debug=False)
