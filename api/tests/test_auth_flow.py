"""Signing in through a (fake) OpenID Connect provider: /auth/config, /login, /callback and /logout."""
import base64
import hashlib
import hmac
import json
import time
from urllib.parse import parse_qs, urlsplit

import jwt
import pytest
import requests
from cryptography.hazmat.primitives import serialization
from fastapi.testclient import TestClient

import app.internal.auth as auth
import app.internal.oidc as oidc
import app.routers.auth as auth_routes
from app.internal import sessions
from app.models.users import User, UserIdentity
from tests.conftest import AUTH_ENV
from tests.fake_oidc import ROGUE_KEY, SIGNING_KEY, FakeProvider, json_response, jwk

PUBLIC_URL = AUTH_ENV["PUBLIC_URL"]


@pytest.fixture
def google():
    return FakeProvider("https://accounts.google.com", "google-client", "google-secret")


@pytest.fixture
def authentik():
    return FakeProvider(AUTH_ENV["OIDC_AUTHENTIK_ISSUER"], "authentik-client", "authentik-secret")


@pytest.fixture(autouse=True)
def network(google, authentik, monkeypatch):
    def request(method, url, **kwargs):
        for provider in (google, authentik):
            if provider.owns(url):
                return provider.handle(method, url, **kwargs)
        pytest.fail(f"unexpected request to {url}")
    monkeypatch.setattr(oidc.requests, "request", request)


@pytest.fixture
def configure(monkeypatch):
    def configure(**env):
        monkeypatch.setattr(auth, "settings", auth.load_settings({**AUTH_ENV, **env}))
    return configure


@pytest.fixture
def browser(app):
    """Keeps cookies and talks to the public URL, like a browser. Doesn't follow redirects."""
    with TestClient(app, base_url=PUBLIC_URL, follow_redirects=False) as client:
        yield client


@pytest.fixture
def sign_in(browser, google):
    def sign_in(provider=google, id="google", next=None):
        start = browser.get(f"/api/auth/login/{id}", params={"next": next} if next else {})
        assert start.status_code == 302, start.text
        params = provider.authorize(start.headers["location"])
        return browser.get(f"/api/auth/callback/{id}", params=params)
    return sign_in


def assert_failed(response, error="failed"):
    assert response.status_code == 302
    assert response.headers["location"] == f"/login?error={error}"
    assert sessions.SESSION_COOKIE not in response.cookies


def cookie_header(response, name):
    return next(h for h in response.headers.get_list("set-cookie") if h.startswith(f"{name}="))


class TestConfig:
    def test_lists_the_providers(self, client):
        assert client.get("/auth/config").json() == {"msg": {"configured": True, "providers": [
            {"id": "google", "name": "Google"}, {"id": "authentik", "name": "Asgard"},
        ]}}

    def test_not_configured(self, client, monkeypatch):
        monkeypatch.setattr(auth, "settings", None)
        assert client.get("/auth/config").json() == {"msg": {"configured": False, "providers": []}}
        for path in ("/auth/login/google", "/auth/callback/google", "/auth/me"):
            assert client.get(path, follow_redirects=False).status_code == 503

    def test_unknown_provider(self, client):
        assert client.get("/auth/login/github").status_code == 404
        assert client.get("/auth/callback/github").status_code == 404


