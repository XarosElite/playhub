"""
Which user a first sign-in becomes (sign_in_user). Linking to the wrong one
hands over their servers, so when in doubt it must create a new user.
"""
import threading

import pytest

import app.internal.users as users
from app.internal.oidc import Identity
from app.models.users import User, UserIdentity


def identity(subject="s1", email="alice@example.com", email_verified=True, name="Alice"):
    return Identity(subject, email, email_verified, name, None)


@pytest.fixture
def firebase_user(db):
    """An account from when PlayHub used Firebase: a user row without identities."""
    db.add(User(uid="firebase-alice", email="Alice@Example.com", name="Alice"))
    db.commit()
    return "firebase-alice"


class TestLinks:
    def test_old_firebase_account(self, firebase_user, db):
        assert users.sign_in_user("google", identity(email="aLICE@example.com")) == firebase_user
        assert db.query(User).count() == 1
        assert users.sign_in_user("google", identity()) == firebase_user

    def test_the_identity_wins_over_a_changed_email(self, firebase_user, db):
        db.add(User(uid="bob", email="bob@example.com"))
        db.commit()
        users.sign_in_user("google", identity())
        assert users.sign_in_user("google", identity(email="bob@example.com")) == firebase_user
        assert users.sign_in_user("google", identity(email=None, email_verified=False)) == firebase_user

    def test_two_providers_with_the_same_verified_email(self, SessionLocal, db):
        assert users.sign_in_user("google", identity("g1")) == "google:g1"
        assert users.sign_in_user("authentik", identity("a1")) == "google:g1"
        assert db.query(User).count() == 1


class TestNeverLinks:
    def test_unverified_email(self, firebase_user):
        assert users.sign_in_user("google", identity(email_verified=False)) == "google:s1"

    def test_unverified_email_is_explained_in_the_log(self, firebase_user, caplog):
        users.sign_in_user("authentik", identity(email_verified=False))
        assert "Created user authentik:s1 without looking for an existing account" in caplog.text
        assert "OIDC_AUTHENTIK_TRUST_EMAIL=true" in caplog.text

    @pytest.mark.parametrize("email", [None, ""])
    def test_no_email(self, SessionLocal, db, email):
        db.add_all([User(uid="no-email", email=None), User(uid="blank", email="")])
        db.commit()
        assert users.sign_in_user("google", identity(email=email)) == "google:s1"

    def test_more_than_one_match(self, firebase_user, db):
        db.add(User(uid="other", email="alice@example.com"))
        db.commit()
        assert users.sign_in_user("google", identity()) == "google:s1"

    @pytest.mark.parametrize("email", [
        "alice@example.com ", "alice@example.co", "alic_@example.com", "%", "alice+x@example.com",
        "al\u0131ce@example.com", "al\u0130ce@example.com",
    ])
    def test_similar_emails(self, firebase_user, email):
        assert users.sign_in_user("google", identity(email=email)) == "google:s1"

    def test_characters_that_lower_case_to_ascii(self, db):
        db.add(User(uid="mike", email="mike@example.com"))
        db.commit()
        assert users.sign_in_user("google", identity(email="mi\u212ae@example.com")) == "google:s1"
        assert users.sign_in_user("google", identity("s2", email="MIKE@example.com")) == "mike"

    def test_an_unverified_email_cannot_be_claimed_in_advance(self, SessionLocal, db):
        """Otherwise the victim would be linked to an account the attacker can also use."""
        attacker = users.sign_in_user("authentik", identity("evil", email_verified=False))
        assert db.get(User, attacker).email is None
        assert users.sign_in_user("google", identity("victim")) == "google:victim"

    def test_reused_address_at_the_same_provider(self, firebase_user):
        """The provider gave a former user's address to someone new, whose subject differs."""
        assert users.sign_in_user("google", identity("first")) == firebase_user
        assert users.sign_in_user("google", identity("second")) == "google:second"

    def test_same_subject_at_another_provider(self, SessionLocal):
        assert users.sign_in_user("google", identity("1", email="a@example.com")) == "google:1"
        assert users.sign_in_user("authentik", identity("1", email="b@example.com")) == "authentik:1"


class TestRaces:
    def test_someone_else_stored_the_identity_first(self, SessionLocal, db, monkeypatch):
        original = users._find_linkable_uid

        def lose_the_race(session, provider, email):
            monkeypatch.setattr(users, "_find_linkable_uid", original)
            session.rollback()  # SQLite's tests share one connection
            with SessionLocal() as other:
                other.add(User(uid="winner"))
                other.flush()
                other.add(UserIdentity(provider="google", subject="s1", uid="winner"))
                other.commit()
            return None

        monkeypatch.setattr(users, "_find_linkable_uid", lose_the_race)
        assert users.sign_in_user("google", identity()) == "winner"
        assert db.query(User).count() == 1  # the loser's user was rolled back

    @pytest.mark.parametrize("logins", [
        [("google", "s1")] * 8,
        [("google", "g1"), ("authentik", "a1")] * 4,
    ], ids=["same-identity", "two-providers"])
    @pytest.mark.parametrize("verified", [True, False])
    def test_concurrent_first_sign_ins(self, SessionLocal, db, is_postgres, logins, verified):
        if not is_postgres:
            pytest.skip("SQLite's tests share one connection")
        barrier = threading.Barrier(len(logins))
        results, errors = [], []

        def run(provider, subject):
            barrier.wait()
            try:
                results.append((provider, users.sign_in_user(provider, identity(subject, email_verified=verified))))
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=run, args=login) for login in logins]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert errors == []
        assert len(results) == len(logins)
        people = 1 if verified else len(set(logins))
        assert len({uid for _, uid in results}) == people
        assert db.query(User).count() == people
        assert db.query(UserIdentity).count() == len(set(logins))
