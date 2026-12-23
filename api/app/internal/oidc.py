"""
OpenID Connect client: Authorization Code flow with PKCE, for any provider that
supports discovery (Google, Authentik, Keycloak, ...). Everything here blocks.
"""
import base64
import hashlib
import hmac
import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Optional
from urllib.parse import quote_plus, urlencode, urlsplit

import jwt
import requests

# (connect, read) timeouts for every request to a provider.
HTTP_TIMEOUT = (5, 10)
# How long discovery documents and signing keys are reused.
CACHE_SECONDS = 3600
# An unknown key ID refetches the signing keys, but at most this often.
KEY_REFRESH_SECONDS = 30
# After a failed fetch, fail immediately for this long instead of tying up more threads.
FAILURE_BACKOFF_SECONDS = 5
# Tolerate small clock differences between this host and the provider.
CLOCK_SKEW_SECONDS = 30

# Asymmetric only: "none" is unsigned, and HS* would make the client secret a signing key.
ALGORITHMS = ["RS256", "RS384", "RS512", "PS256", "PS384", "PS512", "ES256", "ES384", "ES512", "EdDSA"]


class OIDCError(Exception):
    """A sign-in can't be completed. The message is for the log, not the user."""


@dataclass(frozen=True)
class Identity:
    """Who the provider says signed in."""
    subject: str
    email: Optional[str]
    email_verified: bool
    name: Optional[str]
    picture: Optional[str]


class _Cached:
    """The result of `fetch`, kept for CACHE_SECONDS."""

    def __init__(self, fetch: Callable[[], object]):
        self._fetch = fetch
        self._lock = threading.Lock()
        self._value = None
        self._fetched_at = 0.0
        self._failure: Optional[tuple[float, str]] = None

    def get(self, max_age: float = CACHE_SECONDS):
        with self._lock:
            if self._value is not None and time.monotonic() - self._fetched_at < max_age:
                return self._value
            if self._failure and time.monotonic() - self._failure[0] < FAILURE_BACKOFF_SECONDS:
                raise OIDCError(self._failure[1])
            try:
                self._value = self._fetch()
            except OIDCError as e:
                self._failure = (time.monotonic(), str(e))
                raise
            self._fetched_at = time.monotonic()
            self._failure = None
            return self._value