class TestSignIn:
    def test_redirects_to_the_provider(self, browser):
        response = browser.get("/api/auth/login/google")
        url = urlsplit(response.headers["location"])
        query = parse_qs(url.query)
        assert f"{url.scheme}://{url.netloc}{url.path}" == "https://accounts.google.com/authorize"
        assert query["redirect_uri"] == [f"{PUBLIC_URL}/api/auth/callback/google"]
        assert query["scope"] == ["openid email profile"]
        assert "google-secret" not in response.headers["location"]
        header = cookie_header(response, "playhub_login")
        for attribute in ("HttpOnly", "Secure", "SameSite=lax", "Path=/api/auth/callback", "Max-Age=600"):
            assert attribute in header
        assert response.headers["cache-control"] == "no-store"

    @pytest.mark.parametrize("provider, env, prompt", [
        ("google", {}, ["select_account"]),  # so someone who isn't allowed can pick another account
        ("google", {"OIDC_GOOGLE_PROMPT": "consent"}, ["consent"]),
        ("authentik", {}, None),
        ("authentik", {"OIDC_AUTHENTIK_PROMPT": "login"}, ["login"]),
    ])
    def test_prompt(self, browser, configure, provider, env, prompt):
        configure(**env)
        location = browser.get(f"/api/auth/login/{provider}").headers["location"]
        assert parse_qs(urlsplit(location).query).get("prompt") == prompt

    def test_happy_path(self, browser, sign_in, db):
        response = sign_in(next="/servers/mc1?tab=console&x=a%20b#end")
        assert response.status_code == 302
        assert response.headers["location"] == "/servers/mc1?tab=console&x=a%20b#end"
        header = cookie_header(response, "playhub_session") + ";"
        for attribute in ("HttpOnly;", "Secure;", "SameSite=lax;", "Path=/;", "Max-Age=43200;"):
            assert attribute in header
        assert "Domain" not in header
        assert browser.get("/api/auth/me").json() == {"msg": {
            "uid": "google:sub-1", "email": "alice@example.com", "name": "Alice", "picture": None,
        }}
        assert db.get(User, "google:sub-1").email == "alice@example.com"
        assert db.get(UserIdentity, ("google", "sub-1")).uid == "google:sub-1"

    def test_signing_in_again_is_the_same_user(self, browser, sign_in, google, db):
        sign_in()
        google.account["email"] = "new@example.com"
        sign_in()
        assert browser.get("/api/auth/me").json()["msg"]["uid"] == "google:sub-1"
        assert db.query(User).count() == 1

    def test_old_firebase_accounts_keep_their_user(self, browser, sign_in, db):
        db.add(User(uid="firebase-alice", email="Alice@example.com"))
        db.commit()
        sign_in()
        assert browser.get("/api/auth/me").json()["msg"]["uid"] == "firebase-alice"

    def test_unverified_emails_do_not_take_over_accounts(self, browser, sign_in, google, db):
        db.add(User(uid="firebase-alice", email="alice@example.com"))
        db.commit()
        google.account["email_verified"] = False
        sign_in()
        assert browser.get("/api/auth/me").json()["msg"]["uid"] == "google:sub-1"
        assert db.get(User, "google:sub-1").email is None

    def test_cookies_without_https(self, configure, app):
        configure(PUBLIC_URL="http://192.168.4.25:4201")
        with TestClient(app, base_url="http://192.168.4.25:4201", follow_redirects=False) as client:
            response = client.get("/api/auth/login/google")
        assert "Secure" not in cookie_header(response, "playhub_login")

    @pytest.mark.parametrize("configured", [
        "https://auth.example.test/application/o/playhub", "https://auth.example.test/application/o/playhub/",
    ])
    @pytest.mark.parametrize("actual", [
        "https://auth.example.test/application/o/playhub", "https://auth.example.test/application/o/playhub/",
    ])
    def test_a_trailing_slash_in_the_configured_issuer_does_not_matter(self, sign_in, authentik, configure,
                                                                       configured, actual):
        configure(OIDC_AUTHENTIK_ISSUER=configured)
        authentik.metadata["issuer"] = actual
        assert sign_in(authentik, "authentik").headers["location"] == "/"

    def test_large_profile_fields_do_not_break_the_cookie(self, browser, sign_in, google):
        google.account.update(name="\u00e9" * 5000, picture="data:image/svg+xml;base64," + "A" * 9000)
        response = sign_in()
        assert len(cookie_header(response, "playhub_session")) < 4096
        me = browser.get("/api/auth/me").json()["msg"]
        assert me["picture"] is None and me["name"] == "\u00e9" * 100

    def test_logout(self, browser, sign_in):
        sign_in()
        response = browser.post("/api/auth/logout", headers={"Origin": PUBLIC_URL})
        assert response.json() == {"msg": "signed out"}
        assert browser.get("/api/auth/me").status_code == 401
        assert browser.post("/api/auth/logout").status_code == 200  # already signed out

    def test_cross_origin_logout(self, browser, sign_in):
        sign_in()
        assert browser.post("/api/auth/logout", headers={"Origin": "https://evil.example"}).status_code == 403
        assert browser.get("/api/auth/me").status_code == 200


