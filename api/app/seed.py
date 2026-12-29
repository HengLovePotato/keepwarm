"""Demo data: a small signage-and-print shop in Kuala Lumpur with four people selling.

    python -m app.seed --reset                 # wipe everything and load the demo
    python -m app.seed --reset --now 2026-12-30T09:00:00+08:00

Dates are relative to "now", so the demo always has deals due today, overdue next steps, stale
deals and a few months of won and lost history. All addresses use the reserved ``.example``
domain.
"""

import argparse
import random
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.clock import clock_from_setting
from app.config import get_settings
from app.db import make_engine, make_sessionmaker
from app.models import (
    Activity,
    Company,
    Contact,
    Deal,
    DealEvent,
    Invite,
    Stage,
    Task,
    User,
    Workspace,
)
from app.security import hash_password, hash_token

DEMO_PASSWORD = "keepwarm-demo"
TZ = "Asia/Kuala_Lumpur"

TEAM = [
    # name, email, role, in lead rotation
    ("Aisha Rahman", "aisha@brightline.example", "owner", False),
    ("Daniel Tan", "daniel@brightline.example", "admin", True),
    ("Mei Ling Wong", "mei@brightline.example", "member", True),
    ("Raj Kumar", "raj@brightline.example", "member", True),
]

STAGES = [("Lead", 10, 14), ("Qualified", 25, 10), ("Proposal", 50, 7), ("Negotiation", 75, 5)]

COMPANIES = [
    ("Kopi Kita Cafe", "kopikita.example", "+60 3-2141 8800"),
    ("Sunway Dental Group", "sunwaydental.example", "+60 3-5639 1200"),
    ("Petaling Hardware", "petalinghw.example", "+60 3-7781 4455"),
    ("Lumina Yoga Studio", "luminayoga.example", None),
    ("Bangsar Bakehouse", "bangsarbake.example", "+60 3-2282 9910"),
    ("Mutiara Property", "mutiaraprop.example", "+60 3-2092 7000"),
    ("Greenfield International School", "greenfield.example", "+60 3-6201 3300"),
    ("Tropika Juice Bar", "tropika.example", None),
    ("Klang Valley Motors", "kvmotors.example", "+60 3-3343 2211"),
    ("Seri Wellness Spa", "seriwellness.example", "+60 3-2161 5050"),
    ("Atlas Logistics", "atlaslogistics.example", "+60 3-5121 6000"),
    ("Pixel & Pine Studio", "pixelpine.example", None),
    ("Harbour Seafood Restaurant", "harbourseafood.example", "+60 3-4252 8888"),
    ("Cendana Clinic", "cendana.example", "+60 3-7955 4100"),
]

CONTACTS = [
    # company index, first, last, title, phone
    (0, "Farid", "Ismail", "Owner", "+60 12-345 6789"),
    (1, "Dr. Priya", "Nair", "Practice Manager", "+60 17-220 4411"),
    (1, "Kevin", "Lim", "Marketing Lead", None),
    (2, "Ah Seng", "Tan", "Director", "+60 16-778 1200"),
    (3, "Sofia", "Hernandez", "Founder", "+60 11-2345 0099"),
    (4, "Nurul", "Huda", "Co-owner", "+60 13-889 2201"),
    (5, "Jason", "Yap", "Leasing Manager", "+60 12-900 3141"),
    (5, "Amelia", "Chong", "Marketing Executive", None),
    (6, "Margaret", "Ong", "Bursar", "+60 3-6201 3301"),
    (7, "Hafiz", "Rahim", "Owner", "+60 19-321 7788"),
    (8, "Vincent", "Lau", "Sales Manager", "+60 12-555 0102"),
    (9, "Aina", "Zulkifli", "Spa Director", "+60 17-660 8800"),
    (10, "Gopal", "Krishnan", "Operations Head", "+60 12-707 3000"),
    (11, "Hannah", "Teoh", "Creative Director", None),
    (12, "Wei Jie", "Chan", "General Manager", "+60 16-414 9090"),
    (13, "Dr. Sarah", "Abdullah", "Clinic Owner", "+60 12-818 4545"),
    (None, "Marcus", "Lee", "Freelance Event Planner", "+60 11-1010 2020"),
]


