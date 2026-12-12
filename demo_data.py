#!/usr/bin/env python3
"""Demo data — fictional company Atlas IT Services, Agadir (DEMO).

5 policies, 8 employees, 3 frameworks (CIS IG1, Cyber Essentials,
Morocco CNDP Law 09-08) with controls, policy<->control mappings,
acknowledgement records and exception requests.
All names, emails and data are invented.
"""
import acknowledgements as ack
import compliance as comp
import exceptions as exc
import policies as pol

COMPANY = "Atlas IT Services, Agadir"

EMPLOYEES = [
    ("Yasmine El Fassi", "yasmine.demo@atlas-it.example", "IT", "IT Manager"),
    ("Omar Benali", "omar.demo@atlas-it.example", "IT", "System Administrator"),
    ("Sara Idrissi", "sara.demo@atlas-it.example", "Support", "Support Technician"),
    ("Karim Haddad", "karim.demo@atlas-it.example", "Support", "Support Technician"),
    ("Lina Mansouri", "lina.demo@atlas-it.example", "Sales", "Sales Representative"),
    ("Mehdi Tazi", "mehdi.demo@atlas-it.example", "Sales", "Account Manager"),
    ("Nadia Cherif", "nadia.demo@atlas-it.example", "Finance", "Accountant"),
    ("Rachid Alaoui", "rachid.demo@atlas-it.example", "Management", "Managing Director"),
]

POLICIES = [
    {
        "code": "POL-AUP-001",
        "title": "Acceptable Use Policy",
        "category": "acceptable-use",
        "owner": "Yasmine El Fassi",
        "effective_date": "2026-01-15",
        "review_date": "2027-01-15",
        "content": (
            "Purpose: define acceptable use of company computers, networks\n"
            "and internet access.\n\n"
            "1. Company equipment is for work purposes; limited personal use\n"
            "   is allowed if it does not affect work.\n"
            "2. Do not install software without IT approval.\n"
            "3. Do not visit illegal or malicious websites.\n"
            "4. Do not share your account or password with anyone.\n"
            "5. Report lost or stolen equipment to IT within 24 hours.\n"
            "6. Breaches may lead to disciplinary action."),
    },
    {
        "code": "POL-PWD-001",
        "title": "Password Policy",
        "category": "password",
        "owner": "Omar Benali",
        "effective_date": "2026-01-15",
        "review_date": "2026-12-20",
        "content": (
            "Purpose: keep every account protected with a strong password.\n\n"
            "1. Passwords must be at least 12 characters long.\n"
            "2. Use a mix of upper/lower case letters, digits and symbols.\n"
            "3. Never reuse a work password on a personal account.\n"
            "4. Use the company password manager; do not write passwords\n"
            "   on paper or in plain text files.\n"
            "5. Enable multi-factor authentication (MFA) everywhere it is\n"
            "   available.\n"
            "6. Change a password immediately if you suspect it leaked."),
    },
    {
        "code": "POL-RMW-001",
        "title": "Remote Work Policy",
        "category": "remote-work",
        "owner": "Yasmine El Fassi",
        "effective_date": "2026-03-01",
        "review_date": "2027-03-01",
        "content": (
            "Purpose: secure work done outside the office.\n\n"
            "1. Always connect through the company VPN.\n"
            "2. Use only company-managed devices for work data.\n"
            "3. Lock your screen when you step away.\n"
            "4. Do not use public Wi-Fi without the VPN.\n"
            "5. Keep work files in the company cloud, not on personal drives.\n"
            "6. Report any suspected incident to IT the same day."),
    },
    {
        "code": "POL-INC-001",
        "title": "Incident Response Policy",
        "category": "incident-response",
        "owner": "Omar Benali",
        "effective_date": "2026-02-01",
        "review_date": "2026-11-30",
        "content": (
            "Purpose: make sure security incidents are handled fast and\n"
            "in the right order.\n\n"
            "1. Anyone who sees a possible incident reports it to IT\n"
            "   immediately — do not try to fix it alone.\n"
            "2. IT confirms the incident and classifies it (low / medium /\n"
            "   high / critical) within 4 working hours.\n"
            "3. High and critical incidents are escalated to the Managing\n"
            "   Director the same day.\n"
            "4. Affected systems are isolated before they are cleaned.\n"
            "5. Every incident gets a written report within 5 working days.\n"
            "6. Lessons learned are added to this policy at the next review."),
    },
    {
        "code": "POL-DAT-001",
        "title": "Data Protection Policy",
        "category": "data-protection",
        "owner": "Nadia Cherif",
        "effective_date": "2026-01-15",
        "review_date": "2027-01-15",
        "content": (
            "Purpose: protect personal data in line with Morocco's Law\n"
            "09-08 (CNDP).\n\n"
            "1. Collect only the personal data you really need.\n"
            "2. Tell people why their data is collected and get consent\n"
            "   where the law requires it.\n"
            "3. Access to personal data is limited to staff who need it.\n"
            "4. Never send personal data by unencrypted email.\n"
            "5. Delete personal data when it is no longer needed.\n"
            "6. Report any personal data breach to the Data Protection\n"
            "   Officer within 24 hours."),
    },
]