class TestTokenEndpointAuthentication:
    def token_request(self, google):
        return next(r for _, path, r in google.requests if path == "token")

    def test_post(self, sign_in, google):
        google.metadata["token_endpoint_auth_methods_supported"] = ["client_secret_post"]
        assert sign_in().headers["location"] == "/"
        assert "Authorization" not in self.token_request(google)["headers"]

    @pytest.mark.parametrize("methods", [None, ["client_secret_basic"]])
    def test_basic(self, sign_in, google, configure, methods):
        google.metadata["token_endpoint_auth_methods_supported"] = methods
        google.client_secret = "s:e%c r+t/"
        configure(OIDC_GOOGLE_CLIENT_SECRET=google.client_secret)
        assert sign_in().headers["location"] == "/"
        assert "client_secret" not in self.token_request(google)["data"]

    def test_public_client(self, sign_in, google, configure):
        google.client_secret = None
        configure(OIDC_GOOGLE_CLIENT_SECRET="")
        assert sign_in().headers["location"] == "/"
        assert "Authorization" not in self.token_request(google)["headers"]

    def test_unsupported(self, sign_in, google):
        google.metadata["token_endpoint_auth_methods_supported"] = ["private_key_jwt"]
        assert_failed(sign_in())


class TestCallbackRejections:
    """Everything that isn't the answer to a sign-in this browser just started."""

    @pytest.fixture
    def started(self, browser, google):
        return google.authorize(browser.get("/api/auth/login/google").headers["location"])

    @pytest.mark.parametrize("state", [None, "", "wrong", "\u00e9"])
    def test_bad_state(self, browser, started, google, state):
        params = {"code": started["code"], **({"state": state} if state is not None else {})}
        assert_failed(browser.get("/api/auth/callback/google", params=params))
        assert google.count("token") == 0

    def test_no_sign_in_in_progress(self, browser, started):
        """e.g. an attacker sends someone their own callback link, to sign them in to the attacker's account."""
        browser.cookies.clear()
        assert_failed(browser.get("/api/auth/callback/google", params=started), "expired")

    def test_reused_callback(self, browser, started):
        assert browser.get("/api/auth/callback/google", params=started).headers["location"] == "/"
        assert_failed(browser.get("/api/auth/callback/google", params=started), "expired")

    def test_reused_code_and_cookie(self, browser, started):
        cookie = browser.cookies["playhub_login"]
        browser.get("/api/auth/callback/google", params=started)
        browser.cookies.clear()
        assert_failed(browser.get("/api/auth/callback/google", params=started,
                                  headers={"Cookie": f"playhub_login={cookie}"}))

    def test_one_attempt_per_sign_in(self, browser, started):
        browser.get("/api/auth/callback/google", params={**started, "state": "wrong"})
        assert_failed(browser.get("/api/auth/callback/google", params=started), "expired")

    def test_too_slow(self, browser, google, monkeypatch):
        monkeypatch.setattr(sessions, "LOGIN_TTL_SECONDS", -1)
        login = browser.get("/api/auth/login/google")
        params = google.authorize(login.headers["location"])
        cookie = cookie_header(login, "playhub_login").split(";")[0]
        assert_failed(browser.get("/api/auth/callback/google", params=params, headers={"Cookie": cookie}), "expired")

    def test_another_providers_callback(self, browser, authentik, google):
        """The sign-in cookie is bound to the provider it was made for."""
        login = browser.get("/api/auth/login/google")
        params = google.authorize(login.headers["location"])
        assert_failed(browser.get("/api/auth/callback/authentik", params=params))
        assert authentik.count("token") == 0

    def test_a_session_is_not_a_sign_in_in_progress(self, browser, started, alice):
        browser.cookies.clear()
        response = browser.get("/api/auth/callback/google", params=started,
                               headers={"Cookie": f"playhub_login={alice.token}"})
        assert_failed(response, "expired")

    @pytest.mark.parametrize("error, expected", [("access_denied", "access_denied"), ("server_error", "failed")])
    def test_provider_errors(self, browser, started, error, expected):
        response = browser.get("/api/auth/callback/google", params={"error": error, "state": started["state"]})
        assert_failed(response, expected)

    def test_no_code(self, browser, started):
        assert_failed(browser.get("/api/auth/callback/google", params={"state": started["state"]}))


