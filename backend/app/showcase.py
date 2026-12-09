"""Showcase gym: a believable, busy gym for demos and sales calls.

Fills the "demo" gym with ~14 months of history relative to *today*: members joining and
renewing (some lapsing), payments with invoices, daily check-ins with morning/evening peaks,
a weekly class timetable with bookings and attendance, trainers with workout and diet plans,
body measurements that trend, PT packages with sessions, enquiries, staff attendance and payroll,
referrals, pending UPI confirmations and today's WhatsApp reminders.

Only used when SEED_DEMO=true (never in production). With DEMO_REFRESH=true the daily job wipes
and rebuilds it, so dates always look current and whatever a prospect changed is undone.

Phone numbers use the unallocated 5-series, so a tapped WhatsApp/call link can't reach a real person.
The UPI ID uses a handle no bank owns, so a scanned demo QR can't send money anywhere.
"""
from __future__ import annotations

import logging
import random
import secrets
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from .models import (
    AuditLog, BodyMeasurement, CheckIn, ClassBooking, ClassSession, DietPlan, Gym, Lead, Member,
    Membership, MembershipPlan, MembershipStatus, Notification, Payment, PaymentStatus, Payroll,
    PTPackage, PTSession, PTSubscription, ReferralReward, StaffAttendance, StaffSalary,
    TrainerAssignment, User, WorkoutPlan, WorkoutPlanItem,
)
from .services.identity import REF_ALPHABET

log = logging.getLogger("gym.showcase")

IST = timezone(timedelta(hours=5, minutes=30))
GYM_NAME = "Iron Zone Fitness"
DEMO_MEMBER_LOGIN = "9990000001"

PLANS = [  # name, days, price ₹, joining fee ₹, max freeze days, description
    ("Day Pass", 1, 100, 0, 0, "Single visit, any time"),
    ("Monthly", 30, 1500, 500, 0, "Full gym access"),
    ("Quarterly", 90, 4000, 500, 10, "Save ₹500 vs monthly"),
    ("Half-yearly", 180, 7000, 0, 20, "Most popular — no joining fee"),
    ("Annual", 365, 12000, 0, 30, "Best value — free diet consult"),
]
PLAN_MIX = [("Monthly", 46), ("Quarterly", 28), ("Half-yearly", 14), ("Annual", 12)]

STAFF = [  # login, role, name, monthly salary ₹
    ("owner", "owner", "Rakesh Malhotra", None),
    ("manager", "manager", "Sunita Verma", 28000),
    ("desk", "front_desk", "Pooja Yadav", 14000),
    ("desk2", "front_desk", "Ankit Sharma", 13000),
    ("trainer", "trainer", "Vikram Singh", 22000),
    ("trainer2", "trainer", "Neha Kapoor", 20000),
    ("trainer3", "trainer", "Arif Khan", 18000),
]

MALE = ["Rahul", "Aman", "Vikas", "Imran", "Arjun", "Rohit", "Deepak", "Saurabh", "Karan", "Nikhil",
        "Faizan", "Harsh", "Mohit", "Gaurav", "Siddharth", "Abhishek", "Varun", "Yash", "Shubham",
        "Ravi", "Anuj", "Tarun", "Sameer", "Kunal", "Pranav", "Akash", "Manish", "Sahil", "Ayaan",
        "Danish", "Prateek", "Rajat", "Vivek", "Ashish", "Kabir", "Arnav", "Dev", "Ishaan", "Om"]
FEMALE = ["Priya", "Sana", "Neha", "Pooja", "Kavita", "Zoya", "Anjali", "Ritika", "Shreya", "Nidhi",
          "Ayesha", "Megha", "Tanvi", "Simran", "Divya", "Aditi", "Swati", "Heena", "Komal", "Ishita",
          "Riya", "Payal", "Sneha", "Muskan", "Khushi", "Farah", "Nandini", "Jyoti", "Sakshi"]
SURNAMES = ["Sharma", "Verma", "Gupta", "Khan", "Yadav", "Singh", "Mishra", "Mehta", "Rao", "Tiwari",
            "Ahmed", "Kumar", "Saxena", "Agarwal", "Chauhan", "Pandey", "Siddiqui", "Jain", "Kapoor",
            "Srivastava", "Dubey", "Ansari", "Rastogi", "Bhatia", "Malik", "Shukla", "Rathore", "Qureshi"]

