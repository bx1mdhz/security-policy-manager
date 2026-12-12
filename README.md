# Security Policy Manager v1

**One place for every security policy, who has read it, and what it covers.**

A governance tool for a small business: keep a library of security
policies with versioning, track which employees have acknowledged each
version, map policies to compliance controls (CIS IG1, Cyber Essentials,
Morocco CNDP Law 09-08), get review reminders, and handle exception
requests with an approval workflow. Dashboard with coverage charts,
Markdown and CSV reports.

> ⚠️ **Legal warning — read this first.**
> This is a governance tool for **your own organisation**. Only manage
> policies, employees and data that belong to your own company or that
> you have written permission to administer. Never enter real personal
> data of other people without a lawful basis. All demo data is invented
> for a fictional company and labelled DEMO. This tool contains no
> exploit code and no attack features of any kind.

## What it does

- **Policy library** — policies with code, title, category, owner,
  effective date and review date. Lifecycle:
  `draft → review → approved → retired` (illegal transitions are
  refused). Every change is a new numbered version; approving a version
  makes it current and assigns it to all active employees.
- **Employee acknowledgement tracking** — assign an approved version to
  every active employee with a due date, record acknowledgements,
  per-policy and per-employee compliance rates, overdue list.
- **Compliance mapping** — 3 frameworks with 19 controls: CIS IG1
  (9 controls), Cyber Essentials (5), Morocco CNDP Law 09-08 (5).
  Map policies to controls; a control is covered when an *approved*
  policy is mapped to it. Gaps are listed per framework.
- **Review reminders** — policies whose review date passed, reviews
  coming up in 30 days, overdue acknowledgements, exceptions expiring
  in 14 days.
- **Exception requests** — employees request an exception to a policy
  (reason + risk level + expiry); a manager approves or rejects it.
  Approved exceptions expire automatically past their expiry date.
- **Dashboard** — policy counts by status, acknowledgement rate,
  framework coverage bars, reviews due, overdue acks, expiring
  exceptions.
- **Reports** — Markdown compliance report and CSV exports of policies
  and acknowledgements, from the Reports page or the CLI.

## Demo data

The demo company is **Atlas IT Services, Agadir** (fictional):
5 policies (Acceptable Use, Password, Remote Work, Incident Response,
Data Protection), 8 demo employees, 3 frameworks with 19 controls,
40 acknowledgement records (20 acknowledged = 50%), and 3 exception
requests (1 pending, 1 approved, 1 rejected). Load it from the
Dashboard button or:

```bash
python cli.py init --demo
```

## Run it

```bash
cd security-policy-manager
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
# Open http://127.0.0.1:3131
```

Pages: **Dashboard** (stats, coverage, reminders) ·
**Policies** (filter, add, detail, versions, approve, map controls) ·
**Employees** (add, deactivate, per-employee ack rate) ·
**Acknowledgements** (pending, overdue, acknowledge) ·
**Compliance** (framework coverage + gaps) ·
**Exceptions** (request, approve/reject) ·
**Reports** (reminders, Markdown + CSV downloads).

## CLI

```bash
python cli.py init --demo
python cli.py list-policies --status approved
python cli.py add-policy POL-NEW-001 "New Policy" --owner "Boss" --content "text" --review-date 2027-06-01
python cli.py set-status POL-NEW-001 review
python cli.py approve POL-NEW-001 1 --by "Boss" --due-date 2027-01-15
python cli.py add-employee "Amina Test" amina@example.com IT --role "Technician"
python cli.py list-employees
python cli.py acknowledge amina@example.com POL-NEW-001
python cli.py pending-acks
python cli.py request-exception amina@example.com POL-NEW-001 "Temporary waiver" --risk medium --expires 2027-02-01
python cli.py list-exceptions --status pending
python cli.py decide-exception 1 approved --by "Boss"
python cli.py compliance
python cli.py map POL-NEW-001 "CIS IG1" "CIS 5.2"
python cli.py reminders
python cli.py dashboard
python cli.py report --output policy-report.md
```

## Files

| File | What it does |
|---|---|
| `app.py` | Flask web UI (dashboard, policies, employees, acknowledgements, compliance, exceptions, reports) — port 3131 |
| `cli.py` | Command-line interface |
| `db.py` | SQLite store: policies, policy_versions, employees, acknowledgements, frameworks, controls, policy_controls, exceptions (`spm.db`) |
| `policies.py` | Policy CRUD, versioning, lifecycle transitions, review dates |
| `acknowledgements.py` | Employee CRUD, assignment, acknowledgement, compliance rates |
| `compliance.py` | Frameworks, controls, policy mapping, coverage + gaps |
| `exceptions.py` | Exception requests, approval workflow, expiry |
| `reports.py` | Dashboard stats, reminders, Markdown + CSV export |
| `demo_data.py` | Demo data — Atlas IT Services, Agadir (5 policies, 8 employees, 3 frameworks, 19 controls) |
| `templates/`, `static/` | Web UI |
| `tests/test_spm.py` | Unit + CLI + Flask tests (pytest) |

## Test it

```bash
pip install -r requirements-dev.txt
pytest -q
```

## License

MIT — Mohamed Kadim, 2026. Governance use for your own organisation only.

---

![Signature — KADIM Mohamed](static/signature.svg)

**BY: KADIM Mohamed**