def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def rs256(key, **header):
    return lambda claims: jwt.encode(claims, key, algorithm="RS256", headers=header)


def unsigned(claims):
    return jwt.encode(claims, None, algorithm="none", headers={"kid": "k1"})


def hs256(secret):
    """Built by hand: PyJWT refuses to use a public key as an HMAC secret."""
    def sign(claims):
        body = b64(b'{"alg": "HS256", "kid": "k1"}') + "." + b64(json.dumps(claims).encode())
        return body + "." + b64(hmac.new(secret, body.encode(), hashlib.sha256).digest())
    return sign


def tampered(claims):
    header, _, signature = rs256(SIGNING_KEY, kid="k1")(claims).split(".")
    return f"{header}.{b64(json.dumps({**claims, 'sub': 'someone-else'}).encode())}.{signature}"


PUBLIC_PEM = SIGNING_KEY.public_key().public_bytes(
    serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)


class TestIdTokenRejections:
    @pytest.mark.parametrize("claims", [
        {"iss": "https://evil.example"},
        {"iss": "https://accounts.google.com/"},
        {"iss": None},
        {"aud": "another-client"},
        {"aud": ["another-client"]},
        {"aud": None},
        {"aud": ["google-client", "another-client"]},  # no azp
        {"aud": ["google-client", "another-client"], "azp": "another-client"},
        {"azp": "another-client"},
        {"nonce": "wrong"},
        {"nonce": None},
        {"exp": int(time.time()) - 3600},
        {"exp": None},
        {"iat": int(time.time()) + 3600},
        {"iat": None},
        {"nbf": int(time.time()) + 3600},
        {"sub": None},
        {"sub": ""},
        {"sub": 12345},
        {"sub": "x" * 256},
    ], ids=lambda claims: json.dumps(claims)[:60])
    def test_claims(self, sign_in, google, db, claims):
        google.claims = claims
        assert_failed(sign_in())
        assert google.count("token") == 1
        assert db.query(User).count() == 0

    @pytest.mark.parametrize("sign", [
        unsigned,
        hs256(b"google-secret"),
        hs256(PUBLIC_PEM),
        tampered,
        rs256(ROGUE_KEY, kid="k1"),
        rs256(ROGUE_KEY, kid="unknown"),
        lambda claims: "garbage",
        lambda claims: None,
    ], ids=["none", "hs256-secret", "hs256-public-key", "tampered", "rogue-key", "unknown-kid", "garbage", "missing"])
    def test_signatures(self, sign_in, google, db, sign):
        google.sign = sign
        assert_failed(sign_in())
        assert google.count("token") == 1
        assert db.query(User).count() == 0

    def test_hs256_is_explained_in_the_log(self, sign_in, authentik, caplog):
        """Authentik's default until a signing key is chosen."""
        issued = []
        sign = hs256(b"authentik-secret")
        authentik.sign = lambda claims: issued.append(sign(claims)) or issued[-1]
        assert_failed(sign_in(authentik, "authentik"))
        assert "'HS256'" in caplog.text and "choose a signing key on the provider" in caplog.text
        assert issued[0] not in caplog.text and "access-1" not in caplog.text

    def test_symmetric_keys_in_the_jwks_are_ignored(self, sign_in, google):
        google.keys = [{"kty": "oct", "kid": "k1", "k": b64(b"x" * 32), "alg": "HS256"}]
        google.sign = hs256(b"x" * 32)
        assert_failed(sign_in())

    def test_encryption_keys_are_not_used_for_signatures(self, sign_in, google):
        google.keys = [jwk(SIGNING_KEY, "k1", use="enc")]
        assert_failed(sign_in())

    @pytest.mark.parametrize("claims, sign", [
        ({"aud": ["google-client", "other"], "azp": "google-client"}, rs256(SIGNING_KEY, kid="k1")),
        ({"exp": int(time.time()) + 1, "iat": int(time.time()) + 5}, rs256(SIGNING_KEY, kid="k1")),  # clock differences
        ({}, rs256(SIGNING_KEY)),  # no key ID, but the provider has only one key
    ], ids=["azp", "clock-skew", "no-kid"])
    def test_valid_variations(self, sign_in, google, claims, sign):
        google.claims, google.sign = claims, sign
        assert sign_in().headers["location"] == "/"