WORKOUTS = {
    "Muscle gain — 4 day split": ("Warm up 10 min. Add 2.5 kg when you hit the top of the rep range.", [
        ("Mon", "Bench press", 4, "8-10", "50 kg", 90), ("Mon", "Incline dumbbell press", 3, "10", "18 kg", 75),
        ("Mon", "Cable fly", 3, "12", "15 kg", 60), ("Mon", "Tricep pushdown", 3, "12", "25 kg", 60),
        ("Tue", "Back squat", 4, "8", "70 kg", 120), ("Tue", "Leg press", 3, "12", "120 kg", 90),
        ("Tue", "Walking lunges", 3, "12 each", "12 kg", 75), ("Tue", "Calf raises", 4, "15", "40 kg", 45),
        ("Thu", "Deadlift", 4, "6", "90 kg", 150), ("Thu", "Lat pulldown", 3, "10", "50 kg", 75),
        ("Thu", "Seated cable row", 3, "12", "45 kg", 75), ("Thu", "Barbell curl", 3, "10", "25 kg", 60),
        ("Fri", "Overhead press", 4, "8", "35 kg", 90), ("Fri", "Lateral raises", 3, "15", "8 kg", 45),
        ("Fri", "Face pulls", 3, "15", "20 kg", 45), ("Fri", "Plank", 3, "60 sec", None, 45)]),
    "Fat loss — circuit": ("Move fast between exercises. 20 min incline walk after every session.", [
        ("Mon", "Kettlebell swings", 4, "20", "16 kg", 30), ("Mon", "Goblet squat", 4, "15", "14 kg", 30),
        ("Mon", "Push-ups", 4, "15", None, 30), ("Mon", "Mountain climbers", 4, "40 sec", None, 30),
        ("Wed", "Rowing machine", 5, "250 m", None, 60), ("Wed", "Dumbbell thrusters", 4, "12", "10 kg", 45),
        ("Wed", "Burpees", 4, "12", None, 45), ("Wed", "Russian twists", 3, "20", "5 kg", 30),
        ("Fri", "Treadmill intervals", 8, "1 min fast", None, 60), ("Fri", "Battle ropes", 4, "30 sec", None, 30),
        ("Fri", "Box step-ups", 3, "12 each", None, 45), ("Fri", "Bicycle crunches", 3, "20", None, 30)]),
    "Beginner full body": ("Learn the movement first, then add weight. Three days a week.", [
        ("Mon", "Leg press", 3, "12", "60 kg", 75), ("Mon", "Chest press machine", 3, "12", "25 kg", 75),
        ("Mon", "Lat pulldown", 3, "12", "30 kg", 75), ("Mon", "Plank", 3, "30 sec", None, 45),
        ("Wed", "Goblet squat", 3, "10", "10 kg", 75), ("Wed", "Dumbbell bench press", 3, "10", "10 kg", 75),
        ("Wed", "Seated cable row", 3, "12", "30 kg", 75), ("Wed", "Bicycle crunches", 3, "15", None, 45),
        ("Fri", "Romanian deadlift", 3, "10", "30 kg", 90), ("Fri", "Shoulder press machine", 3, "12", "15 kg", 60),
        ("Fri", "Treadmill walk", 1, "15 min", None, None)]),
    "Strength — 5×5": ("Three days a week, alternate A and B. Rest fully between sets.", [
        ("Mon", "Back squat", 5, "5", "80 kg", 180), ("Mon", "Bench press", 5, "5", "60 kg", 180),
        ("Mon", "Barbell row", 5, "5", "55 kg", 150),
        ("Wed", "Back squat", 5, "5", "82.5 kg", 180), ("Wed", "Overhead press", 5, "5", "37.5 kg", 180),
        ("Wed", "Deadlift", 1, "5", "100 kg", 180),
        ("Fri", "Back squat", 5, "5", "85 kg", 180), ("Fri", "Bench press", 5, "5", "62.5 kg", 180),
        ("Fri", "Barbell row", 5, "5", "57.5 kg", 150)]),
}

