"""
Sign-in with any OpenID Connect provider.

The API is the OIDC client (see routers/auth.py for the flow): after a sign-in
it sets a signed, HttpOnly session cookie, which every request and websocket is
authenticated from. Tokens never reach the browser's JavaScript.

Environment:
    OIDC_PROVIDERS            Comma-separated provider IDs, e.g. "google,authentik".
                              Each is configured with (ID upper-cased):
        OIDC_<ID>_ISSUER         Issuer URL (optional for "google")
        OIDC_<ID>_CLIENT_ID
        OIDC_<ID>_CLIENT_SECRET  Leave unset for a public client
        OIDC_<ID>_NAME           Label of the sign-in button
        OIDC_<ID>_SCOPES         Default "openid email profile"
        OIDC_<ID>_TRUST_EMAIL    "true" treats all of its emails as verified
        OIDC_<ID>_PROMPT         OIDC "prompt" parameter. Defaults to "select_account"
                                 for "google" (lets people switch accounts), else unset
        OIDC_<ID>_PUBLIC_URL     Where this provider is offered (default PUBLIC_URL). With
                                 several addresses, each has its own providers
        OIDC_<ID>_ALLOWED_EMAILS Replaces AUTH_ALLOWED_EMAILS for this provider
    PUBLIC_URL                Where people open PlayHub, e.g. https://playhub.example.com
    SESSION_SECRET            Signs the cookies; at least 32 characters
    SESSION_TTL_SECONDS       How long a sign-in lasts (default 12 hours)
    AUTH_ALLOWED_EMAILS       Optional comma-separated allowlist. When set, only
                              these (verified) email addresses may use the API.
"""
import logging
import os
import re
from dataclasses import dataclass, field
from typing import Annotated, Mapping, Optional
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Request, WebSocket, status
from fastapi.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from app.internal import sessions
from app.internal.oidc import Identity, Provider
from app.internal.users import normalize_email, record_user

GOOGLE_ISSUER = "https://accounts.google.com"
DEFAULT_SCOPES = "openid email profile"
DEFAULT_SESSION_TTL_SECONDS = 43200
SESSION_SECRET_MIN_LENGTH = 32

# Close code sent when websocket authentication fails (4000-4999 are app-defined).
WEBSOCKET_UNAUTHORIZED = 4401

# Browsers drop cookies over 4 KB, so long profile fields are left out of the session.
_NAME_MAX_LENGTH = 100
_EMAIL_MAX_LENGTH = 320
_PICTURE_MAX_LENGTH = 1024


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
class AuthConfigError(Exception):
    pass


@dataclass(frozen=True)
class AuthSettings:
    providers: dict[str, Provider]
    public_url: str  # an origin: no path or trailing slash
    session_secret: str = field(repr=False)
    session_ttl: int = DEFAULT_SESSION_TTL_SECONDS

    def address_of(self, provider: Provider) -> str:
        """The origin a provider is offered at."""
        return provider.public_url or self.public_url

    def address_for(self, host: Optional[str]) -> str:
        """The origin a request with this Host header was made to. PUBLIC_URL if it isn't one of ours."""
        for address in map(self.address_of, self.providers.values()):
            if host and urlsplit(address).netloc == host.lower():
                return address
        return self.public_url

    def providers_for(self, host: Optional[str]) -> dict[str, Provider]:
        address = self.address_for(host)
        return {i: p for i, p in self.providers.items() if self.address_of(p) == address}


def parse_origin(url: str, variable: str = "PUBLIC_URL") -> str:
    """Normalises a URL the way browsers write the Origin header."""
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        parts = None
    if (parts is None or parts.scheme not in ("http", "https") or not parts.hostname or parts.username is not None
            or parts.path not in ("", "/") or parts.query or parts.fragment):
        raise AuthConfigError(f"{variable} must look like https://playhub.example.com, without a path (got '{url}')")
    host = f"[{parts.hostname}]" if ":" in parts.hostname else parts.hostname
    default_port = 443 if parts.scheme == "https" else 80
    return f"{parts.scheme}://{host}" + (f":{port}" if port not in (None, default_port) else "")


def parse_emails(emails: str) -> frozenset[str]:
    return frozenset(normalize_email(email.strip()) for email in emails.split(",") if email.strip())


