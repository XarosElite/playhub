"""
Signed cookies. Both are HS256 JWTs signed with SESSION_SECRET and are only
ever read by this API:

* playhub_session   who is signed in
* playhub_login     a sign-in in progress (state, nonce and PKCE verifier)

The audience says which one a token is, so neither can stand in for the other.
"""
import logging
import time
from typing import Optional

import jwt

SESSION_COOKIE = "playhub_session"
LOGIN_COOKIE = "playhub_login"

# How long someone may spend at the provider's sign-in page.
LOGIN_TTL_SECONDS = 600

_ALGORITHM = "HS256"


def sign(cookie: str, claims: dict, secret: str, ttl: int) -> str:
    now = int(time.time())
    return jwt.encode({**claims, "aud": cookie, "iat": now, "exp": now + int(ttl)}, secret, algorithm=_ALGORITHM)


def read(cookie: str, token: Optional[str], secret: str) -> Optional[dict]:
    """The claims of a token made by sign() for the same cookie, or None if it's missing, forged or expired."""
    if not token:
        return None
    try:
        return jwt.decode(
            token, secret, algorithms=[_ALGORITHM], audience=cookie, options={"require": ["exp", "iat", "aud"]},
        )
    except jwt.InvalidTokenError as e:
        logging.info(f"Rejected {cookie} cookie: {e}")
        return None