DIETS = {
    "High protein veg": ("3–4 litres of water daily. Protein target ~110 g.", [
        ("7:00 AM", "Breakfast", "Oats with milk, 1 banana, 10 almonds"),
        ("11:00 AM", "Snack", "Sprouts chaat, buttermilk"),
        ("2:00 PM", "Lunch", "2 roti, dal, paneer sabzi, salad, curd"),
        ("6:00 PM", "Pre-workout", "Peanut butter toast, black coffee"),
        ("8:30 PM", "Post-workout", "Whey shake or 200 g curd"),
        ("9:30 PM", "Dinner", "Rice, rajma, soya chunks, salad")]),
    "Fat loss non-veg": ("Keep sugar and fried food out. 10k steps a day.", [
        ("7:30 AM", "Breakfast", "3 egg whites + 1 whole egg omelette, 1 multigrain toast"),
        ("11:00 AM", "Snack", "1 apple, green tea"),
        ("2:00 PM", "Lunch", "Grilled chicken 150 g, 1 roti, sautéed vegetables"),
        ("5:30 PM", "Snack", "Roasted chana, black coffee"),
        ("8:30 PM", "Dinner", "Fish curry, small bowl rice, salad")]),
    "Weight gain": ("Eat every 3 hours. Add 300–500 kcal over maintenance.", [
        ("7:00 AM", "Breakfast", "4 eggs, 2 parathas, glass of milk"),
        ("10:30 AM", "Snack", "Banana shake with peanut butter"),
        ("1:30 PM", "Lunch", "Rice, chicken curry, dal, curd"),
        ("5:00 PM", "Pre-workout", "Poha with peanuts"),
        ("8:00 PM", "Post-workout", "Whey + 2 bananas"),
        ("10:00 PM", "Dinner", "3 roti, paneer bhurji, salad")]),
}

CLASSES = [  # weekday (Mon=0), hh, mm, minutes, title, trainer login, capacity, room
    (0, 7, 0, 60, "Morning Yoga", "trainer2", 20, "Studio A"),
    (2, 7, 0, 60, "Morning Yoga", "trainer2", 20, "Studio A"),
    (4, 7, 0, 60, "Morning Yoga", "trainer2", 20, "Studio A"),
    (1, 18, 30, 45, "HIIT Blast", "trainer", 16, "Functional zone"),
    (3, 18, 30, 45, "HIIT Blast", "trainer", 16, "Functional zone"),
    (0, 19, 0, 60, "Zumba", "trainer2", 25, "Studio A"),
    (3, 19, 0, 60, "Zumba", "trainer2", 25, "Studio A"),
    (1, 18, 0, 45, "Spin Class", "trainer3", 12, "Spin room"),
    (4, 18, 0, 45, "Spin Class", "trainer3", 12, "Spin room"),
    (5, 8, 0, 60, "Strength Basics", "trainer3", 10, "Free weights"),
    (5, 17, 30, 45, "Boxing Fit", "trainer", 14, "Functional zone"),
]

LEAD_SOURCES = ["Walk-in", "Instagram", "Google", "Referral", "Facebook", "Walk-in", "Instagram"]
LEAD_INTEREST = ["Weight loss", "Muscle gain", "General fitness", "Yoga", "Zumba", "Personal training", "Strength"]
LEAD_NOTES = ["Wants evening slot", "Asked about couple discount", "Will visit with friend",
              "Comparing with another gym", "Interested in PT", "Student — asked for discount", None, None]


def _utc(day: date, hh: int, mm: int) -> datetime:
    return datetime.combine(day, time(hh, mm), IST).astimezone(timezone.utc)


def _phone(n: int) -> str:
    return f"55{n:08d}"[:10]


def _ref_code(rng: random.Random, used: set[str]) -> str:
    while True:
        c = "".join(rng.choice(REF_ALPHABET) for _ in range(6))
        if c not in used:
            used.add(c)
            return c


# --------------------------------------------------------------------------------------- reset

def reset(db: Session, gym: Gym) -> None:
    """Delete everything belonging to this gym except the gym row itself."""
    g = gym.id
    sub_ids = select(PTSubscription.id).where(PTSubscription.gym_id == g)
    db.execute(delete(PTSession).where(PTSession.subscription_id.in_(sub_ids)))
    plan_ids = select(WorkoutPlan.id).where(WorkoutPlan.gym_id == g)
    db.execute(delete(WorkoutPlanItem).where(WorkoutPlanItem.workout_plan_id.in_(plan_ids)))
    db.execute(update(Member).where(Member.gym_id == g).values(referred_by_id=None))
    for model in (Payment, ReferralReward, PTSubscription, PTPackage, ClassBooking, ClassSession, CheckIn,
                  Notification, WorkoutPlan, DietPlan, BodyMeasurement, Lead, StaffAttendance, StaffSalary,
                  Payroll, TrainerAssignment, Membership, Member, MembershipPlan):
        db.execute(delete(model).where(model.gym_id == g))
    db.execute(delete(AuditLog).where(AuditLog.gym_id == g))
    db.execute(delete(User).where(User.gym_id == g))
    gym.invoice_seq = 0
    gym.member_seq = 0
    db.flush()


# --------------------------------------------------------------------------------------- build