class TestDiscoveryAndKeys:
    def test_cached(self, sign_in, google):
        for _ in range(3):
            assert sign_in().headers["location"] == "/"
        assert google.count("openid-configuration") == 1
        assert google.count("jwks") == 1

    def test_key_rotation(self, sign_in, google, monkeypatch):
        sign_in()
        google.keys = [jwk(SIGNING_KEY, "k1"), jwk(ROGUE_KEY, "k2")]
        google.sign = rs256(ROGUE_KEY, kid="k2")
        assert_failed(sign_in())  # the keys were fetched moments ago
        assert google.count("jwks") == 1
        real = time.monotonic
        monkeypatch.setattr(oidc.time, "monotonic", lambda: real() + oidc.KEY_REFRESH_SECONDS)
        assert sign_in().headers["location"] == "/"
        assert google.count("jwks") == 2

    @pytest.mark.parametrize("change", [
        {"issuer": "https://evil.example"},
        {"issuer": "https://accounts.google.com//"},
        {"issuer": None},
        {"token_endpoint": None},
        {"token_endpoint": "http://accounts.google.com/token"},  # downgrade
        {"jwks_uri": "file:///etc/passwd"},
    ], ids=str)
    def test_bad_discovery_documents(self, browser, google, change):
        google.metadata.update(change)
        assert_failed(browser.get("/api/auth/login/google"))

    @pytest.mark.parametrize("response", [
        requests.ConnectionError("down"), requests.Timeout("slow"), json_response({}, 500),
        json_response(b"<html>"), json_response(["list"]), json_response({}, 302),
    ], ids=["down", "slow", "500", "html", "list", "redirect"])
    @pytest.mark.parametrize("endpoint", ["openid-configuration", "jwks", "token"])
    def test_provider_trouble(self, browser, sign_in, google, endpoint, response):
        google.responses[endpoint] = response
        if endpoint == "openid-configuration":
            assert_failed(browser.get("/api/auth/login/google"))
        else:
            assert_failed(sign_in())

    def test_an_outage_is_not_hammered_and_recovers(self, browser, google, monkeypatch):
        google.responses["openid-configuration"] = requests.Timeout("slow")
        for _ in range(3):
            assert_failed(browser.get("/api/auth/login/google"))
        assert google.count("openid-configuration") == 1
        google.responses.clear()
        real = time.monotonic
        monkeypatch.setattr(oidc.time, "monotonic", lambda: real() + oidc.FAILURE_BACKOFF_SECONDS)
        assert browser.get("/api/auth/login/google").headers["location"].startswith("https://accounts.google.com/")

    def test_secrets_are_not_logged(self, sign_in, google, caplog):
        google.responses["token"] = json_response({"error": "invalid_client"}, 401)
        sign_in()
        assert "invalid_client" in caplog.text
        assert "google-secret" not in caplog.text
        assert "google-secret" not in repr(auth.settings)
        assert AUTH_ENV["SESSION_SECRET"] not in repr(auth.settings)


