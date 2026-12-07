"""Gym default theme: owner sets it, everyone in the gym reads it, bad values are rejected."""
from conftest import auth, first_login, new_member


def test_owner_sets_default_theme_members_see_it(client):
    owner = auth(client, "owner")
    r = client.put("/api/gym", headers=owner, json={"branding": {"theme": "midnight", "primary_color": "#112233"}})
    assert r.status_code == 200, r.text
    assert r.json()["branding"] == {"theme": "midnight", "primary_color": "#112233"}

    m = new_member(client, owner, phone="9876511111")
    mh = first_login(client, "9876511111", m["temp_password"])
    assert client.get("/api/gym", headers=mh).json()["branding"]["theme"] == "midnight"

    # changing only the theme keeps the colour; clearing it goes back to the app default
    client.put("/api/gym", headers=owner, json={"branding": {"theme": "ocean"}})
    assert client.get("/api/gym", headers=owner).json()["branding"] == {"theme": "ocean", "primary_color": "#112233"}
    client.put("/api/gym", headers=owner, json={"branding": {"theme": None}})
    assert client.get("/api/gym", headers=owner).json()["branding"]["theme"] is None


def test_theme_rejects_unknown_and_non_owner(client):
    owner = auth(client, "owner")
    for bad in ["neon", "<script>", "", 5, {"x": 1}]:
        r = client.put("/api/gym", headers=owner, json={"branding": {"theme": bad}})
        assert r.status_code == 422, bad
    assert client.put("/api/gym", headers=owner, json={"branding": {"font": "x"}}).status_code == 422
    for who in ("manager", "desk", "trainer"):
        r = client.put("/api/gym", headers=auth(client, who), json={"branding": {"theme": "rose"}})
        assert r.status_code == 403, who
