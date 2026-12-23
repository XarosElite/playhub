import hmac
import logging
import re
import secrets
from typing import Annotated, Optional
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

from app.internal import auth, sessions
from app.internal.auth import AuthSettings, CurrentUser, require_settings
from app.internal.oidc import OIDCError, Provider
from app.internal.users import sign_in_user, unverified_email_help

router = APIRouter(
    prefix="/auth",
    tags=["auth"],
)

NEXT_MAX_LENGTH = 1024
# The sign-in cookie is only needed by the callback.
LOGIN_COOKIE_PATH = "/api/auth/callback"

Settings = Annotated[AuthSettings, Depends(require_settings)]


def safe_next(path: Optional[str]) -> str:
    """`path` if it stays on this site, else "/". Browsers read "\\" as "/" and skip control characters."""
    if (not path or len(path) > NEXT_MAX_LENGTH or not path.startswith("/") or path.startswith("//")
            or re.search(r"[\\\x00-\x20\x7f]", path)):
        return "/"
    return path


def get_provider(provider: str, request: Request, settings: Settings) -> Provider:
    providers = settings.providers_for(request.headers.get("host"))
    if provider not in providers:
        raise HTTPException(status_code=404, detail=f"No sign-in provider '{provider}'")
    return providers[provider]


ProviderParam = Annotated[Provider, Depends(get_provider)]


def redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=302, headers={"Cache-Control": "no-store"})


def cookie_options(address: str, path: str) -> dict:
    return {"path": path, "secure": address.startswith("https://"), "httponly": True, "samesite": "lax"}


@router.get('/config')
def get_auth_config(request: Request):
    """The providers to show on the sign-in page, which can differ per address."""
    providers = auth.settings.providers_for(request.headers.get("host")).values() if auth.settings else []
    return {"msg": {
        "configured": auth.settings is not None,
        "providers": [{"id": p.id, "name": p.name} for p in providers],
    }}


@router.get('/login/{provider}', status_code=302, response_class=RedirectResponse)
def login(provider: ProviderParam, settings: Settings, next: Optional[str] = None):
    """Sends the browser to the provider's sign-in page, and afterwards to `next`."""
    state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
    try:
        url = provider.authorization_url(auth.redirect_uri(settings, provider), state, nonce, verifier)
    except OIDCError as e:
        logging.error(f"Can't sign in with {provider.id}: {e}")
        return redirect("/login?error=failed")

    response = redirect(url)
    login_token = sessions.sign(sessions.LOGIN_COOKIE, {
        "provider": provider.id, "state": state, "nonce": nonce, "verifier": verifier, "next": safe_next(next),
    }, settings.session_secret, sessions.LOGIN_TTL_SECONDS)
    response.set_cookie(sessions.LOGIN_COOKIE, login_token, max_age=sessions.LOGIN_TTL_SECONDS,
                        **cookie_options(settings.address_of(provider), LOGIN_COOKIE_PATH))
    return response


@router.get('/callback/{provider}', status_code=302, response_class=RedirectResponse)
def callback(request: Request, provider: ProviderParam, settings: Settings,
             code: Optional[str] = None, state: Optional[str] = None, error: Optional[str] = None):
    """Where the provider sends the browser back to. Starts the session."""
    address = settings.address_of(provider)

    def finish(url: str) -> RedirectResponse:
        response = redirect(url)
        # Each sign-in attempt gets one callback.
        response.delete_cookie(sessions.LOGIN_COOKIE, **cookie_options(address, LOGIN_COOKIE_PATH))
        return response

    def fail(reason: str, log: str) -> RedirectResponse:
        logging.warning(f"Sign-in with {provider.id} failed ({reason}): {log}")
        return finish("/login?" + urlencode({"error": reason}))

    attempt = sessions.read(sessions.LOGIN_COOKIE, request.cookies.get(sessions.LOGIN_COOKIE), settings.session_secret)
    if attempt is None:
        return fail("expired", "no sign-in in progress in this browser")
    if attempt["provider"] != provider.id:
        return fail("failed", f"the sign-in was started with {attempt['provider']}")
    if not hmac.compare_digest((state or "").encode(), attempt["state"].encode()):
        return fail("failed", "the state doesn't match")
    if error:
        return fail("access_denied" if error == "access_denied" else "failed", f"the provider returned {error!r}")
    if not code:
        return fail("failed", "the provider returned no code")

    try:
        identity = provider.authenticate(
            code, auth.redirect_uri(settings, provider), attempt["nonce"], attempt["verifier"],
        )
    except OIDCError as e:
        return fail("failed", str(e))

    # Before anything is stored: people who are kept out don't show up in the user directory.
    rejection = auth.allowlist_error(provider.id, identity.email, identity.email_verified)
    if rejection:
        if rejection == "email_unverified":
            return fail(rejection, unverified_email_help(provider.id, identity.email))
        return fail(rejection, f"{identity.email!r} is not on the list of allowed emails")
    try:
        uid = sign_in_user(provider.id, identity)
    except Exception as e:
        return fail("failed", f"couldn't store the user: {e}")

    response = finish(attempt["next"])
    response.set_cookie(sessions.SESSION_COOKIE, auth.create_session(settings, provider.id, uid, identity),
                        max_age=settings.session_ttl, **cookie_options(address, "/"))
    return response


@router.post('/logout')
def logout(request: Request):
    """Ends this browser's session. Works without one, so signing out never fails."""
    response = JSONResponse({"msg": "signed out"})
    if auth.settings:
        address = auth.settings.address_for(request.headers.get("host"))
        response.delete_cookie(sessions.SESSION_COOKIE, **cookie_options(address, "/"))
    return response


@router.get('/me')
def get_me(user: CurrentUser):
    """
    Returns the signed-in user. The frontend calls this on load to find out
    whether there is a session, and whether the account is (still) allowed.
    """
    return {"msg": {"uid": user.uid, "email": user.email, "name": user.name, "picture": user.picture}}
