"""Phase 3: classes & bookings, trainer assignments, workout/diet plans, measurements."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import update

from app import db as dbmod
from app.models import ClassSession
from conftest import activate, auth, first_login, new_member


def in_hours(h: float) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=h)).isoformat()


@pytest.fixture
def trainer_id(client, owner):
    staff = client.get("/api/staff", headers=owner).json()
    return next(s["id"] for s in staff if s["login_id"] == "trainer")


def make_class(client, h, trainer_id=None, capacity=2, hours=24, **extra):
    r = client.post("/api/classes", headers=h, json={
        "title": "HIIT", "trainer_id": trainer_id, "starts_at": in_hours(hours),
        "ends_at": in_hours(hours + 1), "capacity": capacity, "room": "Studio A", **extra})
    assert r.status_code == 201, r.text
    return r.json()


def member_with_login(client, h, phone, paid=True):
    created = new_member(client, h, phone=phone, name=f"M {phone[-3:]}")
    if paid:
        activate(client, h, created["member"]["id"])
    return created["member"]["id"], first_login(client, phone, created["temp_password"])


# ---------------------------------------------------------------- classes
def test_capacity_waitlist_and_promotion(client, owner, trainer_id):
    c = make_class(client, owner, trainer_id, capacity=2)[0]
    members = [member_with_login(client, owner, f"97000000{i}{i}") for i in range(3)]
    statuses = [client.post(f"/api/classes/{c['id']}/book", headers=h).json()["status"]
                for _, h in members]
    assert statuses == ["booked", "booked", "waitlist"]
    assert client.post(f"/api/classes/{c['id']}/book", headers=members[0][1]).status_code == 409

    listing = client.get("/api/classes", headers=members[2][1]).json()
    mine = next(x for x in listing if x["id"] == c["id"])
    assert mine["booked"] == 2 and mine["waitlist"] == 1 and mine["my_status"] == "waitlist"
    assert mine["trainer_name"] == "Demo Trainer"

    client.post(f"/api/classes/{c['id']}/cancel-booking", headers=members[0][1])
    roster = client.get(f"/api/classes/{c['id']}/bookings", headers=owner).json()
    by_member = {b["member_id"]: b["status"] for b in roster}
    assert by_member[members[2][0]] == "booked"  # promoted from waitlist
    assert by_member[members[0][0]] == "cancelled"


def test_booking_rules(client, owner, desk):
    mid, h = member_with_login(client, owner, "9710000001", paid=False)
    c = make_class(client, owner)[0]
    r = client.post(f"/api/classes/{c['id']}/book", headers=h)
    assert r.status_code == 409 and "membership" in r.json()["detail"]
    # front desk can book for a paid member
    pid, _ = member_with_login(client, owner, "9710000002")
    assert client.post(f"/api/classes/{c['id']}/book", headers=desk,
                       json={"member_id": pid}).json()["status"] == "booked"
    # a member cannot book on someone else's behalf
    _, h3 = member_with_login(client, owner, "9710000003")
    assert client.post(f"/api/classes/{c['id']}/book", headers=h3,
                       json={"member_id": pid}).status_code == 403
    # cancelled class cannot be booked and existing bookings are cancelled
    assert client.delete(f"/api/classes/{c['id']}", headers=owner).status_code == 204
    assert client.post(f"/api/classes/{c['id']}/book", headers=h3).status_code == 409
    assert {b["status"] for b in client.get(f"/api/classes/{c['id']}/bookings",
                                            headers=owner).json()} == {"cancelled"}


def test_weekly_repeat_and_validation(client, owner):
    made = make_class(client, owner, repeat_weeks=3)
    assert len(made) == 4
    gap = datetime.fromisoformat(made[1]["starts_at"]) - datetime.fromisoformat(made[0]["starts_at"])
    assert gap == timedelta(weeks=1)
    bad = client.post("/api/classes", headers=owner, json={
        "title": "X", "starts_at": in_hours(5), "ends_at": in_hours(4), "capacity": 5})
    assert bad.status_code == 422
    naive = client.post("/api/classes", headers=owner, json={
        "title": "X", "starts_at": "2030-01-01T07:00:00", "ends_at": "2030-01-01T08:00:00",
        "capacity": 5})
    assert naive.status_code == 422


def test_trainer_marks_attendance_for_own_class_only(client, owner, trainer_id):
    own = make_class(client, owner, trainer_id, capacity=5)[0]
    other = make_class(client, owner, None, capacity=5)[0]
    m1, h1 = member_with_login(client, owner, "9720000001")
    m2, h2 = member_with_login(client, owner, "9720000002")
    for h in (h1, h2):
        client.post(f"/api/classes/{own['id']}/book", headers=h)
    th = auth(client, "trainer")
    assert client.post(f"/api/classes/{own['id']}/attendance", headers=th,
                       json={"attended_member_ids": [m1]}).status_code == 409  # not started

    with dbmod.SessionLocal() as s:  # move both classes into the past
        s.execute(update(ClassSession).values(
            starts_at=datetime.now(timezone.utc) - timedelta(hours=1)))
        s.commit()
    r = client.post(f"/api/classes/{own['id']}/attendance", headers=th,
                    json={"attended_member_ids": [m1]})
    assert {b["member_id"]: b["status"] for b in r.json()} == {m1: "attended", m2: "no_show"}
    assert client.post(f"/api/classes/{other['id']}/attendance", headers=th,
                       json={"attended_member_ids": []}).status_code == 403
    assert client.get(f"/api/classes/{other['id']}/bookings", headers=th).status_code == 403


def test_classes_need_pro_plan(client, root):
    r = client.post("/api/admin/gyms", headers=root, json={
        "code": "starter-gym", "name": "Starter", "owner_login_id": "boss", "owner_name": "B",
        "saas_plan_code": "starter"})
    h = first_login(client, "boss", r.json()["owner_temp_password"], gym_code="starter-gym")
    assert client.get("/api/classes", headers=h).status_code == 402
    assert client.get("/api/me/workout-plans", headers=h).status_code == 402


# ---------------------------------------------------------------- programs
def test_trainer_programs_only_for_assigned_members(client, owner, trainer_id):
    mid, mh = member_with_login(client, owner, "9730000001")
    other, _ = member_with_login(client, owner, "9730000002")
    th = auth(client, "trainer")
    plan = {"title": "Push/Pull/Legs", "notes": "3x a week", "items": [
        {"day": "mon", "exercise": "Bench press", "sets": 4, "reps": "8-10", "weight": "40kg"},
        {"day": "mon", "exercise": "Pushups", "sets": 3, "reps": "15"}]}

    assert client.post(f"/api/members/{mid}/workout-plans", headers=th, json=plan).status_code == 403
    assert client.post("/api/trainer-assignments", headers=owner,
                       json={"member_id": mid, "trainer_id": trainer_id}).status_code == 201
    assert [m["id"] for m in client.get("/api/trainers/me/members", headers=th).json()] == [mid]

    wp = client.post(f"/api/members/{mid}/workout-plans", headers=th, json=plan)
    assert wp.status_code == 201
    wp = wp.json()
    assert [i["exercise"] for i in wp["items"]] == ["Bench press", "Pushups"]
    assert client.post(f"/api/members/{other}/workout-plans", headers=th, json=plan).status_code == 403

    plan["items"] = plan["items"][:1]
    upd = client.put(f"/api/workout-plans/{wp['id']}", headers=th, json=plan).json()
    assert len(upd["items"]) == 1

    diet = client.post(f"/api/members/{mid}/diet-plans", headers=th, json={
        "title": "Lean bulk", "meals": [{"time": "08:00", "name": "Breakfast", "items": "Oats, eggs"}]})
    assert diet.status_code == 201

    # member reads own plans, cannot read another member's
    assert [p["title"] for p in client.get("/api/me/workout-plans", headers=mh).json()] == ["Push/Pull/Legs"]
    assert client.get("/api/me/diet-plans", headers=mh).json()[0]["meals"][0]["name"] == "Breakfast"
    assert client.get(f"/api/members/{other}/workout-plans", headers=mh).status_code == 404
    # member cannot write plans
    assert client.post(f"/api/members/{mid}/workout-plans", headers=mh, json=plan).status_code == 403


def test_reassigning_trainer_ends_old_assignment(client, owner, trainer_id):
    mid, _ = member_with_login(client, owner, "9740000001")
    r = client.post("/api/staff", headers=owner, json={"login_id": "trainer2", "name": "T2", "role": "trainer"})
    t2 = r.json()["staff"]["id"]
    client.post("/api/trainer-assignments", headers=owner, json={"member_id": mid, "trainer_id": trainer_id})
    client.post("/api/trainer-assignments", headers=owner, json={"member_id": mid, "trainer_id": t2})
    assert client.get("/api/trainers/me/members", headers=auth(client, "trainer")).json() == []
    assert client.post("/api/trainer-assignments", headers=owner, json={
        "member_id": mid, "trainer_id": mid}).status_code == 400


def test_measurements_and_bmi(client, owner):
    mid, mh = member_with_login(client, owner, "9750000001")
    r = client.post("/api/me/measurements", headers=mh, json={"weight_kg": 72.5, "height_cm": 175})
    assert r.status_code == 201 and r.json()["bmi"] == 23.7
    assert client.post("/api/me/measurements", headers=mh, json={}).status_code == 400
    client.post(f"/api/members/{mid}/measurements", headers=owner,
                json={"weight_kg": 71, "waist_cm": 82, "measured_on": "2026-01-15"})
    series = client.get("/api/me/measurements", headers=mh).json()
    assert [m["weight_kg"] for m in series] == [71, 72.5]  # oldest first for charts
    assert client.post("/api/me/measurements", headers=mh, json={"weight_kg": 900}).status_code == 422