FRAMEWORKS = [
    ("CIS IG1", "CIS Controls Implementation Group 1 — basic cyber hygiene"),
    ("Cyber Essentials", "UK NCSC Cyber Essentials — five technical controls"),
    ("CNDP Law 09-08", "Morocco — protection of individuals with regard to"
     " the processing of personal data"),
]

CONTROLS = [
    # (framework name, code, title)
    ("CIS IG1", "CIS 3.3", "Configure Data Access Control Lists"),
    ("CIS IG1", "CIS 4.1", "Establish and Maintain a Secure Configuration Process"),
    ("CIS IG1", "CIS 5.2", "Use Unique Passwords"),
    ("CIS IG1", "CIS 5.4", "Restrict Administrator Privileges to Dedicated Accounts"),
    ("CIS IG1", "CIS 6.1", "Establish an Access Granting Process"),
    ("CIS IG1", "CIS 6.2", "Establish an Access Revoking Process"),
    ("CIS IG1", "CIS 10.1", "Deploy and Maintain Anti-Malware Software"),
    ("CIS IG1", "CIS 17.1", "Designate Personnel to Manage Incident Handling"),
    ("CIS IG1", "CIS 17.2", "Establish and Maintain Contact Information for Reporting Incidents"),
    ("Cyber Essentials", "CE-FW", "Firewalls"),
    ("Cyber Essentials", "CE-SC", "Secure Configuration"),
    ("Cyber Essentials", "CE-UAC", "User Access Control"),
    ("Cyber Essentials", "CE-MP", "Malware Protection"),
    ("Cyber Essentials", "CE-SU", "Security Update Management"),
    ("CNDP Law 09-08", "CNDP-4", "Lawfulness and purpose limitation of processing"),
    ("CNDP Law 09-08", "CNDP-5", "Data minimisation and accuracy"),
    ("CNDP Law 09-08", "CNDP-6", "Security of personal data"),
    ("CNDP Law 09-08", "CNDP-7", "Rights of the data subject"),
    ("CNDP Law 09-08", "CNDP-8", "Breach notification to the CNDP"),
]

# policy code -> list of (framework, control code)
MAPPINGS = {
    "POL-AUP-001": [("CIS IG1", "CIS 4.1"), ("CIS IG1", "CIS 6.1"),
                    ("Cyber Essentials", "CE-UAC")],
    "POL-PWD-001": [("CIS IG1", "CIS 5.2"), ("CIS IG1", "CIS 5.4"),
                    ("Cyber Essentials", "CE-UAC"),
                    ("Cyber Essentials", "CE-SC")],
    "POL-RMW-001": [("CIS IG1", "CIS 3.3"), ("CIS IG1", "CIS 6.2"),
                    ("Cyber Essentials", "CE-FW")],
    "POL-INC-001": [("CIS IG1", "CIS 17.1"), ("CIS IG1", "CIS 17.2"),
                    ("CNDP Law 09-08", "CNDP-8")],
    "POL-DAT-001": [("CNDP Law 09-08", "CNDP-4"),
                    ("CNDP Law 09-08", "CNDP-5"),
                    ("CNDP Law 09-08", "CNDP-6"),
                    ("CNDP Law 09-08", "CNDP-7")],
}

