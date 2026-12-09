import os

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.ratelimit import login_limiter

DEMO_PW = "DemoPass123!"
ROOT_PW = "RootPass123!"


PG_URL = os.environ.get("TEST_DATABASE_URL")  # set in CI to run the suite on real Postgres


@pytest.fixture
def client(tmp_path, monkeypatch):
    if PG_URL:
        from sqlalchemy import create_engine, text
        from app.db import normalize_url
        eng = create_engine(normalize_url(PG_URL))
        with eng.begin() as conn:  # fresh schema per test
            conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
        eng.dispose()
    env = {
        "ENV": "test",
        "DATABASE_URL": PG_URL or f"sqlite:///{tmp_path / 'test.db'}",
        "BCRYPT_ROUNDS_USER": "4",  # fast hashing in tests only
        "BCRYPT_ROUNDS_TEMP": "4",
        "SUPERADMIN_LOGIN": "root",
        "SUPERADMIN_PASSWORD": ROOT_PW,
        "SEED_DEMO": "true",
        "DEMO_PASSWORD": DEMO_PW,
        "DEMO_SHOWCASE": "false",  # tests use the small fixed demo gym; test_showcase builds its own
        "CORS_ORIGINS": "http://localhost:3000",
        "CRON_TOKEN": "cron-test-token",
        "TRUST_PROXY": "true",  # tests exercise the proxy path
        "PUBLIC_BASE_URL": "https://api.liftline.test",
    }
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    login_limiter.reset()
    from app.main import create_app

    from app import db as dbmod

    with TestClient(create_app()) as c:
        yield c
    dbmod.engine.dispose()
    get_settings.cache_clear()


def login(client, login_id, password=DEMO_PW, gym_code="demo", **headers):
    body = {"login_id": login_id, "password": password}
    if gym_code:
        body["gym_code"] = gym_code
    return client.post("/api/auth/login", json=body, headers=headers)


def auth(client, login_id, password=DEMO_PW, gym_code="demo") -> dict:
    r = login(client, login_id, password, gym_code)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def root(client) -> dict:
    """Super admin, with the first-login password change done."""
    h = auth(client, "root", ROOT_PW, gym_code=None)
    r = client.post("/api/auth/password", headers=h,
                    json={"current_password": ROOT_PW, "new_password": "RootChanged123!"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def owner(client) -> dict:
    return auth(client, "owner")


@pytest.fixture
def desk(client) -> dict:
    return auth(client, "desk")


def plan_id(client, headers, name="Monthly") -> int:
    plans = client.get("/api/plans", headers=headers).json()
    return next(p["id"] for p in plans if p["name"] == name)


def new_member(client, headers, phone="9876500001", name="Ravi Kumar", **extra) -> dict:
    r = client.post("/api/members", headers=headers, json={"name": name, "phone": phone, **extra})
    assert r.status_code == 201, r.text
    return r.json()


def activate(client, headers, member_id, plan="Monthly") -> dict:
    ms = client.post("/api/memberships", headers=headers,
                     json={"member_id": member_id, "plan_id": plan_id(client, headers, plan)})
    assert ms.status_code == 201, ms.text
    ms = ms.json()
    pay = client.post("/api/payments", headers=headers,
                      json={"membership_id": ms["id"], "method": "cash",
                            "amount_paise": ms["amount_due_paise"]})
    assert pay.status_code == 201, pay.text
    return {"membership": ms, "payment": pay.json()}


def gym_today():
    from datetime import datetime
    from zoneinfo import ZoneInfo
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


def first_login(client, login_id, temp, new="ChangedPass123", gym_code="demo") -> dict:
    h = auth(client, login_id, temp, gym_code=gym_code)
    r = client.post("/api/auth/password", headers=h,
                    json={"current_password": temp, "new_password": new})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
