"""A fake OpenID Connect provider: real RS256 keys and tokens, served by patching requests."""
import base64
import json
import time
from urllib.parse import parse_qs, unquote_plus, urlsplit

import jwt
import requests
from cryptography.hazmat.primitives.asymmetric import rsa

from app.internal.oidc import pkce_challenge


def new_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


SIGNING_KEY, ROGUE_KEY = new_key(), new_key()


def jwk(key, kid, **extra):
    data = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    return {"kty": data["kty"], "n": data["n"], "e": data["e"], "use": "sig", "alg": "RS256", "kid": kid, **extra}


def json_response(body, status=200):
    response = requests.Response()
    response.status_code = status
    response._content = body if isinstance(body, bytes) else json.dumps(body).encode()
    return response


class FakeProvider:
    """
    Behaves like a correct provider for the account in `account`. Tests break it
    by changing `metadata`, `claims` (overrides; None removes one), `keys`,
    `sign` or `responses` (path -> replacement response or exception).
    """

    def __init__(self, issuer, client_id, client_secret):
        self.issuer = issuer
        self.client_id = client_id
        self.client_secret = client_secret
        base = issuer.rstrip("/")
        self.metadata = {
            "issuer": issuer,
            "authorization_endpoint": f"{base}/authorize",
            "token_endpoint": f"{base}/token",
            "jwks_uri": f"{base}/jwks",
            "userinfo_endpoint": f"{base}/userinfo",
            "token_endpoint_auth_methods_supported": ["client_secret_post", "client_secret_basic"],
        }
        self.account = {"sub": "sub-1", "email": "alice@example.com", "email_verified": True, "name": "Alice"}
        self.claims = {}
        self.userinfo = None
        self.keys = [jwk(SIGNING_KEY, "k1")]
        self.sign = lambda claims: jwt.encode(claims, SIGNING_KEY, algorithm="RS256", headers={"kid": "k1"})
        self.responses = {}
        self.codes = {}
        self.requests = []

    def owns(self, url):
        return url.startswith(self.issuer.rstrip("/") + "/")

    def count(self, name):
        return sum(1 for _, path, _ in self.requests if path == name)

    def authorize(self, url):
        """The person signs in at `url`: returns the callback's query parameters."""
        query = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        assert query["response_type"] == "code"
        assert query["client_id"] == self.client_id
        assert query["code_challenge_method"] == "S256"
        assert "openid" in query["scope"].split()
        code = f"code-{len(self.requests)}-{len(self.codes)}"
        self.codes[code] = query
        return {"code": code, "state": query["state"]}

    def handle(self, method, url, timeout=None, allow_redirects=True, data=None, headers=None):
        assert timeout, "requests to providers need a timeout"
        assert allow_redirects is False
        name = url.rsplit("/", 1)[1]
        self.requests.append((method, name, {"data": data, "headers": headers or {}}))
        replacement = self.responses.get(name)
        if isinstance(replacement, Exception):
            raise replacement
        if replacement is not None:
            return replacement
        if name == "openid-configuration":
            return json_response(self.metadata)
        if name == "jwks":
            return json_response({"keys": self.keys})
        if name == "userinfo":
            assert headers["Authorization"] == "Bearer access-1"
            return json_response(self.userinfo)
        assert (method, name) == ("POST", "token")
        return self._token(data, headers)

    def _token(self, data, headers):
        if "Authorization" in headers:
            decoded = base64.b64decode(headers["Authorization"].removeprefix("Basic ")).decode()
            client = tuple(unquote_plus(part) for part in decoded.split(":"))
        else:
            client = (data.get("client_id"), data.get("client_secret"))
        if client != (self.client_id, self.client_secret):
            return json_response({"error": "invalid_client"}, 401)
        grant = self.codes.pop(data["code"], None)  # codes work once
        if (grant is None or data["grant_type"] != "authorization_code"
                or grant["redirect_uri"] != data["redirect_uri"]
                or grant["code_challenge"] != pkce_challenge(data["code_verifier"])):
            return json_response({"error": "invalid_grant"}, 400)
        now = int(time.time())
        claims = {"iss": self.metadata["issuer"], "aud": self.client_id, "iat": now, "exp": now + 300,
                  "nonce": grant["nonce"], **self.account, **self.claims}
        claims = {k: v for k, v in claims.items() if v is not None}
        return json_response({"access_token": "access-1", "token_type": "Bearer", "id_token": self.sign(claims)})