class TestUserinfo:
    def test_supplies_a_missing_email(self, browser, sign_in, google):
        google.claims = {"email": None, "email_verified": None}
        google.userinfo = {"sub": "sub-1", "email": "info@example.com", "email_verified": True}
        sign_in()
        me = browser.get("/api/auth/me").json()["msg"]
        assert (me["email"], me["name"]) == ("info@example.com", "Alice")

    def test_not_asked_when_the_id_token_has_the_email(self, sign_in, google):
        sign_in()
        assert google.count("userinfo") == 0

    @pytest.mark.parametrize("sub", ["someone-else", None])
    def test_about_someone_else(self, sign_in, google, db, sub):
        google.claims = {"email": None}
        google.userinfo = {"sub": sub, "email": "victim@example.com", "email_verified": True}
        assert_failed(sign_in())
        assert db.query(User).count() == 0

    def test_the_id_token_does_not_vouch_for_the_userinfo_email(self, sign_in, google, db):
        google.claims = {"email": None, "email_verified": True}
        google.userinfo = {"sub": "sub-1", "email": "victim@example.com"}
        sign_in()
        assert db.get(User, "google:sub-1").email is None

    def test_failure_fails_the_sign_in(self, sign_in, google, db):
        """Going on without the email could give someone a second, unlinked account for good."""
        google.claims = {"email": None}
        google.responses["userinfo"] = requests.Timeout("slow")
        assert_failed(sign_in())
        assert db.query(UserIdentity).count() == 0

    def test_no_endpoint(self, browser, sign_in, google):
        google.claims = {"email": None}
        del google.metadata["userinfo_endpoint"]
        sign_in()
        assert browser.get("/api/auth/me").json()["msg"]["email"] is None


class TestAllowlist:
    @pytest.fixture(autouse=True)
    def allowlist(self, monkeypatch):
        monkeypatch.setattr(auth, "ALLOWED_EMAILS", {"alice@example.com"})

    def test_listed(self, browser, sign_in):
        assert sign_in().headers["location"] == "/"
        assert browser.get("/api/auth/me").status_code == 200

    @pytest.mark.parametrize("claims, error", [
        ({"email": "bob@example.com"}, "not_allowed"),
        ({"email_verified": False}, "email_unverified"),
        ({"email_verified": None}, "email_unverified"),
        ({"email_verified": "false"}, "email_unverified"),
        ({"email_verified": 1}, "email_unverified"),
    ], ids=str)
    def test_kept_out(self, sign_in, google, db, claims, error):
        google.claims = claims
        assert_failed(sign_in(), error)
        assert db.query(User).count() == 0

    def test_unverified_email_is_explained_in_the_log(self, sign_in, authentik, caplog):
        """Authentik sends email_verified: false by default."""
        authentik.account["email_verified"] = False
        assert_failed(sign_in(authentik, "authentik"), "email_unverified")
        assert "OIDC_AUTHENTIK_TRUST_EMAIL=true" in caplog.text

    def test_trusted_provider(self, browser, sign_in, authentik, configure):
        authentik.account["email_verified"] = False
        assert_failed(sign_in(authentik, "authentik"), "email_unverified")
        configure(OIDC_AUTHENTIK_TRUST_EMAIL="true")
        assert sign_in(authentik, "authentik").headers["location"] == "/"
        assert browser.get("/api/auth/me").status_code == 200


class TestNext:
    @pytest.mark.parametrize("next, expected", [
        ("/", "/"),
        ("/server/x?tab=console", "/server/x?tab=console"),
        ("/a?b=https://x.example/&c=//d#e", "/a?b=https://x.example/&c=//d#e"),
        ("//evil.example", "/"),
        ("//evil.example?tab=console", "/"),
        ("///evil.example", "/"),
        ("/\\evil.example", "/"),
        ("\\\\evil.example", "/"),
        ("/\t/evil.example", "/"),
        ("/\n/evil.example", "/"),
        ("/\r\nSet-Cookie: a=b", "/"),
        (" //evil.example", "/"),
        ("https://evil.example", "/"),
        ("javascript:alert(1)", "/"),
        ("evil.example", "/"),
        ("@evil.example", "/"),
        ("?tab=console", "/"),
        ("", "/"),
        (None, "/"),
        ("/" + "a" * 5000, "/"),
    ])
    def test_safe_next(self, next, expected):
        assert auth_routes.safe_next(next) == expected

    @pytest.mark.parametrize("next", ["//evil.example", "https://evil.example", "/\\evil.example", "/\t/evil.example"])
    def test_open_redirects(self, sign_in, next):
        assert sign_in(next=next).headers["location"] == "/"