def pkce_challenge(verifier: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()


def _request(method: str, url: str, **kwargs) -> dict:
    """A JSON object from the provider. Redirects are errors: following one could leak credentials."""
    try:
        response = requests.request(method, url, timeout=HTTP_TIMEOUT, allow_redirects=False, **kwargs)
    except requests.RequestException as e:
        raise OIDCError(f"{url} is unreachable: {e}") from None
    try:
        body = response.json()
    except ValueError:
        body = None
    if response.status_code != 200:
        reason = f" ({body.get('error')!r}: {body.get('error_description')!r})" if isinstance(body, dict) else ""
        raise OIDCError(f"{url} returned HTTP {response.status_code}{reason}")
    if not isinstance(body, dict):
        raise OIDCError(f"{url} did not return a JSON object")
    return body


def _text(value) -> Optional[str]:
    return value if isinstance(value, str) and value else None


@dataclass(frozen=True)
class Provider:
    id: str
    name: str
    issuer: str
    client_id: str
    client_secret: Optional[str] = field(default=None, repr=False)
    scopes: str = "openid email profile"
    trust_email: bool = False
    prompt: Optional[str] = None
    public_url: Optional[str] = None  # where it is offered, if not at PUBLIC_URL
    allowed_emails: Optional[frozenset[str]] = None  # instead of AUTH_ALLOWED_EMAILS

    def __post_init__(self):
        object.__setattr__(self, "_metadata", _Cached(self._discover))
        object.__setattr__(self, "_keys", _Cached(self._fetch_keys))

    # -- Discovery and signing keys ------------------------------------------
    def _discover(self) -> dict:
        metadata = _request("GET", f"{self.issuer.rstrip('/')}/.well-known/openid-configuration")
        issuer = metadata.get("issuer")
        # Issuers must match exactly, but whether the configured one ends in "/" is easy to get wrong.
        if not isinstance(issuer, str) or issuer not in (self.issuer, self.issuer.rstrip("/"), f"{self.issuer}/"):
            raise OIDCError(f"the discovered issuer {issuer!r} is not the configured one ({self.issuer!r})")
        schemes = ("https",) if urlsplit(self.issuer).scheme == "https" else ("https", "http")
        for endpoint in ("authorization_endpoint", "token_endpoint", "jwks_uri", "userinfo_endpoint"):
            url = metadata.get(endpoint)
            if url is None and endpoint == "userinfo_endpoint":
                continue
            if not isinstance(url, str) or urlsplit(url).scheme not in schemes:
                raise OIDCError(f"the discovery document has a missing or insecure {endpoint}: {url!r}")
        return metadata

    def _fetch_keys(self) -> list[jwt.PyJWK]:
        try:
            keys = jwt.PyJWKSet.from_dict(_request("GET", self._metadata.get()["jwks_uri"])).keys
        except (jwt.PyJWTError, AttributeError, TypeError, ValueError) as e:
            raise OIDCError(f"unusable signing keys: {e}") from None
        return [k for k in keys if k.key_type in ("RSA", "EC", "OKP") and k.public_key_use in (None, "sig")]

    def _signing_key(self, header: dict) -> jwt.PyJWK:
        kid = header.get("kid")
        for max_age in (CACHE_SECONDS, KEY_REFRESH_SECONDS):  # the provider may have rotated its keys
            keys = self._keys.get(max_age)
            matches = [k for k in keys if k.key_id == kid] if kid is not None else keys
            if len(matches) == 1:
                return matches[0]
        raise OIDCError(f"no unambiguous signing key for key ID {kid!r}")

    # -- Sign-in -------------------------------------------------------------
    def authorization_url(self, redirect_uri: str, state: str, nonce: str, verifier: str) -> str:
        endpoint = self._metadata.get()["authorization_endpoint"]
        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": redirect_uri,
            "scope": self.scopes,
            "state": state,
            "nonce": nonce,
            "code_challenge": pkce_challenge(verifier),
            "code_challenge_method": "S256",
        }
        if self.prompt:
            params["prompt"] = self.prompt
        return endpoint + ("&" if "?" in endpoint else "?") + urlencode(params)

    def authenticate(self, code: str, redirect_uri: str, nonce: str, verifier: str) -> Identity:
        """Exchange an authorization code and return the verified identity behind it."""
        tokens = self._exchange(code, redirect_uri, verifier)
        claims = self._verify_id_token(tokens.get("id_token"), nonce)
        profile = claims
        if not _text(claims.get("email")):
            # Take the email and email_verified from the same place: never pair one with the other's.
            profile = self._userinfo(tokens.get("access_token"), claims["sub"]) or claims
        email = _text(profile.get("email"))
        return Identity(
            subject=claims["sub"],
            email=email,
            # Some providers send booleans as strings.
            email_verified=email is not None
            and (self.trust_email or profile.get("email_verified") is True or profile.get("email_verified") == "true"),
            name=_text(profile.get("name")) or _text(claims.get("name")) or _text(profile.get("preferred_username")),
            picture=_text(profile.get("picture")) or _text(claims.get("picture")),
        )

    def _exchange(self, code: str, redirect_uri: str, verifier: str) -> dict:
        metadata = self._metadata.get()
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "code_verifier": verifier,
        }
        headers = {"Accept": "application/json"}
        methods = metadata.get("token_endpoint_auth_methods_supported") or ["client_secret_basic"]
        if not self.client_secret:
            data["client_id"] = self.client_id
        elif "client_secret_post" in methods:
            data["client_id"] = self.client_id
            data["client_secret"] = self.client_secret
        elif "client_secret_basic" in methods:
            # RFC 6749 section 2.3.1: both parts are form-encoded first.
            credentials = f"{quote_plus(self.client_id)}:{quote_plus(self.client_secret)}"
            headers["Authorization"] = "Basic " + base64.b64encode(credentials.encode()).decode()
        else:
            raise OIDCError(f"no supported token endpoint authentication method in {methods}")
        return _request("POST", metadata["token_endpoint"], data=data, headers=headers)

    def _verify_id_token(self, token, nonce: str) -> dict:
        if not isinstance(token, str):
            raise OIDCError("the token response has no ID token")
        try:
            header = jwt.get_unverified_header(token)
            algorithm = header.get("alg")
            if algorithm not in ALGORITHMS:
                raise OIDCError(
                    f"ID tokens signed with {algorithm!r} are not accepted: choose a signing key on the provider, "
                    "so it signs with e.g. RS256 (Authentik uses HS256 until its OAuth2 provider has a Signing Key)"
                )
            key = self._signing_key(header)
            claims = jwt.decode(
                token, key.key, algorithms=[algorithm], audience=self.client_id,
                issuer=self._metadata.get()["issuer"], leeway=CLOCK_SKEW_SECONDS,
                options={"require": ["iss", "sub", "aud", "exp", "iat"]},
            )
        except (jwt.PyJWTError, TypeError, ValueError) as e:
            raise OIDCError(f"invalid ID token: {e}") from None

        # Issued to another client, even though we're (also) in the audience.
        audience = claims["aud"]
        multiple = isinstance(audience, list) and len(audience) > 1
        if (multiple or "azp" in claims) and claims.get("azp") != self.client_id:
            raise OIDCError(f"the ID token was issued to another client ({claims.get('azp')!r})")
        if not hmac.compare_digest(str(claims.get("nonce", "")).encode(), nonce.encode()):
            raise OIDCError("the ID token's nonce doesn't match this sign-in")
        if not isinstance(claims["sub"], str) or not 0 < len(claims["sub"]) <= 255:
            raise OIDCError("the ID token has an invalid subject")
        return claims

    def _userinfo(self, access_token, subject: str) -> Optional[dict]:
        endpoint = self._metadata.get().get("userinfo_endpoint")
        if not endpoint or not isinstance(access_token, str):
            logging.info(f"No email for a sign-in with {self.id}, and no userinfo endpoint to ask")
            return None
        # Errors fail the sign-in: going on without the email could create a second account.
        info = _request("GET", endpoint, headers={"Authorization": f"Bearer {access_token}"})
        if info.get("sub") != subject:
            raise OIDCError("the userinfo response is about someone else")
        return info
