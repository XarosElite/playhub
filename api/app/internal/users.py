"""The Postgres user directory: who has signed in, and with which provider accounts."""
import datetime
import hashlib
import logging
import string
import threading
import time
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models.users import User, UserIdentity

# Write the profile at most this often per user (it's refreshed on each sign-in anyway).
_REFRESH_SECONDS = 300
_last_recorded: dict[str, float] = {}
_lock = threading.Lock()

_ASCII_LOWER = str.maketrans(string.ascii_uppercase, string.ascii_lowercase)


def normalize_email(email: str) -> str:
    """
    Lower-cases A-Z only. str.lower() also maps some other characters to ASCII
    (the Kelvin sign becomes "k"), which would make different addresses equal.
    """
    return email.translate(_ASCII_LOWER)


def unverified_email_help(provider: str, email: Optional[str]) -> str:
    """For the log: why someone's email didn't count, and what to do about it."""
    if not email:
        return f"{provider} sent no email address (is the email scope allowed for this client?)"
    return (
        f"{provider} doesn't say that {email!r} is verified. Have it send email_verified for checked "
        f"addresses, or set OIDC_{provider.upper()}_TRUST_EMAIL=true, but only if nobody can choose or "
        f"change their own address there (otherwise they could take over someone else's account)"
    )


def sign_in_user(provider: str, identity) -> str:
    """
    The uid for someone who just signed in, creating or linking their account
    the first time. Blocking; raises if the database is unavailable.
    """
    for attempt in range(3):
        with SessionLocal() as db:
            try:
                uid = _resolve_uid(db, provider, identity)
                db.commit()
                return uid
            except IntegrityError:  # a concurrent sign-in stored the same person first: use theirs
                db.rollback()
                if attempt == 2:
                    raise


def _resolve_uid(db, provider: str, identity) -> str:
    known = db.get(UserIdentity, (provider, identity.subject))
    if known:
        return known.uid

    email = identity.email if identity.email and identity.email_verified else None
    uid = None
    if email:
        _lock_email(db, email)
        known = db.get(UserIdentity, (provider, identity.subject))
        if known:  # stored while we waited
            return known.uid
        uid = _find_linkable_uid(db, provider, email)
    if uid is None:
        uid = f"{provider}:{identity.subject}"
        if db.get(User, uid) is None:
            # Only verified emails are stored. Otherwise someone could claim another person's
            # address here first, and be linked to that person when they sign in for real.
            db.add(User(uid=uid, email=email, name=identity.name, picture=identity.picture))
            db.flush()
        if email is None:
            logging.warning(
                f"Created user {uid} without looking for an existing account to link: "
                f"{unverified_email_help(provider, identity.email)}"
            )
    else:
        logging.info(f"Linked a {provider} account to existing user {uid} by verified email")
    db.add(UserIdentity(provider=provider, subject=identity.subject, uid=uid))
    return uid


def _lock_email(db, email: str) -> None:
    """Until the transaction ends, first sign-ins with the same email (at any provider) wait for each other."""
    if db.get_bind().dialect.name == "postgresql":
        key = int.from_bytes(hashlib.sha256(normalize_email(email).encode()).digest()[:8], "big", signed=True)
        db.execute(select(func.pg_advisory_xact_lock(key)))


def _find_linkable_uid(db, provider: str, email: str) -> Optional[str]:
    """The one existing user with this verified email, if there is exactly one."""
    email = normalize_email(email)
    candidates = db.scalars(select(User).where(func.lower(User.email) == email)).all()
    matches = [u.uid for u in candidates if normalize_email(u.email) == email]
    if len(matches) != 1:
        if matches:
            logging.warning(f"Not linking a {provider} account: {len(matches)} users share its email")
        return None
    # A different account at the same provider is a different person who was given a reused address.
    taken = select(UserIdentity).where(UserIdentity.uid == matches[0], UserIdentity.provider == provider)
    if db.scalars(taken).first():
        logging.warning(f"Not linking a {provider} account to {matches[0]}, who has another {provider} account")
        return None
    return matches[0]


def record_user(user) -> None:
    """Upsert the signed-in user's profile. Blocking; never raises."""
    now = time.time()
    with _lock:
        if now - _last_recorded.get(user.uid, 0) < _REFRESH_SECONDS:
            return
        _last_recorded[user.uid] = now

    try:
        with SessionLocal() as db:
            for _ in range(2):  # retry once if a concurrent request inserted the row first
                row = db.get(User, user.uid)
                if row is None:
                    row = User(uid=user.uid)
                    db.add(row)
                if user.email and user.email_verified:  # see _resolve_uid
                    row.email = user.email
                row.name = user.name
                row.picture = user.picture
                row.last_seen = datetime.datetime.now(datetime.timezone.utc)
                try:
                    db.commit()
                    return
                except IntegrityError:
                    db.rollback()
    except Exception as e:
        with _lock:
            _last_recorded.pop(user.uid, None)
        logging.error(f"Failed to record user {user.uid}: {e}")
