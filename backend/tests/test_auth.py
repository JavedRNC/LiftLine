from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.config import DEV_SECRET, Settings
from conftest import DEMO_PW, auth, login


def test_login_ok_returns_token(client):
    r = login(client, "owner")
    assert r.status_code == 200
    body = r.json()
    assert body["role"] == "owner" and body["must_change_password"] is False


def test_bad_password_and_unknown_user_look_identical(client):
    a = login(client, "owner", "wrong-password")
    b = login(client, "nobody-here", "wrong-password")
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json() == {"detail": "Invalid credentials"}


def test_same_login_id_in_other_gym_does_not_match(client):
    assert login(client, "owner", gym_code="other-gym").status_code == 401


def test_me_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401


def test_must_change_password_gate_and_stamp_invalidation(client, owner):
    r = client.post("/api/members", headers=owner,
                    json={"name": "New Person", "phone": "9000000009"})
    temp = r.json()["temp_password"]
    h = auth(client, "9000000009", temp)

    me = client.get("/api/auth/me", headers=h)
    assert me.status_code == 200 and me.json()["must_change_password"] is True
    assert client.get("/api/members/me", headers=h).status_code == 403  # blocked until changed

    r = client.post("/api/auth/password", headers=h,
                    json={"current_password": temp, "new_password": "MyOwnPass123"})
    assert r.status_code == 200
    new_h = {"Authorization": f"Bearer {r.json()['access_token']}"}

    assert client.get("/api/auth/me", headers=h).status_code == 401  # old token dead
    assert client.get("/api/members/me", headers=new_h).status_code == 200


def test_password_change_requires_current(client, owner):
    r = client.post("/api/auth/password", headers=owner,
                    json={"current_password": "nope", "new_password": "Whatever123"})
    assert r.status_code == 400


def test_alg_none_and_wrong_key_rejected(client, owner):
    me = client.get("/api/auth/me", headers=owner).json()
    claims = {"sub": str(me["id"]), "ps": "x", "exp": datetime.now(timezone.utc) + timedelta(hours=1)}
    none_tok = jwt.encode(claims, key=None, algorithm="none")
    forged = jwt.encode(claims, "attacker-key-attacker-key-attacker-key", algorithm="HS256")
    for tok in (none_tok, forged):
        assert client.get("/api/auth/me",
                          headers={"Authorization": f"Bearer {tok}"}).status_code == 401


def test_expired_token_rejected(client, owner):
    me = client.get("/api/auth/me", headers=owner).json()
    tok = jwt.encode({"sub": str(me["id"]), "ps": "x",
                      "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
                     DEV_SECRET, algorithm="HS256")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401


def test_account_ip_limit_blocks_even_correct_password(client):
    for _ in range(5):
        assert login(client, "owner", "bad-pass").status_code == 401
    assert login(client, "owner", DEMO_PW).status_code == 429


def test_spoofed_forwarded_headers_do_not_bypass_ip_limit(client):
    # Attacker rotates the LEFT part of X-Forwarded-For and CF-Connecting-IP; the proxy-appended
    # last hop stays the same, so the per-IP limit (30/5min) still bites.
    codes = []
    for i in range(32):
        codes.append(login(client, f"user{i}", "x",
                           **{"X-Forwarded-For": f"10.0.0.{i}, 203.0.113.7",
                              "CF-Connecting-IP": f"10.9.9.{i}"}).status_code)
    assert codes[-1] == 429


def test_db_lockout_after_repeated_failures(client):
    from app.ratelimit import login_limiter
    for _ in range(10):
        login_limiter.reset()  # simulate many instances / IPs: only the DB lock remains
        login(client, "desk", "bad-pass")
    login_limiter.reset()
    assert login(client, "desk", DEMO_PW).status_code == 429


def test_suspended_gym_blocks_login_and_tokens(client, root, owner):
    gyms = client.get("/api/admin/gyms", headers=root).json()
    demo = next(g for g in gyms if g["code"] == "demo")
    assert client.patch(f"/api/admin/gyms/{demo['id']}", headers=root,
                        json={"suspended": True}).status_code == 200
    assert client.get("/api/auth/me", headers=owner).status_code == 403
    assert login(client, "owner").status_code == 403


def test_prod_refuses_unsafe_secret():
    with pytest.raises(RuntimeError):
        Settings(env="prod", database_url="postgresql://x/y").validate_runtime()
    with pytest.raises(RuntimeError):
        Settings(env="prod", secret_key="s" * 40, database_url="sqlite:///x").validate_runtime()
    ok = dict(env="prod", secret_key="s" * 40, database_url="postgresql://x/y",
              encryption_key="k", public_base_url="https://api.example.in")
    Settings(**ok).validate_runtime()
    with pytest.raises(RuntimeError):
        Settings(**{**ok, "encryption_key": None}).validate_runtime()
    with pytest.raises(RuntimeError):
        Settings(**{**ok, "public_base_url": "http://api.example.in"}).validate_runtime()
