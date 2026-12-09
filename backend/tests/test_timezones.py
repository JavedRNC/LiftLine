"""Times survive a round trip with their real instant, on SQLite and Postgres alike."""
from datetime import datetime, timedelta, timezone

from conftest import auth

IST = timezone(timedelta(hours=5, minutes=30))


def test_class_time_round_trips_as_the_same_instant(client):
    owner = auth(client, "owner")
    start = (datetime.now(IST) + timedelta(days=2)).replace(hour=18, minute=30, second=0, microsecond=0)
    r = client.post("/api/classes", headers=owner, json={
        "title": "Evening HIIT", "starts_at": start.isoformat(), "ends_at": (start + timedelta(hours=1)).isoformat(),
        "capacity": 10})
    assert r.status_code == 201, r.text
    got = [c for c in client.get("/api/classes", headers=owner).json() if c["title"] == "Evening HIIT"][0]
    back = datetime.fromisoformat(got["starts_at"])
    assert back.tzinfo is not None, "times must carry their zone so apps show the right local time"
    assert back == start
    assert back.astimezone(IST).hour == 18 and back.astimezone(IST).minute == 30


def test_checkin_time_has_zone(client):
    desk = auth(client, "desk")
    owner = auth(client, "owner")
    m = client.post("/api/members", headers=owner, json={"name": "Tz Test", "phone": "5512345678"}).json()["member"]
    plan = client.get("/api/plans", headers=owner).json()[1]
    ms = client.post("/api/memberships", headers=owner, json={"member_id": m["id"], "plan_id": plan["id"]}).json()
    client.post("/api/payments", headers=owner, json={"membership_id": ms["id"], "method": "cash", "amount_paise": ms["amount_due_paise"]})
    ci = client.post("/api/checkins", headers=desk, json={"member_id": m["id"], "method": "manual"}).json()
    at = datetime.fromisoformat(ci["at"])
    assert at.tzinfo is not None and abs((datetime.now(timezone.utc) - at).total_seconds()) < 120
