#!/usr/bin/env python3
"""Tests for the Security Policy Manager (pytest)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

import acknowledgements as ack
import cli as cli_mod
import compliance as comp
import db as dbmod
import demo_data
import exceptions as exc
import policies as pol
import reports as rep


@pytest.fixture()
def conn(tmp_path):
    c = dbmod.get_db(tmp_path / "test.db")
    yield c
    c.close()


@pytest.fixture()
def demo_conn(tmp_path):
    c = dbmod.get_db(tmp_path / "demo.db")
    demo_data.load_demo(c)
    yield c
    c.close()


def _policy(conn, code="POL-TST-001", **kw):
    args = dict(title="Test Policy", category="other", owner="Boss",
                content="Do the thing.")
    args.update(kw)
    pid, problems = pol.create_policy(conn, code, **args)
    assert not problems, problems
    return pid


def _employee(conn, name="Test Person", email="test@example.com"):
    emp_id, problems = ack.add_employee(conn, name, email, "IT", "Tester")
    assert not problems, problems
    return emp_id


# ---------------------------------------------------------------------------
# Policy validation & creation
# ---------------------------------------------------------------------------

def test_validate_policy_ok():
    assert pol.validate_policy("POL-A-1", "Title", "password", "Boss") == []


def test_validate_policy_bad():
    assert pol.validate_policy("", "T", "password", "B")
    assert pol.validate_policy("POL A", "T", "password", "B")
    assert pol.validate_policy("POL-1", "", "password", "B")
    assert pol.validate_policy("POL-1", "T", "nope", "B")
    assert pol.validate_policy("POL-1", "T", "password", "")


def test_create_policy_starts_draft_v1(conn):
    pid = _policy(conn)
    p = pol.get_policy(conn, pid)
    assert p["status"] == "draft"
    assert p["current_version"] == 1
    versions = pol.get_versions(conn, pid)
    assert len(versions) == 1
    assert versions[0]["version"] == 1
    assert versions[0]["content"] == "Do the thing."


def test_create_policy_requires_content(conn):
    pid, problems = pol.create_policy(conn, "POL-X-1", "T", "other",
                                      "B", "   ")
    assert pid is None and problems


def test_list_policies_filters(conn):
    _policy(conn, "POL-A-1")
    _policy(conn, "POL-B-1", category="password")
    assert len(pol.list_policies(conn)) == 2
    assert len(pol.list_policies(conn, category="password")) == 1
    assert pol.list_policies(conn, status="approved") == []


def test_get_policy_by_code(conn):
    _policy(conn, "POL-A-1")
    assert pol.get_policy_by_code(conn, "POL-A-1")["title"] == "Test Policy"
    assert pol.get_policy_by_code(conn, "POL-NOPE") is None


# ---------------------------------------------------------------------------
# Lifecycle & versioning
# ---------------------------------------------------------------------------

def test_lifecycle_happy_path(conn):
    pid = _policy(conn)
    ok, _ = pol.change_status(conn, pid, "review")
    assert ok
    ok, _ = pol.change_status(conn, pid, "approved")
    assert ok
    assert pol.get_policy(conn, pid)["status"] == "approved"


def test_lifecycle_illegal_transition(conn):
    pid = _policy(conn)
    ok, problems = pol.change_status(conn, pid, "approved")
    assert not ok and problems  # draft -> approved is not allowed


def test_lifecycle_retire_and_revive(conn):
    pid = _policy(conn)
    assert pol.change_status(conn, pid, "retired")[0]
    assert pol.change_status(conn, pid, "draft")[0]
    assert pol.get_policy(conn, pid)["status"] == "draft"


def test_new_version_resets_to_draft(conn):
    pid = _policy(conn)
    pol.change_status(conn, pid, "review")
    pol.change_status(conn, pid, "approved")
    version, problems = pol.new_version(conn, pid, "Updated text.")
    assert version == 2 and not problems
    p = pol.get_policy(conn, pid)
    assert p["current_version"] == 2
    assert p["status"] == "draft"
    assert pol.get_version(conn, pid, 2)["content"] == "Updated text."


def test_approve_version(conn):
    pid = _policy(conn)
    pol.new_version(conn, pid, "Second version.")
    ok, problems = pol.approve_version(conn, pid, 2, "Boss")
    assert ok, problems
    p = pol.get_policy(conn, pid)
    assert p["status"] == "approved" and p["current_version"] == 2
    assert pol.get_version(conn, pid, 2)["approved_by"] == "Boss"


def test_approve_version_twice_fails(conn):
    pid = _policy(conn)
    assert pol.approve_version(conn, pid, 1, "Boss")[0]
    ok, problems = pol.approve_version(conn, pid, 1, "Boss")
    assert not ok and problems


def test_approve_version_needs_approver(conn):
    pid = _policy(conn)
    ok, problems = pol.approve_version(conn, pid, 1, "  ")
    assert not ok and problems


def test_delete_policy_cleans_up(conn):
    pid = _policy(conn)
    emp = _employee(conn)
    ack.assign_policy(conn, pid, 1)
    assert pol.delete_policy(conn, pid)
    assert pol.get_policy(conn, pid) is None
    assert pol.get_versions(conn, pid) == []
    assert ack.pending_acknowledgements(conn) == []


def test_due_and_expiring_reviews(conn):
    _policy(conn, "POL-DUE-1", review_date="2026-12-01")
    _policy(conn, "POL-SOON-1", review_date="2026-12-20")
    _policy(conn, "POL-LATE-1", review_date="2027-06-01")
    for code in ("POL-DUE-1", "POL-SOON-1", "POL-LATE-1"):
        p = pol.get_policy_by_code(conn, code)
        pol.change_status(conn, p["id"], "review")
        pol.change_status(conn, p["id"], "approved")
    due = pol.policies_due_for_review(conn, today="2026-12-12")
    assert [p["code"] for p in due] == ["POL-DUE-1"]
    soon = pol.policies_expiring_soon(conn, days=30, today="2026-12-12")
    assert [p["code"] for p in soon] == ["POL-SOON-1"]


# ---------------------------------------------------------------------------
# Employees & acknowledgements
# ---------------------------------------------------------------------------

def test_employee_validation():
    assert ack.validate_employee("A", "a@b.com", "IT") == []
    assert ack.validate_employee("", "a@b.com", "IT")
    assert ack.validate_employee("A", "not-an-email", "IT")
    assert ack.validate_employee("A", "a@b.com", "")


def test_assign_and_acknowledge(conn):
    pid = _policy(conn)
    emp = _employee(conn)
    assert ack.assign_policy(conn, pid, 1, due_date="2027-01-15") == 1
    assert ack.assign_policy(conn, pid, 1) == 0  # no duplicates
    done, total, pct = ack.acknowledgement_rate(conn, pid, 1)
    assert (done, total, pct) == (0, 1, 0.0)
    ok, problems = ack.acknowledge(conn, emp, pid, 1, today="2026-12-12")
    assert ok, problems
    done, total, pct = ack.acknowledgement_rate(conn, pid, 1)
    assert (done, total, pct) == (1, 1, 100.0)


def test_acknowledge_twice_fails(conn):
    pid = _policy(conn)
    emp = _employee(conn)
    ack.assign_policy(conn, pid, 1)
    assert ack.acknowledge(conn, emp, pid, 1)[0]
    ok, problems = ack.acknowledge(conn, emp, pid, 1)
    assert not ok and problems


def test_acknowledge_without_assignment_fails(conn):
    pid = _policy(conn)
    emp = _employee(conn)
    ok, problems = ack.acknowledge(conn, emp, pid, 1)
    assert not ok and problems


def test_overdue_acknowledgements(conn):
    pid = _policy(conn)
    _employee(conn)
    ack.assign_policy(conn, pid, 1, due_date="2026-12-01")
    overdue = ack.overdue_acknowledgements(conn, today="2026-12-12")
    assert len(overdue) == 1
    assert overdue[0]["employee_name"] == "Test Person"
    assert ack.overdue_acknowledgements(conn, today="2026-11-01") == []


def test_employee_compliance(conn):
    pid1 = _policy(conn, "POL-A-1")
    pid2 = _policy(conn, "POL-B-1")
    emp = _employee(conn)
    ack.assign_policy(conn, pid1, 1)
    ack.assign_policy(conn, pid2, 1)
    ack.acknowledge(conn, emp, pid1, 1)
    assert ack.employee_compliance(conn, emp) == (1, 2, 50.0)


def test_deactivate_employee(conn):
    emp = _employee(conn)
    ack.deactivate_employee(conn, emp)
    assert ack.list_employees(conn) == []
    assert len(ack.list_employees(conn, active_only=False)) == 1


# ---------------------------------------------------------------------------
# Compliance mapping
# ---------------------------------------------------------------------------

def test_framework_coverage(conn):
    fw = comp.add_framework(conn, "Test FW")
    c1 = comp.add_control(conn, fw, "T-1", "Control one")
    c2 = comp.add_control(conn, fw, "T-2", "Control two")
    assert comp.framework_coverage(conn, fw) == (0, 2, 0.0)
    pid = _policy(conn)
    comp.map_policy_to_control(conn, pid, c1)
    assert comp.framework_coverage(conn, fw) == (0, 2, 0.0)  # draft: no cover
    pol.approve_version(conn, pid, 1, "Boss")
    assert comp.framework_coverage(conn, fw) == (1, 2, 50.0)
    assert [g["code"] for g in comp.uncovered_controls(conn, fw)] == ["T-2"]


def test_map_unmap_idempotent(conn):
    fw = comp.add_framework(conn, "Test FW")
    c1 = comp.add_control(conn, fw, "T-1", "Control one")
    pid = _policy(conn)
    assert comp.map_policy_to_control(conn, pid, c1)
    assert not comp.map_policy_to_control(conn, pid, c1)
    assert len(comp.controls_for_policy(conn, pid)) == 1
    assert comp.unmap_policy_from_control(conn, pid, c1)
    assert comp.controls_for_policy(conn, pid) == []


def test_policies_for_control(conn):
    fw = comp.add_framework(conn, "Test FW")
    c1 = comp.add_control(conn, fw, "T-1", "Control one")
    pid = _policy(conn)
    comp.map_policy_to_control(conn, pid, c1)
    assert [p["code"] for p in comp.policies_for_control(conn, c1)] == [
        "POL-TST-001"]


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

def test_exception_workflow(conn):
    pid = _policy(conn)
    emp = _employee(conn)
    exc_id, problems = exc.request_exception(
        conn, pid, emp, "Need a temporary waiver.", risk="medium")
    assert exc_id and not problems
    assert exc.get_exception(conn, exc_id)["status"] == "pending"
    ok, problems = exc.decide_exception(conn, exc_id, "approved", "Boss")
    assert ok, problems
    assert exc.get_exception(conn, exc_id)["status"] == "approved"


def test_exception_validation(conn):
    pid = _policy(conn)
    emp = _employee(conn)
    exc_id, problems = exc.request_exception(conn, pid, emp, "  ")
    assert exc_id is None and problems
    exc_id, problems = exc.request_exception(conn, pid, emp, "x", risk="huge")
    assert exc_id is None and problems


def test_exception_decide_twice_fails(conn):
    pid = _policy(conn)
    emp = _employee(conn)
    exc_id, _ = exc.request_exception(conn, pid, emp, "reason")
    assert exc.decide_exception(conn, exc_id, "rejected", "Boss")[0]
    ok, problems = exc.decide_exception(conn, exc_id, "approved", "Boss")
    assert not ok and problems


def test_exception_bad_decision(conn):
    pid = _policy(conn)
    emp = _employee(conn)
    exc_id, _ = exc.request_exception(conn, pid, emp, "reason")
    ok, problems = exc.decide_exception(conn, exc_id, "maybe", "Boss")
    assert not ok and problems


def test_exception_expiry(conn):
    pid = _policy(conn)
    emp = _employee(conn)
    exc_id, _ = exc.request_exception(
        conn, pid, emp, "reason", expires_at="2026-12-01")
    exc.decide_exception(conn, exc_id, "approved", "Boss")
    assert exc.expire_old_exceptions(conn, today="2026-12-12") == 1
    assert exc.get_exception(conn, exc_id)["status"] == "expired"
    assert exc.list_exceptions(conn, "expired")


def test_exceptions_expiring_soon(conn):
    pid = _policy(conn)
    emp = _employee(conn)
    exc_id, _ = exc.request_exception(
        conn, pid, emp, "reason", expires_at="2026-12-20")
    exc.decide_exception(conn, exc_id, "approved", "Boss")
    soon = exc.exceptions_expiring_soon(conn, days=14, today="2026-12-12")
    assert len(soon) == 1
    assert exc.exceptions_expiring_soon(conn, days=3, today="2026-12-12") == []


# ---------------------------------------------------------------------------
# Reports & dashboard
# ---------------------------------------------------------------------------

def test_dashboard_stats_demo(demo_conn):
    stats = rep.dashboard_stats(demo_conn, today="2026-12-12")
    assert stats["total_policies"] == 5
    assert stats["by_status"] == {"approved": 5}
    assert stats["total_employees"] == 8
    assert stats["ack_total"] == 40
    assert stats["ack_done"] == 20
    assert stats["ack_percent"] == 50.0
    assert stats["pending_exceptions"] == 1
    assert stats["approved_exceptions"] == 1
    assert [p["code"] for p in stats["due_reviews"]] == ["POL-INC-001"]
    assert [p["code"] for p in stats["expiring_reviews"]] == ["POL-PWD-001"]


def test_reminders_demo(demo_conn):
    lines = rep.reminders(demo_conn, today="2026-12-12")
    assert any("REVIEW DUE: POL-INC-001" in l for l in lines)
    assert any("REVIEW SOON: POL-PWD-001" in l for l in lines)


def test_markdown_report_demo(demo_conn):
    md = rep.markdown_report(demo_conn, today="2026-12-12")
    assert "# Security Policy Compliance Report" in md
    assert "POL-AUP-001" in md and "POL-DAT-001" in md
    assert "CIS IG1" in md and "CNDP Law 09-08" in md
    assert "Cyber Essentials" in md


def test_csv_reports_demo(demo_conn):
    csv_text = rep.policies_csv(demo_conn)
    assert csv_text.startswith("code,title,category,status,version")
    assert "POL-PWD-001" in csv_text
    acks = rep.acknowledgements_csv(demo_conn)
    assert acks.startswith("employee,email,policy,version,status")
    assert acks.count("\n") == 41  # header + 40 acknowledgement rows


def test_dashboard_stats_empty(conn):
    stats = rep.dashboard_stats(conn)
    assert stats["total_policies"] == 0
    assert stats["ack_percent"] == 0.0
    assert rep.reminders(conn) == []


# ---------------------------------------------------------------------------
# Demo data
# ---------------------------------------------------------------------------

def test_demo_data_counts(demo_conn):
    assert len(pol.list_policies(demo_conn)) == 5
    assert len(ack.list_employees(demo_conn)) == 8
    assert len(comp.list_frameworks(demo_conn)) == 3
    assert len(comp.list_controls(demo_conn)) == 19
    assert len(exc.list_exceptions(demo_conn)) == 3


def test_demo_ack_rates(demo_conn):
    p = pol.get_policy_by_code(demo_conn, "POL-AUP-001")
    assert ack.acknowledgement_rate(demo_conn, p["id"], 1) == (7, 8, 87.5)
    p = pol.get_policy_by_code(demo_conn, "POL-INC-001")
    assert ack.acknowledgement_rate(demo_conn, p["id"], 1) == (2, 8, 25.0)


def test_demo_framework_coverage(demo_conn):
    for fw in comp.all_frameworks_coverage(demo_conn):
        name = fw["framework"]["name"]
        if name == "CIS IG1":
            assert (fw["covered"], fw["total"]) == (8, 9)
            assert [g["code"] for g in fw["gaps"]] == ["CIS 10.1"]
        elif name == "Cyber Essentials":
            assert (fw["covered"], fw["total"]) == (3, 5)
        elif name == "CNDP Law 09-08":
            assert (fw["covered"], fw["total"]) == (5, 5)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def test_cli_dashboard_and_report(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    dbmod.DB_PATH = tmp_path / "spm.db"
    cli_mod.main(["init", "--demo"])
    out = capsys.readouterr().out
    assert "Demo data loaded" in out
    cli_mod.main(["dashboard"])
    out = capsys.readouterr().out
    assert "Policies: 5" in out
    cli_mod.main(["compliance"])
    out = capsys.readouterr().out
    assert "CIS IG1: 8/9" in out
    cli_mod.main(["report"])
    out = capsys.readouterr().out
    assert "Wrote policy-report.md" in out
    assert (tmp_path / "policy-report.md").read_text().startswith(
        "# Security Policy Compliance Report")
    cli_mod.main(["reminders"])
    out = capsys.readouterr().out
    assert "POL-INC-001" in out


def test_cli_acknowledge_flow(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    dbmod.DB_PATH = tmp_path / "spm2.db"
    cli_mod.main(["init"])
    cli_mod.main(["add-employee", "Amina Test", "amina@example.com", "IT"])
    cli_mod.main(["add-policy", "POL-CLI-1", "CLI Policy", "--owner", "Boss",
                  "--content", "text"])
    cli_mod.main(["approve", "POL-CLI-1", "1", "--by", "Boss"])
    cli_mod.main(["acknowledge", "amina@example.com", "POL-CLI-1"])
    out = capsys.readouterr().out
    assert "acknowledged POL-CLI-1 v1" in out
    cli_mod.main(["pending-acks"])
    out = capsys.readouterr().out
    assert "No pending acknowledgements." in out


# ---------------------------------------------------------------------------
# Flask UI
# ---------------------------------------------------------------------------

@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    dbmod.DB_PATH = tmp_path / "web.db"
    import app as app_mod
    app_mod.app.config["TESTING"] = True
    with app_mod.app.test_client() as c:
        yield c


def test_web_dashboard_empty(client):
    r = client.get("/")
    assert r.status_code == 200
    assert b"Security Policy Manager" in r.data
    assert b"Load demo data" in r.data


def test_web_demo_and_pages(client):
    assert client.post("/demo").status_code == 302
    r = client.get("/")
    assert b"POL-INC-001" in r.data  # review due on dashboard
    r = client.get("/policies")
    assert r.status_code == 200 and b"POL-PWD-001" in r.data
    r = client.get("/policies?status=approved")
    assert b"POL-AUP-001" in r.data
    r = client.get("/employees")
    assert b"Yasmine El Fassi" in r.data
    r = client.get("/acknowledgements")
    assert r.status_code == 200
    r = client.get("/compliance")
    assert b"CIS IG1" in r.data and b"Cyber Essentials" in r.data
    r = client.get("/exceptions")
    assert b"Mehdi Tazi" in r.data
    r = client.get("/reports")
    assert b"Security Policy Compliance Report" in r.data


def test_web_policy_detail_and_acknowledge(client):
    client.post("/demo")
    r = client.get("/policies/1")
    assert r.status_code == 200
    assert b"Acceptable Use Policy" in r.data
    r = client.get("/policies/999")
    assert r.status_code == 404
    # Acknowledge a pending record (employee 4 = Karim, POL-RMW-001 v1).
    r = client.post("/acknowledge",
                    data={"employee_id": 4, "policy_id": 3, "version": 1})
    assert r.status_code == 302
    r = client.post("/acknowledge",
                    data={"employee_id": 4, "policy_id": 3, "version": 1})
    assert r.status_code == 400  # already acknowledged


def test_web_add_policy_and_exception_flow(client):
    r = client.post("/policies/add", data={
        "code": "POL-WEB-1", "title": "Web Policy", "category": "other",
        "owner": "Boss", "content": "Web text."})
    assert r.status_code == 302
    r = client.get("/policies")
    assert b"POL-WEB-1" in r.data
    r = client.post("/policies/add", data={
        "code": "POL-WEB-1", "title": "Dup", "category": "other",
        "owner": "Boss", "content": "x"})
    assert r.status_code == 400
    client.post("/demo")
    r = client.post("/exceptions", data={
        "policy_id": 1, "employee_id": 1, "reason": "test waiver",
        "risk": "low"})
    assert r.status_code == 302
    r = client.post("/exceptions/4/decide", data={
        "decision": "approved", "decided_by": "Boss"})
    assert r.status_code == 302
    r = client.get("/reports/report.md")
    assert r.status_code == 200
    assert b"POL-AUP-001" in r.data
    r = client.get("/reports/policies.csv")
    assert r.status_code == 200 and b"POL-AUP-001" in r.data
    r = client.get("/reports/acknowledgements.csv")
    assert r.status_code == 200 and b"yasmine.demo" in r.data