def _load_provider(provider_id: str, env: Mapping[str, str]) -> Provider:
    if not re.fullmatch(r"[a-z0-9]+", provider_id):
        raise AuthConfigError(f"OIDC_PROVIDERS: '{provider_id}' may only contain a-z and 0-9")
    prefix = f"OIDC_{provider_id.upper()}_"

    def get(name: str, default: str = "") -> str:
        return env.get(prefix + name, "").strip() or default

    issuer = get("ISSUER", GOOGLE_ISSUER if provider_id == "google" else "")
    if not issuer:
        raise AuthConfigError(f"{prefix}ISSUER is not set")
    if not re.match(r"https?://[^/]", issuer):
        raise AuthConfigError(f"{prefix}ISSUER must be a URL (got '{issuer}')")
    if not get("CLIENT_ID"):
        raise AuthConfigError(f"{prefix}CLIENT_ID is not set")
    scopes = get("SCOPES", DEFAULT_SCOPES).split()
    if "openid" not in scopes:
        scopes.insert(0, "openid")
    trust_email = get("TRUST_EMAIL", "false").lower()
    if trust_email not in ("true", "1", "yes", "false", "0", "no"):
        raise AuthConfigError(f"{prefix}TRUST_EMAIL must be true or false (got '{trust_email}')")
    return Provider(
        id=provider_id,
        name=get("NAME", provider_id.capitalize()),
        issuer=issuer,
        client_id=get("CLIENT_ID"),
        client_secret=get("CLIENT_SECRET") or None,
        scopes=" ".join(scopes),
        trust_email=trust_email in ("true", "1", "yes"),
        # Not every provider supports select_account, so only Google gets it by default.
        prompt=get("PROMPT", "select_account" if provider_id == "google" else "") or None,
        public_url=parse_origin(get("PUBLIC_URL"), f"{prefix}PUBLIC_URL") if get("PUBLIC_URL") else None,
        allowed_emails=parse_emails(get("ALLOWED_EMAILS")) or None,
    )


def load_settings(env: Mapping[str, str]) -> AuthSettings:
    ids = [i.strip() for i in env.get("OIDC_PROVIDERS", "").split(",") if i.strip()]
    if not ids:
        raise AuthConfigError("OIDC_PROVIDERS is not set")
    providers = {i: _load_provider(i, env) for i in ids}

    public_url = env.get("PUBLIC_URL", "").strip()
    if not public_url:
        raise AuthConfigError("PUBLIC_URL is not set")
    secret = env.get("SESSION_SECRET", "").strip()
    if len(secret) < SESSION_SECRET_MIN_LENGTH:
        raise AuthConfigError(f"SESSION_SECRET must be at least {SESSION_SECRET_MIN_LENGTH} characters")
    ttl = env.get("SESSION_TTL_SECONDS", "").strip() or str(DEFAULT_SESSION_TTL_SECONDS)
    if not re.fullmatch(r"[0-9]{1,9}", ttl) or int(ttl) == 0:
        raise AuthConfigError(f"SESSION_TTL_SECONDS must be a positive number of seconds (got '{ttl}')")
    return AuthSettings(providers, parse_origin(public_url), secret, int(ttl))


def _load_or_none(env: Mapping[str, str]) -> tuple[Optional[AuthSettings], Optional[str]]:
    try:
        return load_settings(env), None
    except AuthConfigError as e:
        return None, str(e)


# None when sign-in isn't (correctly) configured: the API runs, but every authenticated request gets a 503.
settings, _settings_error = _load_or_none(os.environ)
ALLOWED_EMAILS = parse_emails(os.environ.get("AUTH_ALLOWED_EMAILS", ""))


def log_auth_config():
    if settings is None:
        logging.error(f"Sign-in is not configured, so every authenticated request will be rejected: {_settings_error}")
    else:
        for provider in settings.providers.values():
            logging.info(
                f"Sign-in with {provider.name} ({provider.issuer}); its redirect URI is {redirect_uri(settings, provider)}"
            )
            if not allowed_emails(provider.id):
                logging.warning(
                    f"AUTH_ALLOWED_EMAILS is not set, nor OIDC_{provider.id.upper()}_ALLOWED_EMAILS – anyone "
                    f"with an account at {provider.name} can sign in and create servers on this host."
                )


def redirect_uri(config: AuthSettings, provider: Provider) -> str:
    return f"{config.address_of(provider)}/api/auth/callback/{provider.id}"


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class AuthUser:
    uid: str
    email: Optional[str]
    name: Optional[str]
    picture: Optional[str]
    expires_at: float = 0.0  # when the session expires (epoch seconds)
    email_verified: bool = False


class AuthError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def require_settings() -> AuthSettings:
    """FastAPI dependency: the auth settings, or 503."""
    if settings is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Authentication is not configured on the server")
    return settings