@dataclass
class DealSpec:
    title: str
    contact: int  # index into CONTACTS
    value: int  # ringgit
    stage: int  # index into STAGES
    owner: int  # index into TEAM
    age_days: int  # created this many days ago
    in_stage_days: int
    idle_days: int  # days since the last activity
    close_in_days: int | None  # expected close date relative to today
    next_step: tuple[str, int] | None  # title, due in days (negative = overdue)
    source: str = "manual"
    status: str = "open"
    closed_days_ago: int = 0
    lost_reason: str | None = None


DEALS = [
    DealSpec(
        "Shopfront lightbox and menu boards",
        0,
        8_400,
        2,
        2,
        21,
        4,
        1,
        14,
        ("Send revised proposal with LED option", 0),
    ),
    DealSpec(
        "Clinic wayfinding signage (3 branches)",
        1,
        46_500,
        3,
        1,
        40,
        6,
        6,
        10,
        ("Call Dr. Priya about the install schedule", -2),
    ),
    DealSpec("Quarterly promo posters", 2, 3_600, 1, 1, 12, 5, 3, 30, ("Send print samples", 2)),
    DealSpec("Warehouse safety signage", 3, 12_800, 1, 3, 30, 12, 12, 20, None),
    DealSpec(
        "Studio window vinyl",
        4,
        2_900,
        0,
        2,
        3,
        3,
        3,
        None,
        ("Reply to Sofia's web enquiry", 0),
        source="web_form",
    ),
    DealSpec(
        "Bakery rebrand: signage and packaging",
        5,
        18_200,
        2,
        2,
        26,
        9,
        9,
        7,
        ("Book a tasting-room walkthrough", 1),
    ),
    DealSpec(
        "Show unit hoardings (Mont Kiara)",
        6,
        64_000,
        3,
        1,
        55,
        3,
        2,
        21,
        ("Confirm hoarding dimensions with site team", 3),
    ),
    DealSpec(
        "Property launch event backdrops",
        7,
        9_500,
        0,
        3,
        5,
        5,
        5,
        45,
        ("Qualify budget and launch date", 1),
        source="referral",
    ),
    DealSpec(
        "Sports day banners and bunting",
        8,
        6_300,
        1,
        2,
        18,
        15,
        15,
        12,
        ("Chase the bursar for the PO", -5),
    ),
    DealSpec("Juice bar menu boards", 9, 4_200, 0, 3, 9, 9, 16, None, None, source="web_form"),
    DealSpec(
        "Showroom fleet graphics",
        10,
        28_000,
        2,
        3,
        33,
        10,
        10,
        -3,
        ("Revise fleet graphics quote", -1),
    ),
    DealSpec(
        "Spa reception feature wall",
        11,
        15_600,
        1,
        1,
        14,
        4,
        2,
        25,
        ("Site visit to measure reception wall", 4),
        source="event",
    ),
    DealSpec(
        "Depot signage refresh",
        12,
        22_000,
        0,
        1,
        2,
        2,
        2,
        60,
        ("Intro call with Gopal", 2),
        source="outbound",
    ),
    DealSpec(
        "Wedding fair stand graphics",
        16,
        3_200,
        0,
        2,
        7,
        7,
        7,
        20,
        ("Send stand mock-ups", 3),
        source="web_form",
    ),
    # closed history
    DealSpec(
        "Cafe opening banners",
        0,
        2_400,
        3,
        2,
        80,
        0,
        0,
        None,
        None,
        status="won",
        closed_days_ago=60,
    ),
    DealSpec(
        "Dental brochure reprint",
        1,
        5_800,
        2,
        1,
        70,
        0,
        0,
        None,
        None,
        status="won",
        closed_days_ago=41,
    ),
    DealSpec(
        "Hardware store pylon sign",
        3,
        31_000,
        3,
        3,
        95,
        0,
        0,
        None,
        None,
        status="won",
        closed_days_ago=33,
    ),
    DealSpec(
        "Seafood restaurant LED sign",
        14,
        19_800,
        3,
        1,
        50,
        0,
        0,
        None,
        None,
        status="won",
        closed_days_ago=12,
    ),
    DealSpec(
        "Clinic window decals",
        15,
        4_700,
        2,
        2,
        30,
        0,
        0,
        None,
        None,
        status="won",
        closed_days_ago=3,
    ),
    DealSpec(
        "Creative studio signage",
        13,
        7_500,
        2,
        3,
        60,
        0,
        0,
        None,
        None,
        status="lost",
        closed_days_ago=25,
        lost_reason="price",
    ),
    DealSpec(
        "Property roadshow kit",
        6,
        36_000,
        3,
        1,
        75,
        0,
        0,
        None,
        None,
        status="lost",
        closed_days_ago=50,
        lost_reason="competitor",
    ),
    DealSpec(
        "Yoga studio flyers",
        4,
        900,
        1,
        2,
        40,
        0,
        0,
        None,
        None,
        status="lost",
        closed_days_ago=20,
        lost_reason="timing",
    ),
    DealSpec(
        "Motors year-end sale banners",
        10,
        6_600,
        2,
        3,
        85,
        0,
        0,
        None,
        None,
        status="won",
        closed_days_ago=70,
    ),
]

