"""The worker's view of the database: server rows and their activity history."""
import datetime
import logging
import os

from sqlalchemy import create_engine, text

logger = logging.getLogger("rq.worker")

user = os.environ.get("POSTGRES_USER", "playhuber")
password = os.environ.get("POSTGRES_PASSWORD", "Blayhub")
host = os.environ.get("POSTGRES_HOST", "db")
db_port = os.environ.get("POSTGRES_PORT", "5432")
db_name = os.environ.get("POSTGRES_DB", "playhub")

db_url = f"postgresql+psycopg2://{user}:{password}@{host}:{db_port}/{db_name}"
db_engine = create_engine(db_url, pool_pre_ping=True)

# Sentinel: "leave this column unchanged" (None means "set to NULL").
_UNCHANGED = object()


def update_server_db(server_id, container_id=None, state=None, created=None, status_message=_UNCHANGED):
    """
    Updates a server's row unless it has been deleted. Returns False if there is
    no such row any more, True if there is, and None if the database can't tell.
    """
    values = {}
    if container_id is not None:
        values["container_id"] = container_id
    if state is not None:
        values["state"] = state
    if created is not None:
        values["created"] = created
    if status_message is not _UNCHANGED:
        values["status_message"] = status_message
    if not values:
        return not is_deleted(server_id)

    try:
        with db_engine.connect() as conn:
            assignments = ", ".join(f"{column} = :{column}" for column in values)
            result = conn.execute(text(f"UPDATE servers SET {assignments} WHERE id = :id AND state != 'deleted'"),
                                  {**values, "id": server_id})
            conn.commit()
            return result.rowcount > 0
    except Exception as e:
        logger.error(f"Error updating DB for server {server_id}: {e}")
        return None


def is_deleted(server_id) -> bool:
    """Whether the server was deleted. False if the database can't be reached."""
    try:
        with db_engine.connect() as conn:
            state = conn.execute(text("SELECT state FROM servers WHERE id = :id"), {"id": server_id}).scalar()
            return state is None or state == "deleted"
    except Exception as e:
        logger.error(f"Error reading server {server_id} from the DB: {e}")
        return False


def record_event(server_id, action, detail=None):
    """System activity event (no actor), e.g. a failed job."""
    try:
        with db_engine.connect() as conn:
            conn.execute(text(
                "INSERT INTO server_events (server_id, actor_uid, action, detail, created) "
                "SELECT id, NULL, :action, :detail, :created FROM servers WHERE id = :id"
            ), {"id": server_id, "action": action, "detail": detail,
                "created": datetime.datetime.now(datetime.timezone.utc)})
            conn.commit()
    except Exception as e:
        logger.error(f"Error recording event for server {server_id}: {e}")