# (employee name, policy code) pairs that have acknowledged v1
ACKNOWLEDGED = [
    ("Yasmine El Fassi", "POL-AUP-001"),
    ("Omar Benali", "POL-AUP-001"),
    ("Sara Idrissi", "POL-AUP-001"),
    ("Karim Haddad", "POL-AUP-001"),
    ("Lina Mansouri", "POL-AUP-001"),
    ("Mehdi Tazi", "POL-AUP-001"),
    ("Nadia Cherif", "POL-AUP-001"),
    ("Yasmine El Fassi", "POL-PWD-001"),
    ("Omar Benali", "POL-PWD-001"),
    ("Sara Idrissi", "POL-PWD-001"),
    ("Karim Haddad", "POL-PWD-001"),
    ("Lina Mansouri", "POL-PWD-001"),
    ("Yasmine El Fassi", "POL-RMW-001"),
    ("Omar Benali", "POL-RMW-001"),
    ("Sara Idrissi", "POL-RMW-001"),
    ("Yasmine El Fassi", "POL-INC-001"),
    ("Omar Benali", "POL-INC-001"),
    ("Yasmine El Fassi", "POL-DAT-001"),
    ("Omar Benali", "POL-DAT-001"),
    ("Nadia Cherif", "POL-DAT-001"),
]

# (employee, policy code, reason, risk, status, expires_at)
EXCEPTIONS = [
    ("Mehdi Tazi", "POL-RMW-001",
     "Works from a client site with no VPN access for 2 weeks; uses the"
     " client network with MFA instead.", "medium", "approved", "2027-01-31"),
    ("Karim Haddad", "POL-PWD-001",
     "Shared service account for the old printer cannot use MFA yet.",
     "low", "pending", None),
    ("Lina Mansouri", "POL-AUP-001",
     "Asked to install a personal design tool on the work laptop.",
     "low", "rejected", None),
]


def load_demo(conn, today="2026-12-12"):
    """Load the full demo set. Safe to call on an empty database."""
    emp_ids = {}
    for name, email, dept, role in EMPLOYEES:
        emp_id, _ = ack.add_employee(conn, name, email, dept, role,
                                     today=today)
        emp_ids[name] = emp_id

    fw_ids = {}
    for name, desc in FRAMEWORKS:
        fw_ids[name] = comp.add_framework(conn, name, desc, today=today)
    ctrl_ids = {}
    for fw_name, code, title in CONTROLS:
        ctrl_ids[(fw_name, code)] = comp.add_control(
            conn, fw_ids[fw_name], code, title)

    pol_ids = {}
    for p in POLICIES:
        pid, _ = pol.create_policy(
            conn, p["code"], p["title"], p["category"], p["owner"],
            p["content"], effective_date=p["effective_date"],
            review_date=p["review_date"], today=today)
        pol_ids[p["code"]] = pid
        # Approve v1 and assign it to all employees (due 30 days later).
        pol.approve_version(conn, pid, 1, "Rachid Alaoui", today=today)
        ack.assign_policy(conn, pid, 1, due_date="2027-01-15", today=today)
        for fw_name, code in MAPPINGS.get(p["code"], []):
            comp.map_policy_to_control(conn, pid, ctrl_ids[(fw_name, code)])

    for emp_name, code in ACKNOWLEDGED:
        ack.acknowledge(conn, emp_ids[emp_name], pol_ids[code], 1,
                        today=today)

    for emp_name, code, reason, risk, status, expires in EXCEPTIONS:
        exc_id, _ = exc.request_exception(
            conn, pol_ids[code], emp_ids[emp_name], reason, risk=risk,
            expires_at=expires, today=today)
        if status in ("approved", "rejected"):
            exc.decide_exception(conn, exc_id, status, "Yasmine El Fassi",
                                 today=today)
    return {"employees": len(emp_ids), "policies": len(pol_ids),
            "frameworks": len(fw_ids), "controls": len(ctrl_ids)}
