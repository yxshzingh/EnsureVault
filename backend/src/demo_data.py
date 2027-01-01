"""Made-up people, policies and claims for the demo. Dates are relative to today so it never goes stale."""

import hashlib
from datetime import date, timedelta
from typing import Any

from src.security import hash_password

DEMO_PASSWORD = "EnsureVault-Demo"


def make_pdf(lines: list[str]) -> bytes:
    """A minimal one-page PDF with real, selectable text (ASCII only)."""
    escaped = [line.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)") for line in lines]
    body = "BT /F1 13 Tf 60 780 Td 22 TL " + " ".join(f"({line}) Tj T*" for line in escaped) + " ET"
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
        "/Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(body)} >>\nstream\n{body}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = "%PDF-1.4\n", []
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{obj}\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    out += "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    return out.encode("ascii")


def load_demo_data(cursor: Any) -> None:
    today = date.today()

    def ago(days: int) -> date:
        return today - timedelta(days=days)

    def insert(table: str, **values: Any) -> int:
        columns = ", ".join(values)
        cursor.execute(
            f"INSERT INTO {table} ({columns}) VALUES ({', '.join(['%s'] * len(values))})",
            tuple(values.values()),
        )
        return cursor.lastrowid

    password_hash = hash_password(DEMO_PASSWORD)

    def login(email: str, role: str, name: str, **link: int) -> int:
        return insert(
            "app_user",
            email=email,
            password_hash=password_hash,
            role=role,
            display_name=name,
            **link,
        )

    def file(name: str, lines: list[str]) -> int:
        content = make_pdf(lines)
        return insert(
            "stored_file",
            original_name=name,
            mime_type="application/pdf",
            size_bytes=len(content),
            sha256=hashlib.sha256(content).hexdigest(),
            content=content,
        )

    # Staff
    login("admin@ensurevault.com", "admin", "Admin")
    neha = insert(
        "claims_manager",
        name="Neha Kulkarni",
        region="Maharashtra",
        specialization="Health and car",
    )
    manager = login("manager@ensurevault.com", "claims_manager", "Neha Kulkarni", manager_id=neha)
    rajesh = insert("agent", name="Rajesh Sharma", commission_rate=8.50, region="Maharashtra")
    priya = insert("agent", name="Priya Menon", commission_rate=7.25, region="Karnataka")
    login("rajesh.sharma@ensurevault.com", "agent", "Rajesh Sharma", agent_id=rajesh)
    login("priya.menon@ensurevault.com", "agent", "Priya Menon", agent_id=priya)

    # Plans
    health = insert("policy_type", type_name="Health", base_premium=5000, max_coverage=500000)
    car = insert("policy_type", type_name="Car", base_premium=3500, max_coverage=300000)
    home = insert("policy_type", type_name="Home", base_premium=8000, max_coverage=1000000)

    # Customers
    def customer(name: str, email: str, kyc: str, agent_id: int) -> int:
        customer_id = insert(
            "customer", full_name=name, email=email, kyc_status=kyc, agent_id=agent_id
        )
        login(email, "customer", name, customer_id=customer_id)
        return customer_id

    amit = customer("Amit Patel", "amit.patel@email.com", "Verified", rajesh)
    sneha = customer("Sneha Iyer", "sneha.iyer@email.com", "Verified", rajesh)
    rohan = customer("Rohan Deshmukh", "rohan.deshmukh@email.com", "Verified", priya)
    kavya = customer("Kavya Nair", "kavya.nair@email.com", "Pending", rajesh)
    vikram = customer("Vikram Joshi", "vikram.joshi@email.com", "Verified", priya)
    insert(
        "kyc_submission",
        customer_id=kavya,
        id_type="PAN",
        file_id=file(
            "kavya_pan.pdf",
            ["SAMPLE IDENTITY DOCUMENT (DEMO)", "Name: Kavya Nair", "PAN: ABCDE1234F"],
        ),
    )

    # Policies, with the premiums paid so far
    def policy(
        customer_id: int,
        type_id: int,
        agent_id: int,
        start: date,
        years: int,
        premium: int,
        paid: int,
    ) -> int:
        cursor.execute("SELECT DATE_ADD(%s, INTERVAL %s YEAR)", (start, years))
        policy_id = insert(
            "policy",
            customer_id=customer_id,
            type_id=type_id,
            agent_id=agent_id,
            start_date=start,
            end_date=cursor.fetchone()[0],
            status="Active" if paid else "Pending",
            premium_amount=premium,
            created_at=start - timedelta(days=5),
        )
        for year in range(paid):
            insert(
                "payment",
                policy_id=policy_id,
                kind="Premium",
                amount=premium,
                payment_date=start + timedelta(days=365 * year),
                payment_mode="Credit Card",
                status="Success",
                card_last4="4242",
            )
        return policy_id

    amit_health = policy(amit, health, rajesh, ago(350), 2, 5000, 1)
    amit_car = policy(amit, car, rajesh, ago(200), 1, 4200, 1)
    policy(amit, home, rajesh, today + timedelta(days=3), 1, 8280, 0)
    sneha_health = policy(sneha, health, rajesh, ago(240), 1, 5000, 1)
    policy(sneha, home, rajesh, ago(500), 1, 7200, 1)
    rohan_car = policy(rohan, car, priya, ago(270), 1, 4200, 1)
    vikram_health = policy(vikram, health, priya, ago(30), 1, 5000, 1)

    def nominee(policy_id: int, name: str, relation: str, share: int) -> None:
        insert(
            "nominee",
            policy_id=policy_id,
            nominee_name=name,
            relation=relation,
            share_percent=share,
        )

    nominee(amit_health, "Meera Patel", "Spouse", 60)
    nominee(amit_health, "Arjun Patel", "Son", 40)
    nominee(sneha_health, "Ravi Iyer", "Father", 100)
    nominee(rohan_car, "Anita Deshmukh", "Mother", 100)

    # Claims
    def claim(
        policy_id: int,
        incident: date,
        filed: date,
        amount: int,
        text: str,
        docs: list,
        **decision: Any,
    ) -> int:
        claim_id = insert(
            "claim",
            policy_id=policy_id,
            incident_date=incident,
            claim_amount=amount,
            description=text,
            created_at=filed,
            **decision,
        )
        for doc_type, name, lines in docs:
            insert("document", claim_id=claim_id, doc_type=doc_type, file_id=file(name, lines))
        return claim_id

    def bill(hospital: str, patient: str, day: date, total: str) -> list[str]:
        return [
            hospital,
            "FINAL BILL (DEMO)",
            f"Patient: {patient}",
            f"Date: {day:%d/%m/%Y}",
            f"Total: Rs. {total}",
        ]

    amit_bill = bill("City Care Hospital, Pune", "Amit Patel", ago(150), "25,000.00")
    paid_claim = claim(
        amit_health,
        ago(152),
        ago(145),
        25000,
        "Admitted for two nights with dengue fever.",
        [("Medical Bill", "hospital_bill.pdf", amit_bill)],
        status="Approved",
        decided_by=manager,
        decided_at=ago(143),
    )
    insert(
        "payment",
        policy_id=amit_health,
        claim_id=paid_claim,
        kind="Payout",
        amount=25000,
        payment_date=ago(143),
        payment_mode="Net Banking",
        status="Success",
    )
    cursor.execute("UPDATE company_reserve SET balance = balance - 25000 WHERE id = 1")
    claim(
        rohan_car,
        ago(120),
        ago(118),
        80000,
        "Front bumper and bonnet damaged in a parking accident.",
        [("Incident Photo", "note.pdf", ["Photos to follow"])],
        status="Rejected",
        rejection_reason="No repair estimate or police report was provided.",
        decided_by=manager,
        decided_at=ago(110),
    )
    # Three open claims that show what the review does: fine, needs a check, and high risk.
    claim(
        amit_car,
        ago(9),
        ago(6),
        42500,
        "Rear-ended at a signal on FC Road. The boot and tail lights need replacing.",
        [
            (
                "Repair Estimate",
                "repair_estimate.pdf",
                [
                    "Sharma Motors, Pune",
                    "REPAIR ESTIMATE (DEMO)",
                    "Customer: Amit Patel",
                    f"Date: {ago(7):%d/%m/%Y}",
                    "Boot lid and tail lights",
                    "Total: Rs. 42,500.00",
                ],
            )
        ],
    )
    claim(
        sneha_health,
        ago(20),
        ago(4),
        95000,
        "Treatment for a fractured wrist after a fall at home.",
        [
            (
                "Medical Bill",
                "clinic_bill.pdf",
                bill("Lotus Clinic, Mumbai", "Sneha Iyer", ago(19), "35,000.00"),
            )
        ],
    )
    claim(
        vikram_health,
        ago(18),
        ago(2),
        25000,
        "Hospital stay for dengue fever.",
        [("Medical Bill", "bill_scan.pdf", amit_bill)],
    )