def allowed_emails(provider_id: str) -> frozenset[str]:
    """Who may sign in with a provider. Empty: everyone."""
    provider = settings.providers.get(provider_id) if settings else None
    return (provider and provider.allowed_emails) or ALLOWED_EMAILS


def allowlist_error(provider_id: str, email: Optional[str], email_verified: bool) -> Optional[str]:
    """Why the provider's allowlist keeps someone out ("not_allowed" or "email_unverified"), or None."""
    allowed = allowed_emails(provider_id)
    if not allowed:
        return None
    if email and normalize_email(email) not in allowed:
        return "not_allowed"
    return None if email and email_verified else "email_unverified"


def create_session(config: AuthSettings, provider_id: str, uid: str, identity: Identity) -> str:
    """The value of the session cookie for someone who just signed in."""
    email, picture = identity.email, identity.picture
    if email and len(email) > _EMAIL_MAX_LENGTH:
        email = None
    # Some providers send generated avatars as (long) data: URLs.
    if picture and (len(picture) > _PICTURE_MAX_LENGTH or not re.match(r"https?://", picture)):
        picture = None
    return sessions.sign(sessions.SESSION_COOKIE, {
        "sub": uid,
        "idp": provider_id,
        "email": email,
        "email_verified": identity.email_verified,
        "name": identity.name[:_NAME_MAX_LENGTH] if identity.name else None,
        "picture": picture,
    }, config.session_secret, config.session_ttl)


def verify_session(token: Optional[str]) -> AuthUser:
    """The user a session cookie belongs to. Raises AuthError if they may not use the API (any more)."""
    if settings is None:
        raise AuthError(status.HTTP_503_SERVICE_UNAVAILABLE, "Authentication is not configured on the server")
    if not token:
        raise AuthError(status.HTTP_401_UNAUTHORIZED, "Not signed in")
    claims = sessions.read(sessions.SESSION_COOKIE, token, settings.session_secret)
    # Removing a provider ends its sessions.
    if claims is None or claims.get("idp") not in settings.providers:
        raise AuthError(status.HTTP_401_UNAUTHORIZED, "Invalid or expired session")
    # Checked every time, not just at sign-in, so removing someone takes effect on restart.
    if allowlist_error(claims["idp"], claims["email"], claims["email_verified"]):
        raise AuthError(status.HTTP_403_FORBIDDEN, "This account is not allowed to access PlayHub")
    return AuthUser(
        uid=claims["sub"],
        email=claims["email"],
        name=claims["name"],
        picture=claims["picture"],
        expires_at=claims["exp"],
        email_verified=claims["email_verified"],
    )


async def get_current_user(request: Request) -> AuthUser:
    """FastAPI dependency: the signed-in user, or 401."""
    try:
        user = verify_session(request.cookies.get(sessions.SESSION_COOKIE))
    except AuthError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from None
    # Keep the user directory (used for sharing) up to date. Throttled internally.
    await run_in_threadpool(record_user, user)
    return user


CurrentUser = Annotated[AuthUser, Depends(get_current_user)]


async def authenticate_websocket(websocket: WebSocket) -> Optional[AuthUser]:
    """
    Authenticate an accepted websocket from its session cookie. Closes the
    socket and returns None on failure. (Accepting first is what lets the
    browser see the close code.)
    """
    try:
        return verify_session(websocket.cookies.get(sessions.SESSION_COOKIE))
    except AuthError as e:
        try:
            await websocket.close(code=WEBSOCKET_UNAUTHORIZED, reason=e.detail)
        except Exception:
            pass
        return None


# ---------------------------------------------------------------------------
# Cross-site requests
# ---------------------------------------------------------------------------
class OriginCheckMiddleware:
    """
    Rejects state-changing requests and websockets coming from other sites.
    SameSite cookies aren't enough: sibling subdomains count as the same site.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        checked = scope["type"] == "websocket" or (
            scope["type"] == "http" and scope["method"] not in ("GET", "HEAD", "OPTIONS")
        )
        # Without settings nobody can be signed in, so there's nothing to protect.
        if checked and settings is not None:
            headers = Headers(scope=scope)
            origins = headers.getlist("origin")
            # Our own other addresses are other sites too.
            address = settings.address_for(headers.get("host"))
            if any(origin != address for origin in origins):
                logging.warning(f"Rejected a request to {scope['path']!r} from {origins} (the address is {address})")
                if scope["type"] == "websocket":
                    await receive()  # websocket.connect
                    await send({"type": "websocket.close", "code": 1008, "reason": ""})  # sent as HTTP 403
                else:
                    response = JSONResponse({"detail": "Cross-origin requests are not allowed"}, status_code=403)
                    await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
