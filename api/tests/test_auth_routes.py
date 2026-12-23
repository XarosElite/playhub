"""The auth dependency, /auth/me and /users/ (who can sign in and how they're recorded)."""
import jwt
import pytest

import app.internal.auth as auth
from app.internal import sessions
from app.models.users import User
from tests.conftest import AUTH_ENV

SECRET = AUTH_ENV["SESSION_SECRET"]


PROTECTED_ROUTES = [
    ("GET", "/auth/me"),
    ("GET", "/users/"),
    ("GET", "/servers/"),
    ("GET", "/servers/games"),
    ("GET", "/servers/mc1"),
    ("DELETE", "/servers/mc1"),
    ("POST", "/servers/create"),
    ("POST", "/servers/mc1"),
    ("GET", "/servers/mc1/settings"),
    ("PUT", "/servers/mc1/settings"),
    ("GET", "/servers/mc1/activity"),
    ("GET", "/servers/mc1/shares"),
    ("PUT", "/servers/mc1/shares"),
    ("GET", "/job/job-1"),
    ("GET", "/sys/info"),
    ("GET", "/sys/ip"),
    ("GET", "/sys/"),
]
PUBLIC_ROUTES = {
    ("GET", "/auth/config"),
    ("GET", "/auth/login/{provider}"),
    ("GET", "/auth/callback/{provider}"),
    ("POST", "/auth/logout"),
}


class TestEveryRouteNeedsASession:
    @pytest.mark.parametrize("method, path", PROTECTED_ROUTES)
    def test_without_a_session(self, client, method, path):
        response = client.request(method, path, json={})
        assert response.status_code == 401
        assert response.json()["detail"] == "Not signed in"

    @pytest.mark.parametrize("method, path", PROTECTED_ROUTES)
    def test_with_a_forged_session(self, client, method, path):
        response = client.request(method, path, json={}, headers={"Cookie": "playhub_session=forged"})
        assert response.status_code == 401
        assert response.json()["detail"] == "Invalid or expired session"

    @pytest.mark.parametrize("method, path", PROTECTED_ROUTES)
    def test_not_configured(self, client, alice, monkeypatch, method, path):
        monkeypatch.setattr(auth, "settings", None)
        for headers in ({}, alice.headers):
            assert client.request(method, path, json={}, headers=headers).status_code == 503

    def test_every_http_route_is_covered(self, app):
        """Fails when a route is added without being listed above (so its auth gets tested)."""
        routes = {
            (method.upper(), path)
            for path, operations in app.openapi()["paths"].items()
            for method in operations
        }
        listed = {(m, p.replace("mc1", "{server_id}").replace("job-1", "{job_id}")) for m, p in PROTECTED_ROUTES}
        assert routes == listed | PUBLIC_ROUTES


class TestAuthDependency:
    def test_bearer_tokens_and_query_strings_are_ignored(self, client, alice):
        assert client.get("/auth/me", headers={"Authorization": f"Bearer {alice.token}"}).status_code == 401
        assert client.get(f"/auth/me?playhub_session={alice.token}").status_code == 401

    def test_expired(self, client, make_user):
        response = client.get("/auth/me", headers=make_user("uid-x", expires_in=-1).headers)
        assert response.status_code == 401

    @pytest.mark.parametrize("change", [
        {"secret": "another-session-secret-0123456789abcdef"},
        {"cookie": sessions.LOGIN_COOKIE},  # a sign-in cookie is not a session
    ])
    def test_tokens_signed_for_something_else(self, client, change):
        claims = {"sub": "u", "idp": "google", "email": None, "email_verified": False, "name": None, "picture": None}
        args = {"cookie": sessions.SESSION_COOKIE, "claims": claims, "secret": SECRET, "ttl": 60}
        good, bad = sessions.sign(**args), sessions.sign(**{**args, **change})
        assert client.get("/auth/me", headers={"Cookie": f"playhub_session={good}"}).status_code == 200
        assert client.get("/auth/me", headers={"Cookie": f"playhub_session={bad}"}).status_code == 401

    def test_unsigned_session(self, client):
        token = jwt.encode({"sub": "u", "idp": "google", "aud": "playhub_session", "iat": 0, "exp": 9999999999},
                           None, algorithm="none")
        assert client.get("/auth/me", headers={"Cookie": f"playhub_session={token}"}).status_code == 401

    def test_removing_a_provider_ends_its_sessions(self, client, alice, monkeypatch):
        monkeypatch.setattr(auth, "settings", auth.load_settings({**AUTH_ENV, "OIDC_PROVIDERS": "authentik"}))
        assert client.get("/auth/me", headers=alice.headers).status_code == 401

    def test_allowlist_applies_to_existing_sessions(self, client, alice, bob, monkeypatch):
        assert client.get("/auth/me", headers=bob.headers).status_code == 200
        monkeypatch.setattr(auth, "ALLOWED_EMAILS", {"alice@example.com"})
        assert client.get("/auth/me", headers=alice.headers).status_code == 200
        response = client.get("/auth/me", headers=bob.headers)
        assert response.status_code == 403
        assert response.json()["detail"] == "This account is not allowed to access PlayHub"

    @pytest.mark.parametrize("email, verified, allowed", [
        ("ALICE@Example.com", True, True),
        ("alice@example.com", False, False),
        ("", False, False),
        ("mike@example.com", True, True),
        ("mi\u212ae@example.com", True, False),  # Kelvin sign: str.lower() would turn it into "k"
    ])
    def test_allowlist_matching(self, client, make_user, monkeypatch, email, verified, allowed):
        monkeypatch.setattr(auth, "ALLOWED_EMAILS", {"alice@example.com", "mike@example.com"})
        person = make_user("uid-x", email=email, email_verified=verified)
        assert client.get("/auth/me", headers=person.headers).status_code == (200 if allowed else 403)

    def test_rejected_users_are_not_recorded(self, client, bob, db, monkeypatch):
        monkeypatch.setattr(auth, "ALLOWED_EMAILS", {"alice@example.com"})
        client.get("/auth/me", headers=bob.headers)
        assert db.get(User, bob.uid) is None