NOTES = {
    "call": [
        "Spoke about timelines; they want everything installed before Chinese New Year.",
        "Walked through options for illuminated vs non-illuminated signs.",
        "Confirmed budget range and who signs off.",
    ],
    "email": [
        "Sent the price breakdown and two design directions.",
        "Shared photos of a similar job we did last year.",
    ],
    "meeting": [
        "Site visit: measured the frontage, council permit needed for the pylon.",
        "Met the marketing team; they liked option B with the matte finish.",
    ],
    "note": [
        "Prefers WhatsApp over email for quick questions.",
        "Decision maker is away until next week.",
    ],
}


def _at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), ZoneInfo(TZ))


def reset(db: Session) -> None:
    db.execute(
        text(
            "TRUNCATE activities, tasks, deal_events, deals, contacts, companies, stages, "
            "invites, sessions, users, workspaces RESTART IDENTITY CASCADE"
        )
    )
    db.commit()


def seed(db: Session, now: datetime) -> Workspace:
    rng = random.Random(42)
    today = now.astimezone(ZoneInfo(TZ)).date()
    ws = Workspace(
        name="Brightline Signs & Print",
        slug="brightline",
        timezone=TZ,
        currency="MYR",
        form_enabled=True,
        form_intro=(
            "Tell us about your signage or print job and we'll reply within one working day."
        ),
        created_at=now - timedelta(days=120),
    )
    db.add(ws)
    db.flush()
    password_hash = hash_password(DEMO_PASSWORD)
    users = []
    for name, email, role, rotation in TEAM:
        user = User(
            workspace_id=ws.id,
            name=name,
            email=email,
            role=role,
            password_hash=password_hash,
            in_lead_rotation=rotation,
        )
        db.add(user)
        users.append(user)
    stages = []
    for position, (name, probability, rot_days) in enumerate(STAGES):
        stage = Stage(
            workspace_id=ws.id,
            name=name,
            position=position,
            probability=probability,
            rot_days=rot_days,
        )
        db.add(stage)
        stages.append(stage)
    db.flush()
    ws.lead_cursor = users[3].id  # Raj had the last web lead; Daniel is next

    companies = []
    for i, (name, domain, phone) in enumerate(COMPANIES):
        company = Company(
            workspace_id=ws.id,
            name=name,
            domain=domain,
            phone=phone,
            owner_id=users[1 + i % 3].id,
            created_at=now - timedelta(days=100 - i),
            updated_at=now - timedelta(days=100 - i),
        )
        db.add(company)
        companies.append(company)
    db.flush()

    contacts = []
    for i, (ci, first, last, title, phone) in enumerate(CONTACTS):
        employer = companies[ci] if ci is not None else None
        local = first.split()[-1].lower().replace(".", "")
        email = (
            f"{local}@{employer.domain}" if employer and employer.domain else "marcus.lee@gmail.com"
        )
        contact = Contact(
            workspace_id=ws.id,
            company_id=employer.id if employer else None,
            first_name=first,
            last_name=last,
            email=email,
            phone=phone,
            title=title,
            owner_id=users[1 + i % 3].id,
            created_at=now - timedelta(days=95 - i),
            updated_at=now - timedelta(days=95 - i),
        )
        db.add(contact)
        contacts.append(contact)
    # Two likely duplicates for the merge screen: the same person entered twice.
    dupes = [
        Contact(
            workspace_id=ws.id,
            company_id=None,
            first_name="Marcus",
            last_name="Lee",
            email="marcuslee+events@gmail.com",
            phone="011-1010 2020",
            title=None,
            notes="Met at the wedding fair; does corporate events too.",
            owner_id=users[2].id,
            created_at=now - timedelta(days=6),
            updated_at=now - timedelta(days=6),
        ),
        Contact(
            workspace_id=ws.id,
            company_id=companies[0].id,
            first_name="Farid",
            last_name="Ismail",
            email=None,
            phone="012 345 6789",
            title=None,
            owner_id=users[3].id,
            created_at=now - timedelta(days=4),
            updated_at=now - timedelta(days=4),
        ),
    ]
    db.add_all(dupes)
    db.flush()

    for spec in DEALS:
        contact = contacts[spec.contact]
        stage = stages[spec.stage]
        owner = users[spec.owner]
        created = now - timedelta(days=spec.age_days, hours=rng.randint(0, 6))
        closed_at = (
            now - timedelta(days=spec.closed_days_ago, hours=2) if spec.status != "open" else None
        )
        entered = (
            now - timedelta(days=spec.in_stage_days, hours=1)
            if spec.status == "open"
            else created + (closed_at - created) / 2  # type: ignore[operator]
        )
        last_activity = (
            now - timedelta(days=spec.idle_days, hours=3) if spec.status == "open" else closed_at
        )
        deal = Deal(
            workspace_id=ws.id,
            title=spec.title,
            company_id=contact.company_id,
            contact_id=contact.id,
            owner_id=owner.id,
            stage_id=stage.id,
            status=spec.status,
            value_cents=spec.value * 100,
            expected_close_date=(
                today + timedelta(days=spec.close_in_days)
                if spec.close_in_days is not None
                else (closed_at.date() if closed_at else None)
            ),
            source=spec.source,
            lost_reason=spec.lost_reason,
            closed_at=closed_at,
            stage_entered_at=max(entered, created),
            last_activity_at=max(last_activity, created),  # type: ignore[type-var]
            created_at=created,
            updated_at=last_activity or created,
        )
        db.add(deal)
        db.flush()
        # History: created in Lead, then a move into each later stage up to the current one.
        db.add(
            DealEvent(
                workspace_id=ws.id,
                deal_id=deal.id,
                kind="created",
                to_stage_id=stages[0].id,
                user_id=owner.id,
                at=created,
            )
        )
        span = (deal.stage_entered_at - created) / max(spec.stage, 1)
        for step in range(1, spec.stage + 1):
            db.add(
                DealEvent(
                    workspace_id=ws.id,
                    deal_id=deal.id,
                    kind="moved",
                    from_stage_id=stages[step - 1].id,
                    to_stage_id=stages[step].id,
                    user_id=owner.id,
                    at=created + span * step,
                )
            )
        if spec.status != "open":
            db.add(
                DealEvent(
                    workspace_id=ws.id,
                    deal_id=deal.id,
                    kind=spec.status,
                    from_stage_id=stage.id,
                    user_id=owner.id,
                    at=closed_at,
                )
            )
        # A few logged touches, the most recent one at last_activity_at.
        kinds = ["note", "call", "email", "meeting"]
        touches = 1 + spec.age_days // 12
        for n in range(touches):
            kind = kinds[(spec.contact + n) % len(kinds)]
            when = deal.last_activity_at - timedelta(days=n * 4, hours=n)
            when = max(when, created)
            db.add(
                Activity(
                    workspace_id=ws.id,
                    kind=kind,
                    body=rng.choice(NOTES[kind]),
                    occurred_at=when,
                    deal_id=deal.id,
                    contact_id=contact.id,
                    company_id=contact.company_id,
                    user_id=owner.id,
                )
            )
        if spec.source == "web_form":
            db.add(
                Activity(
                    workspace_id=ws.id,
                    kind="note",
                    body=f"Web form enquiry from {contact.first_name} {contact.last_name}:\n\n"
                    f"Hi, we'd like a quote for {spec.title.lower()}. What's your lead time?",
                    occurred_at=created,
                    deal_id=deal.id,
                    contact_id=contact.id,
                    company_id=contact.company_id,
                )
            )
        if spec.next_step:
            title, due_in = spec.next_step
            db.add(
                Task(
                    workspace_id=ws.id,
                    title=title,
                    due_date=today + timedelta(days=due_in),
                    is_next_step=True,
                    deal_id=deal.id,
                    contact_id=contact.id,
                    assignee_id=owner.id,
                    created_by=owner.id,
                    created_at=created,
                )
            )
        # A finished next step in the history of most deals.
        if spec.age_days > 10:
            done_at = deal.last_activity_at
            db.add(
                Task(
                    workspace_id=ws.id,
                    title="Discovery call",
                    due_date=(created + timedelta(days=2)).astimezone(ZoneInfo(TZ)).date(),
                    is_next_step=True,
                    status="done",
                    completed_at=done_at,
                    completed_by=owner.id,
                    deal_id=deal.id,
                    contact_id=contact.id,
                    assignee_id=owner.id,
                    created_by=owner.id,
                    created_at=created,
                )
            )

    # Standalone tasks not tied to a deal.
    standalone = [
        ("Update the price list for 2027", 2, 0),
        ("Call Marcus about the corporate events referral", 1, 0),
        ("Send Raya greeting cards to top customers", 3, 7),
        ("Check in with Lumina Yoga about a second studio", 2, -1),
        ("Prepare monthly pipeline review", 0, 1),
    ]
    for title, owner_i, due_in in standalone:
        db.add(
            Task(
                workspace_id=ws.id,
                title=title,
                due_date=today + timedelta(days=due_in),
                assignee_id=users[owner_i].id,
                created_by=users[0].id,
                contact_id=contacts[16].id if "Marcus" in title else None,
            )
        )
    db.add(
        Activity(
            workspace_id=ws.id,
            kind="call",
            body="Called about a second studio in Damansara; maybe in Q2.",
            occurred_at=_at(today - timedelta(days=9), 15),
            contact_id=contacts[4].id,
            company_id=companies[3].id,
            user_id=users[2].id,
        )
    )
    db.add(
        Invite(
            workspace_id=ws.id,
            email="nadia@brightline.example",
            role="member",
            token_hash=hash_token("demo-invite-token-not-sent"),
            invited_by=users[0].id,
            expires_at=now + timedelta(days=5),
        )
    )
    db.commit()
    return ws


def main() -> None:
    parser = argparse.ArgumentParser(description="Load Keepwarm demo data")
    parser.add_argument("--reset", action="store_true", help="wipe all data first")
    parser.add_argument("--now", help="pretend it is this ISO 8601 instant (with offset)")
    args = parser.parse_args()
    settings = get_settings()
    now = clock_from_setting(args.now or settings.fake_now).now()
    engine = make_engine(settings.database_url)
    with make_sessionmaker(engine)() as db:
        if args.reset:
            reset(db)
        elif db.scalar(text("SELECT count(*) FROM workspaces WHERE slug = 'brightline'")):
            print("Demo workspace already exists; use --reset to reload it.")
            return
        seed(db, now)
    print("Loaded the Brightline demo. Sign in as aisha@brightline.example (owner),")
    print("daniel@brightline.example (admin), mei@ or raj@brightline.example (members).")
    print(f"Password for all demo accounts: {DEMO_PASSWORD}")


if __name__ == "__main__":
    main()