def build(db: Session, gym: Gym, password_hash: str, today: date, seed: int = 2026) -> dict:
    """Fill an empty gym with showcase data. `today` is the gym's local date."""
    rng = random.Random(seed)
    now_ist = datetime.now(IST)
    # if we're asked to build for a past/future day, pretend it's mid-evening
    if now_ist.date() != today:
        now_ist = datetime.combine(today, time(19, 30), IST)

    gym.name = GYM_NAME
    gym.address = "1st Floor, Station Road, near City Mall"
    gym.phone = "5500000000"
    gym.gstin = "09AAAAA0000A1Z5"  # obviously-fake sample GSTIN (correct format)
    gym.gst_rate_bp = 1800
    gym.upi_id = "showcase@liftline"  # not a real bank handle: QR scans can't pay anyone
    gym.settings = {**(gym.settings or {}), "weekly_off": [6], "working_hours": "Mon–Sat 5:30 AM – 10:30 PM",
                    "checkin_method": "both", "referral_reward_days": 7, "activate_on_partial": True}
    gym.branding = {**(gym.branding or {})}

    # ---- staff
    users: dict[str, User] = {}
    for login, role, name, _ in STAFF:
        u = User(gym_id=gym.id, login_id=login, name=name, role=role, password_hash=password_hash,
                 must_change_password=False)
        db.add(u)
        users[login] = u
    db.flush()
    trainers = [users["trainer"], users["trainer2"], users["trainer3"]]
    desks = [users["desk"], users["desk2"], users["manager"]]

    # ---- plans
    plans: dict[str, MembershipPlan] = {}
    for name, days, price, fee, freeze, desc in PLANS:
        p = MembershipPlan(gym_id=gym.id, name=name, duration_days=days, price_paise=price * 100,
                           joining_fee_paise=fee * 100, max_freeze_days=freeze, description=desc)
        db.add(p)
        plans[name] = p
    pt_pk = [PTPackage(gym_id=gym.id, name=n, sessions=s, validity_days=v, price_paise=pr * 100)
             for n, s, v, pr in [("PT 12 sessions", 12, 60, 6000), ("PT 24 sessions", 24, 90, 10800),
                                 ("Transformation 36", 36, 120, 15000)]]
    db.add_all(pt_pk)
    db.flush()

    # ---- members
    used_codes: set[str] = set()
    start = today - timedelta(days=420)
    people: list[dict] = []
    n_members = 165
    for i in range(n_members):
        female = rng.random() < 0.38
        first = rng.choice(FEMALE if female else MALE)
        name = f"{first} {rng.choice(SURNAMES)}"
        # growth: more joins in recent months, with a January bump
        while True:
            jd = start + timedelta(days=int(420 * (rng.random() ** 0.62)))
            if jd.month == 1 or rng.random() < 0.82:
                break
        people.append({"name": name, "gender": "female" if female else "male", "join": min(jd, today),
                       "regular": rng.choice([0.25, 0.4, 0.55, 0.65, 0.75, 0.85]),
                       "morning": rng.random() < 0.58, "loyal": rng.random()})
    people.sort(key=lambda p: p["join"])
    # the member everyone logs in as for the demo: a committed regular
    hero = {"name": "Rohan Mehta", "gender": "male", "join": today - timedelta(days=150), "regular": 0.9,
            "morning": True, "loyal": 1.0, "hero": True}
    people.insert(sum(1 for p in people if p["join"] <= hero["join"]), hero)

    members: list[Member] = []
    for k, p in enumerate(people):
        u = None
        if p.get("hero"):
            u = User(gym_id=gym.id, login_id=DEMO_MEMBER_LOGIN, name=p["name"], role="member",
                     password_hash=password_hash, must_change_password=False)
            db.add(u)
            db.flush()
        m = Member(gym_id=gym.id, name=p["name"], phone=DEMO_MEMBER_LOGIN if p.get("hero") else _phone(1000 + k * 37),
                   gender=p["gender"], join_date=p["join"], user_id=u.id if u else None,
                   dob=date(rng.randint(1975, 2006), rng.randint(1, 12), rng.randint(1, 28)),
                   member_no=k + 1, card_code=secrets.token_urlsafe(12)[:16], referral_code=_ref_code(rng, used_codes),
                   emergency_contact=f"{rng.choice(['Father', 'Mother', 'Spouse', 'Brother'])} · {_phone(9000 + k)}")
        if p["regular"] >= 0.75 and rng.random() < 0.25:
            m.email = f"{p['name'].split()[0].lower()}{k}@example.com"
        db.add(m)
        members.append(m)
        p["m"] = m
    gym.member_seq = len(members)
    db.flush()
    # birthdays today for a couple of members (reminders show birthday wishes)
    for m in rng.sample(members[10:], 2):
        try:
            m.dob = m.dob.replace(month=today.month, day=today.day)
        except ValueError:  # 29 Feb
            m.dob = m.dob.replace(month=today.month, day=28)

    # referrals: ~12% of members were referred by someone who joined earlier
    referred: list[tuple[Member, Member]] = []
    for idx, p in enumerate(people):
        if idx > 15 and rng.random() < 0.12:
            ref = people[rng.randrange(0, idx - 5)]["m"]
            p["m"].referred_by_id = ref.id
            referred.append((ref, p["m"]))

    # ---- memberships + payments
    payments: list[Payment] = []
    memberships: list[Membership] = []

    def pay(m: Member, amount: int, day: date, *, ms: Membership | None = None, sub: PTSubscription | None = None,
            method: str | None = None, hh: int | None = None) -> Payment:
        method = method or rng.choices(["upi", "cash", "card"], weights=[55, 35, 10])[0]
        at = _utc(day, hh if hh is not None else rng.choice([7, 8, 9, 18, 19, 20]), rng.randrange(0, 60))
        py = Payment(gym_id=gym.id, member_id=m.id, membership_id=ms.id if ms else None,
                     pt_subscription_id=sub.id if sub else None, amount_paise=amount, method=method,
                     status=PaymentStatus.PAID, paid_at=at, taken_by=rng.choice(desks).id, created_at=at)
        payments.append(py)
        return py

    hero_m = hero["m"]
    for p in people:
        m: Member = p["m"]
        d = p["join"]
        first = True
        while d <= today:
            if p.get("hero"):
                plan = plans["Quarterly"]
            elif first and rng.random() < 0.04:
                plan = plans["Day Pass"]
            else:
                plan = plans[rng.choices([n for n, _ in PLAN_MIX], weights=[w for _, w in PLAN_MIX])[0]]
            fee = plan.joining_fee_paise if first else 0
            discount = rng.choice([0, 0, 0, 0, 20000, 50000]) if plan.duration_days >= 90 else 0
            due = plan.price_paise + fee - discount
            end = d + timedelta(days=plan.duration_days - 1)
            ms = Membership(gym_id=gym.id, member_id=m.id, membership_plan_id=plan.id, start_date=d, end_date=end,
                            amount_due_paise=due, discount_paise=discount, paid_paise=0,
                            status=MembershipStatus.ACTIVE if end >= today else MembershipStatus.EXPIRED,
                            created_at=_utc(d, 9, 0))
            db.add(ms)
            memberships.append(ms)
            p.setdefault("ms", []).append(ms)
            first = False
            # renew? loyal members renew; others lapse after a while
            nxt = end + timedelta(days=1)
            if plan.name == "Day Pass":
                d = nxt + timedelta(days=rng.randint(0, 5))
                continue
            if p.get("hero"):
                d = nxt
                continue
            keep = p["loyal"] > 0.3 and rng.random() < (0.55 + 0.4 * p["loyal"])
            if not keep:
                break
            d = nxt + timedelta(days=rng.choice([0, 0, 0, 1, 2, 4, 9]))
    db.flush()

    # payment state: most paid in full on day one; some recent ones part-paid; a few pending
    for p in people:
        for ms in p.get("ms", []):
            m = p["m"]
            recent = ms.start_date >= today - timedelta(days=45)
            roll = rng.random()
            if recent and roll < 0.22 and ms.membership_plan_id != plans["Day Pass"].id and not p.get("hero"):
                part = (ms.amount_due_paise // 2 // 10000) * 10000 or ms.amount_due_paise // 2
                pay(m, part, ms.start_date, ms=ms)
                ms.paid_paise = part  # dues outstanding
            elif ms.start_date > today - timedelta(days=3) and roll < 0.18 and not p.get("hero"):
                ms.status = MembershipStatus.PENDING  # sold, not paid yet
                ms.paid_paise = 0
            elif ms.amount_due_paise >= 700000 and roll < 0.3:
                half = ms.amount_due_paise // 2
                pay(m, half, ms.start_date, ms=ms)
                later = min(today, ms.start_date + timedelta(days=rng.randint(7, 25)))
                pay(m, ms.amount_due_paise - half, later, ms=ms)
                ms.paid_paise = ms.amount_due_paise
            else:
                pay(m, ms.amount_due_paise, ms.start_date, ms=ms)
                ms.paid_paise = ms.amount_due_paise

    # a few frozen members (travel / injury)
    actives = [p for p in people if p.get("ms") and p["ms"][-1].status == MembershipStatus.ACTIVE
               and not p.get("hero") and p["ms"][-1].paid_paise >= p["ms"][-1].amount_due_paise
               and p["ms"][-1].end_date > today + timedelta(days=20)]
    for p in rng.sample(actives, min(3, len(actives))):
        ms = p["ms"][-1]
        ms.status = MembershipStatus.FROZEN
        ms.frozen_from = today - timedelta(days=rng.randint(2, 6))
        ms.frozen_until = ms.frozen_from + timedelta(days=rng.choice([7, 10, 14]))
        ms.freeze_days_used = (ms.frozen_until - ms.frozen_from).days + 1
        ms.note = rng.choice(["Travelling home for a wedding", "Knee strain — resting", "Exams"])
        p["frozen"] = True
    # make sure the dashboard shows renewals coming up this week
    soon = [p for p in actives if not p.get("frozen")]
    for p in rng.sample(soon, min(6, len(soon))):
        ms = p["ms"][-1]
        ms.end_date = today + timedelta(days=rng.randint(0, 6))
        if ms.end_date < ms.start_date:
            ms.end_date = ms.start_date

    # ---- check-ins (last 120 days; streaks; morning/evening peaks; weekly off Sunday)
    checkins = 0
    since = today - timedelta(days=120)
    for p in people:
        m = p["m"]
        windows = [(ms.start_date, ms.end_date) for ms in p.get("ms", []) if ms.status != MembershipStatus.PENDING]
        d = max(since, p["join"])
        while d <= today:
            if d.weekday() != 6 and any(a <= d <= b for a, b in windows):
                if p.get("frozen") and p["ms"][-1].frozen_from <= d:
                    d += timedelta(days=1)
                    continue
                chance = p["regular"]
                if p.get("hero"):
                    chance = 0.0 if (today - d).days in (9, 17, 26, 33, 41, 52, 60, 71) else 1.0
                if rng.random() < chance:
                    if p["morning"]:
                        hh, mm = rng.choice([5, 6, 6, 7, 7, 8, 9]), rng.randrange(0, 60)
                        hh = max(hh, 5) if hh > 5 else 5
                        mm = max(mm, 30) if hh == 5 else mm
                    else:
                        hh, mm = rng.choice([17, 18, 18, 19, 19, 20, 21]), rng.randrange(0, 60)
                    at = datetime.combine(d, time(hh, mm), IST)
                    if d == today and at > now_ist:
                        d += timedelta(days=1)
                        continue
                    db.add(CheckIn(gym_id=gym.id, member_id=m.id, at=at.astimezone(timezone.utc), day=d,
                                   method=rng.choices(["qr", "manual"], weights=[80, 20])[0],
                                   by=rng.choice(desks).id, created_at=at.astimezone(timezone.utc)))
                    checkins += 1
            d += timedelta(days=1)

    # ---- trainers: assignments, workout + diet plans, measurements
    assigned = [p for p in people if p.get("ms") and p["ms"][-1].status in (MembershipStatus.ACTIVE, MembershipStatus.FROZEN)
                and (p.get("hero") or rng.random() < 0.3)]
    goals = list(WORKOUTS)
    for i, p in enumerate(assigned):
        m = p["m"]
        tr = users["trainer"] if p.get("hero") else trainers[i % 3]
        p["trainer"] = tr
        since_d = max(p["join"], today - timedelta(days=rng.randint(30, 140)))
        if p.get("hero"):
            since_d = p["join"] + timedelta(days=2)
        db.add(TrainerAssignment(gym_id=gym.id, member_id=m.id, trainer_id=tr.id, start_date=since_d))
        goal = "Muscle gain — 4 day split" if p.get("hero") else rng.choice(goals)
        notes, items = WORKOUTS[goal]
        wp = WorkoutPlan(gym_id=gym.id, member_id=m.id, created_by=tr.id, title=goal, notes=notes)
        db.add(wp)
        db.flush()
        for pos, (day, ex, sets, reps, wt, rest) in enumerate(items):
            db.add(WorkoutPlanItem(workout_plan_id=wp.id, position=pos, day=day, exercise=ex, sets=sets, reps=reps,
                                   weight=wt, rest_seconds=rest))
        diet = "High protein veg" if p.get("hero") else (
            "Fat loss non-veg" if goal == "Fat loss — circuit" else rng.choice(list(DIETS)))
        dn, meals = DIETS[diet]
        db.add(DietPlan(gym_id=gym.id, member_id=m.id, created_by=tr.id, title=diet, notes=dn,
                        meals=[{"time": t, "name": n, "items": it} for t, n, it in meals]))
        # monthly measurements trending toward the goal
        h = rng.randint(152, 168) if m.gender == "female" else rng.randint(165, 185)
        w = rng.uniform(58, 74) if m.gender == "female" else rng.uniform(68, 92)
        bf = rng.uniform(26, 34) if m.gender == "female" else rng.uniform(18, 28)
        if p.get("hero"):
            h, w, bf = 176, 79.5, 23.5
        step = -0.8 if "Fat loss" in goal else (0.45 if "gain" in goal.lower() else -0.3)
        if p.get("hero"):
            step = -0.7
        d = since_d
        while d <= today:
            db.add(BodyMeasurement(gym_id=gym.id, member_id=m.id, measured_on=d, weight_kg=round(w, 1), height_cm=h,
                                   body_fat_pct=round(bf, 1), waist_cm=round(70 + (w - 55) * 0.6, 1),
                                   chest_cm=round(85 + (w - 55) * 0.5, 1), arms_cm=round(28 + (w - 60) * 0.15, 1),
                                   recorded_by=tr.id))
            w += step + rng.uniform(-0.3, 0.3)
            bf += (-0.6 if step < 0 else -0.2) + rng.uniform(-0.2, 0.2)
            d += timedelta(days=rng.choice([14, 21, 28]) if not p.get("hero") else 15)

    # ---- PT subscriptions + sessions
    pt_people = [p for p in assigned if p.get("hero") or rng.random() < 0.45]
    db.flush()
    for p in pt_people:
        m = p["m"]
        pk = pt_pk[0] if p.get("hero") else rng.choice(pt_pk)
        st = today - timedelta(days=rng.randint(5, min(pk.validity_days - 5, 80)))
        if p.get("hero"):
            st = today - timedelta(days=24)
        sub = PTSubscription(gym_id=gym.id, member_id=m.id, package_id=pk.id, trainer_id=p["trainer"].id,
                             sessions_total=pk.sessions, start_date=st, end_date=st + timedelta(days=pk.validity_days - 1),
                             amount_due_paise=pk.price_paise, paid_paise=pk.price_paise, status="active",
                             created_at=_utc(st, 10, 0))
        db.add(sub)
        db.flush()
        pay(m, pk.price_paise, st, sub=sub)
        n = min(pk.sessions - 1, int((today - st).days / 7 * rng.uniform(1.8, 3.0)))
        if p.get("hero"):
            n = 7
        days = sorted(rng.sample(range(0, max(1, (today - st).days)), min(n, max(1, (today - st).days))))
        for dd in days:
            sd = st + timedelta(days=dd)
            if sd.weekday() == 6:
                continue
            db.add(PTSession(gym_id=gym.id, subscription_id=sub.id, day=sd, trainer_id=p["trainer"].id,
                             at=_utc(sd, 7 if p["morning"] else 19, 0),
                             notes=rng.choice([None, None, "Good form today", "Increased weight", "Focus on mobility"])))
            sub.sessions_used += 1

    # ---- classes: last 4 weeks + next 2 weeks
    by_login = {u.login_id: u for u in users.values()}
    regulars = [p["m"] for p in people if p.get("ms") and p["ms"][-1].status == MembershipStatus.ACTIVE]
    monday = today - timedelta(days=today.weekday())
    for week in range(-4, 2):
        for wd, hh, mm, mins, title, tlogin, cap, room in CLASSES:
            day = monday + timedelta(days=7 * week + wd)
            starts = _utc(day, hh, mm)
            cs = ClassSession(gym_id=gym.id, trainer_id=by_login[tlogin].id, title=title, starts_at=starts,
                              ends_at=starts + timedelta(minutes=mins), capacity=cap, room=room)
            db.add(cs)
            db.flush()
            past = datetime.combine(day, time(hh, mm), IST) < now_ist
            fill = rng.uniform(0.55, 1.0) if past else max(0.0, rng.uniform(0.1, 0.8) - 0.12 * week)
            if title in ("Zumba", "Spin Class") and week == 0:
                fill = 1.15  # popular: full with a waitlist this week
            n = min(len(regulars), int(cap * fill))
            chosen = rng.sample(regulars, n)
            if hero_m in chosen:
                chosen.remove(hero_m)
            if title == "HIIT Blast" and day >= today or (title == "Morning Yoga" and past and rng.random() < 0.3):
                chosen = [hero_m] + chosen[: max(0, n - 1)]
            for j, mem in enumerate(chosen):
                if j >= cap:
                    status = "waitlist" if not past else "cancelled"
                elif past:
                    status = "attended" if rng.random() < 0.86 else "no_show"
                else:
                    status = "booked"
                db.add(ClassBooking(gym_id=gym.id, class_session_id=cs.id, member_id=mem.id, status=status))

    # ---- leads
    for i in range(28):
        female = rng.random() < 0.4
        status = rng.choices(["new", "trial", "converted", "lost"], weights=[35, 25, 25, 15])[0]
        fu = None
        if status in ("new", "trial"):
            fu = today + timedelta(days=rng.choice([-2, -1, 0, 0, 0, 1, 2, 3, 5]))
        created = today - timedelta(days=rng.randint(0, 40))
        db.add(Lead(gym_id=gym.id, name=f"{rng.choice(FEMALE if female else MALE)} {rng.choice(SURNAMES)}",
                    phone=_phone(70000 + i * 13), source=rng.choice(LEAD_SOURCES), interest=rng.choice(LEAD_INTEREST),
                    status=status, follow_up_on=fu, notes=rng.choice(LEAD_NOTES), owner_id=rng.choice(desks).id,
                    created_at=_utc(created, 11, 0)))

    # ---- staff attendance (60 days), salaries, payroll (last 2 months paid)
    for login, role, name, salary in STAFF:
        u = users[login]
        if salary:
            db.add(StaffSalary(gym_id=gym.id, user_id=u.id, monthly_paise=salary * 100, paid_leaves_per_month=2))
        if role == "owner":
            continue
        for back in range(0, 60):
            d = today - timedelta(days=back)
            if d.weekday() == 6:
                continue
            r = rng.random()
            status = "present" if r < 0.9 else ("leave" if r < 0.96 else "half")
            shift_m = role != "front_desk" or login == "desk"
            ci = _utc(d, 5 if shift_m else 14, rng.randint(15, 45))
            co = ci + timedelta(hours=8 if status == "present" else 4)
            if d == today:
                co = None
            db.add(StaffAttendance(gym_id=gym.id, user_id=u.id, day=d, status=status,
                                   check_in=None if status == "leave" else ci,
                                   check_out=None if status == "leave" else co))
    for back in (2, 1):
        first_day = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
        if back == 2:
            first_day = (first_day - timedelta(days=1)).replace(day=1)
        month = first_day.strftime("%Y-%m")
        for login, role, name, salary in STAFF:
            if not salary:
                continue
            leaves = rng.choice([0, 1, 1, 2, 3])
            ded = max(0, leaves - 2) * (salary * 100 // 26)
            bonus = rng.choice([0, 0, 0, 100000])
            db.add(Payroll(gym_id=gym.id, user_id=users[login].id, month=month, working_days=26,
                           present_days=26 - leaves, leave_days=leaves, gross_paise=salary * 100,
                           deductions_paise=ded, bonus_paise=bonus, net_paise=salary * 100 - ded + bonus,
                           status="paid", paid_at=_utc(min(today, first_day + timedelta(days=34)), 11, 0)))

    # ---- referral rewards for referred members whose first plan is fully paid
    for ref, new in referred:
        first_ms = next((ms for ms in memberships if ms.member_id == new.id), None)
        if first_ms and first_ms.paid_paise >= first_ms.amount_due_paise:
            db.add(ReferralReward(gym_id=gym.id, referrer_id=ref.id, referred_id=new.id, days=7, status="applied"))

    # ---- invoices in date order, and gym counters
    payments.sort(key=lambda x: x.paid_at)
    for i, py in enumerate(payments, start=1):
        py.invoice_no = f"{gym.code.upper()}-{py.paid_at.astimezone(IST).year}-{i:05d}"
    db.add_all(payments)
    gym.invoice_seq = len(payments)
    db.flush()

    # ---- members waiting for the desk to confirm a UPI payment (shows on the dashboard)
    owing = [ms for ms in memberships if ms.status == MembershipStatus.ACTIVE and ms.paid_paise < ms.amount_due_paise]
    for ms in owing[:2]:
        db.add(Payment(gym_id=gym.id, member_id=ms.member_id, membership_id=ms.id,
                       amount_paise=ms.amount_due_paise - ms.paid_paise, method="upi", status=PaymentStatus.CREATED,
                       note=f"Member says paid by UPI · ref {rng.randint(10**11, 10**12 - 1)}"))
    db.flush()

    # ---- today's reminders (expiring, expired, dues, birthdays)
    from .services import reminders
    queued = reminders.build(db, gym, today)
    db.flush()

    counts = {"members": len(members), "memberships": len(memberships), "payments": len(payments),
              "checkins": checkins, "trainees": len(assigned), "pt": len(pt_people), "reminders": len(queued)}
    log.info("showcase gym built: %s", counts)
    return counts


def refresh(db: Session, gym: Gym, password_hash: str, today: date) -> dict:
    reset(db, gym)
    counts = build(db, gym, password_hash, today)
    db.commit()
    return counts
