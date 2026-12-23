from datetime import datetime, timezone
from sqlalchemy import Column, ForeignKey, String, DateTime
from app.database import Base


class User(Base):
    """
    Directory of people who have signed in. Accounts live at the sign-in
    providers; this is a profile cache (refreshed on sign-in) so users can find
    each other, e.g. when sharing a server.
    """
    __tablename__ = "users"

    uid = Column(String, primary_key=True)  # "<provider>:<subject>", or a Firebase user ID for older accounts
    email = Column(String, nullable=True, index=True)  # only ever a verified address
    name = Column(String, nullable=True)
    picture = Column(String, nullable=True)
    created = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    last_seen = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class UserIdentity(Base):
    """An account at a sign-in provider, and the user it signs in as."""
    __tablename__ = "user_identities"

    provider = Column(String, primary_key=True)  # ID from OIDC_PROVIDERS
    subject = Column(String, primary_key=True)  # the provider's "sub" claim
    uid = Column(String, ForeignKey("users.uid", ondelete="CASCADE"), nullable=False, index=True)
    created = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


def user_to_dict(user):
    return {"uid": user.uid, "name": user.name, "email": user.email, "picture": user.picture}
