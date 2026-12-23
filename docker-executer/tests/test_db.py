"""The worker's database helpers (tasks/db.py)."""
import datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from tasks import db


@pytest.fixture
def broken_db(monkeypatch):
    class Down:
        def connect(self):
            raise OperationalError("CONNECT", {}, Exception("connection refused"))
    monkeypatch.setattr(db, "db_engine", Down())


class TestUpdateServerDb:
    def test_updates_only_the_given_columns(self, add_server, server_row):
        server_id = add_server(status_message="old message")
        assert db.update_server_db(server_id, state="running") is True
        row = server_row()
        assert (row["state"], row["container_id"], row["status_message"]) == ("running", "", "old message")

    def test_all_columns(self, add_server, server_row):
        created = datetime.datetime(2026, 11, 1, 12, 0, tzinfo=datetime.timezone.utc)
        db.update_server_db(add_server(), container_id="abc", state="running", created=created, status_message="hi")
        row = server_row()
        assert (row["state"], row["container_id"], row["status_message"]) == ("running", "abc", "hi")
        assert row["created"] is not None

    def test_status_message_none_clears_it(self, add_server, server_row):
        db.update_server_db(add_server(status_message="Failed to start: boom"), status_message=None)
        assert server_row()["status_message"] is None

    def test_nothing_to_update(self, add_server, server_row):
        assert db.update_server_db(add_server()) is True
        assert server_row()["state"] == "starting"

    def test_deleted_servers_are_never_resurrected(self, add_server, server_row):
        assert db.update_server_db(add_server(state="deleted"), state="running") is False
        assert server_row()["state"] == "deleted"

    def test_unknown_server(self, engine):
        assert db.update_server_db(42, state="running") is False

    def test_only_that_server(self, add_server, server_row):
        first = add_server("mc1", port=10000)
        add_server("mc2", port=10001)
        db.update_server_db(first, state="running")
        assert server_row("mc2")["state"] == "starting"

    def test_database_errors_are_logged_not_raised(self, broken_db, caplog):
        assert db.update_server_db(1, state="running") is None
        assert "Error updating DB for server 1" in caplog.text


class TestIsDeleted:
    def test_states(self, add_server):
        assert db.is_deleted(add_server("mc1", port=1)) is False
        assert db.is_deleted(add_server("mc2", port=2, state="deleted")) is True
        assert db.is_deleted(42) is True

    def test_an_unreachable_database_does_not_mean_deleted(self, broken_db):
        assert db.is_deleted(1) is False


class TestRecordEvent:
    def test_adds_a_system_event(self, add_server, server_events):
        db.record_event(add_server(), "failed", "Couldn't start: boom")
        assert server_events() == [("failed", None, "Couldn't start: boom")]

    def test_unknown_server_records_nothing(self, engine):
        db.record_event(42, "failed")
        with engine.connect() as conn:
            assert conn.execute(text("SELECT COUNT(*) FROM server_events")).scalar() == 0

    def test_database_errors_are_logged_not_raised(self, broken_db, caplog):
        db.record_event(1, "failed")
        assert "Error recording event for server 1" in caplog.text