class TestSeveralAddresses:
    """Google on the internet, Authentik on the LAN."""
    LAN = "http://playhub.lan.test"

    @pytest.fixture(autouse=True)
    def two_addresses(self, configure):
        configure(OIDC_AUTHENTIK_PUBLIC_URL=self.LAN, OIDC_GOOGLE_ALLOWED_EMAILS="Alice@example.com")

    @pytest.fixture
    def lan(self, app):
        with TestClient(app, base_url=self.LAN, follow_redirects=False) as client:
            yield client

    def sign_in_on_lan(self, lan, authentik):
        start = lan.get("/api/auth/login/authentik")
        return lan.get("/api/auth/callback/authentik", params=authentik.authorize(start.headers["location"]))

    def test_each_address_offers_its_own_providers(self, browser, lan):
        def offered(client):
            return [p["id"] for p in client.get("/api/auth/config").json()["msg"]["providers"]]
        assert offered(browser) == ["google"]
        assert offered(lan) == ["authentik"]

    def test_a_provider_only_works_at_its_address(self, browser, lan):
        for client, provider in ((browser, "authentik"), (lan, "google")):
            assert client.get(f"/api/auth/login/{provider}").status_code == 404
            assert client.get(f"/api/auth/callback/{provider}").status_code == 404

    def test_sign_in_at_both(self, browser, lan, sign_in, google, authentik):
        google.claims.update(email="alice@example.com", email_verified=True)
        response = sign_in()
        assert "secure" in cookie_header(response, sessions.SESSION_COOKIE).lower()
        assert browser.get("/api/auth/me").status_code == 200

        authentik.claims.update(email="bob@example.com", email_verified=False)  # Google's list doesn't apply
        start = lan.get("/api/auth/login/authentik")
        redirect = parse_qs(urlsplit(start.headers["location"]).query)["redirect_uri"]
        assert redirect == [f"{self.LAN}/api/auth/callback/authentik"]
        response = self.sign_in_on_lan(lan, authentik)
        assert response.headers["location"] == "/"
        assert "secure" not in cookie_header(response, sessions.SESSION_COOKIE).lower()
        assert lan.get("/api/auth/me").status_code == 200

    def test_a_providers_own_allowlist(self, sign_in, google):
        google.claims.update(email="mallory@example.com", email_verified=True)
        assert_failed(sign_in(), "not_allowed")

    def test_the_allowlist_is_checked_on_every_request(self, browser, sign_in, google, configure):
        google.claims.update(email="alice@example.com", email_verified=True)
        sign_in()
        configure(OIDC_AUTHENTIK_PUBLIC_URL=self.LAN, OIDC_GOOGLE_ALLOWED_EMAILS="bob@example.com")
        assert browser.get("/api/auth/me").status_code == 403

    def test_the_addresses_are_foreign_to_each_other(self, browser, lan):
        for client, own, other in ((browser, PUBLIC_URL, self.LAN), (lan, self.LAN, PUBLIC_URL)):
            assert client.post("/api/auth/logout", headers={"Origin": own}).status_code == 200
            assert client.post("/api/auth/logout", headers={"Origin": other}).status_code == 403

    def test_the_general_allowlist_still_covers_the_others(self, lan, authentik, monkeypatch):
        monkeypatch.setattr(auth, "ALLOWED_EMAILS", {"alice@example.com"})
        authentik.claims.update(email="bob@example.com", email_verified=True)
        assert_failed(self.sign_in_on_lan(lan, authentik), "not_allowed")

    def test_mistake_names_the_variable(self):
        with pytest.raises(auth.AuthConfigError, match="OIDC_AUTHENTIK_PUBLIC_URL must look like"):
            auth.load_settings({**AUTH_ENV, "OIDC_AUTHENTIK_PUBLIC_URL": "playhub.lan"})