class TestOriginCheck:
    @pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "PATCH"])
    @pytest.mark.parametrize("origin", [
        "https://evil.example",
        "https://other.example.test",  # a sibling subdomain, so SameSite=Lax cookies are sent
        "http://playhub.example.test",
        "https://playhub.example.test:8443",
        "https://playhub.example.test.evil.example",
        "null",
        "",
    ])
    def test_unsafe_methods_from_elsewhere(self, client, alice, running_server, method, origin):
        response = client.request(method, "/servers/mc1", headers={**alice.headers, "Origin": origin})
        assert response.status_code == 403
        assert response.json() == {"detail": "Cross-origin requests are not allowed"}

    @pytest.mark.parametrize("origin", [{}, {"Origin": "https://playhub.example.test"}])
    def test_own_origin_or_none(self, client, alice, origin):
        response = client.put("/servers/nope/shares", json={"user_ids": []}, headers={**alice.headers, **origin})
        assert response.status_code == 404

    def test_a_second_origin_header_does_not_help(self, client, alice):
        headers = [("Cookie", alice.headers["Cookie"]), ("Origin", "https://playhub.example.test"),
                   ("Origin", "https://evil.example")]
        assert client.post("/auth/logout", headers=headers).status_code == 403

    def test_safe_methods_are_not_checked(self, client, alice):
        assert client.get("/auth/me", headers={**alice.headers, "Origin": "https://evil.example"}).status_code == 200


class TestMe:
    def test_returns_the_signed_in_user(self, client, make_user):
        person = make_user("uid-x", name="Xavier", email="x@example.com", picture="https://example.com/x.png")
        response = client.get("/auth/me", headers=person.headers)
        assert response.status_code == 200
        assert response.json() == {"msg": {
            "uid": "uid-x", "email": "x@example.com", "name": "Xavier", "picture": "https://example.com/x.png",
        }}

    def test_signing_in_adds_the_user_to_the_directory(self, client, alice, db):
        client.get("/auth/me", headers=alice.headers)
        row = db.get(User, alice.uid)
        assert (row.email, row.name) == ("alice@example.com", "Alice")
        assert row.created is not None and row.last_seen is not None


class TestUserDirectory:
    def test_lists_everyone_else_who_has_signed_in(self, client, alice, bob, carol):
        for person in (bob, carol, alice):
            client.get("/auth/me", headers=person.headers)
        response = client.get("/users/", headers=alice.headers)
        assert response.status_code == 200
        assert [u["uid"] for u in response.json()["msg"]] == [bob.uid, carol.uid]
        assert response.json()["msg"][0] == {
            "uid": bob.uid, "name": "Bob", "email": "bob@example.com", "picture": None,
        }

    def test_people_who_never_signed_in_are_not_listed(self, client, alice, bob):
        client.get("/auth/me", headers=alice.headers)
        assert client.get("/users/", headers=alice.headers).json()["msg"] == []

    def test_sorted_by_name_then_email(self, client, alice, make_user):
        people = [
            make_user("u1", name="Zed", email="z@example.com"),
            make_user("u2", name="Amy", email="b@example.com"),
            make_user("u3", name="Amy", email="a@example.com"),
        ]
        for person in people:
            client.get("/auth/me", headers=person.headers)
        listed = client.get("/users/", headers=alice.headers).json()["msg"]
        assert [u["uid"] for u in listed] == ["u3", "u2", "u1"]

    def test_any_request_records_the_user_not_just_me(self, client, alice, bob):
        client.get("/servers/", headers=bob.headers)
        assert [u["uid"] for u in client.get("/users/", headers=alice.headers).json()["msg"]] == [bob.uid]