class TestSettings:
    def test_defaults(self):
        settings = auth.load_settings({k: v for k, v in AUTH_ENV.items() if k != "OIDC_AUTHENTIK_NAME"})
        google, authentik = settings.providers.values()
        assert (google.issuer, google.name, google.scopes) == (
            "https://accounts.google.com", "Google", "openid email profile")
        assert authentik.name == "Authentik"
        assert not google.trust_email and not authentik.trust_email
        assert settings.session_ttl == 43200

    @pytest.mark.parametrize("change, message", [
        ({"OIDC_PROVIDERS": ""}, "OIDC_PROVIDERS is not set"),
        ({"OIDC_PROVIDERS": "Google"}, "may only contain"),
        ({"OIDC_PROVIDERS": "my-idp"}, "may only contain"),
        ({"OIDC_PROVIDERS": "keycloak"}, "OIDC_KEYCLOAK_ISSUER is not set"),
        ({"OIDC_AUTHENTIK_ISSUER": "auth.example.test"}, "must be a URL"),
        ({"OIDC_GOOGLE_CLIENT_ID": " "}, "OIDC_GOOGLE_CLIENT_ID is not set"),
        ({"OIDC_GOOGLE_TRUST_EMAIL": "maybe"}, "TRUST_EMAIL must be"),
        ({"PUBLIC_URL": ""}, "PUBLIC_URL is not set"),
        ({"PUBLIC_URL": "playhub.example.com"}, "PUBLIC_URL must look like"),
        ({"PUBLIC_URL": "https://example.com/playhub"}, "without a path"),
        ({"PUBLIC_URL": "https://example.com:port"}, "PUBLIC_URL must look like"),
        ({"SESSION_SECRET": ""}, "SESSION_SECRET must be"),
        ({"SESSION_SECRET": "x" * 31}, "SESSION_SECRET must be"),
        ({"SESSION_TTL_SECONDS": "0"}, "SESSION_TTL_SECONDS must be"),
        ({"SESSION_TTL_SECONDS": "12h"}, "SESSION_TTL_SECONDS must be"),
    ], ids=str)
    def test_mistakes(self, change, message):
        with pytest.raises(auth.AuthConfigError, match=message):
            auth.load_settings({**AUTH_ENV, **change})

    @pytest.mark.parametrize("url, origin", [
        ("https://PlayHub.example.com/", "https://playhub.example.com"),
        ("https://playhub.example.com:443", "https://playhub.example.com"),
        ("http://192.168.4.25:4201", "http://192.168.4.25:4201"),
        ("http://[::1]:80", "http://[::1]"),
    ])
    def test_public_url_is_normalised(self, url, origin):
        assert auth.parse_origin(url) == origin

    def test_scopes_always_include_openid(self):
        settings = auth.load_settings({**AUTH_ENV, "OIDC_GOOGLE_SCOPES": "email groups"})
        assert settings.providers["google"].scopes == "openid email groups"

    def test_startup_log(self, monkeypatch, caplog):
        caplog.set_level("INFO")
        auth.log_auth_config()
        assert f"{PUBLIC_URL}/api/auth/callback/authentik" in caplog.text
        assert "AUTH_ALLOWED_EMAILS is not set" in caplog.text
        caplog.clear()
        monkeypatch.setattr(auth, "ALLOWED_EMAILS", {"a@example.com"})
        _, error = auth._load_or_none({})
        monkeypatch.setattr(auth, "settings", None)
        monkeypatch.setattr(auth, "_settings_error", error)
        auth.log_auth_config()
        assert [r.levelname for r in caplog.records] == ["ERROR"]
        assert "OIDC_PROVIDERS is not set" in caplog.text
