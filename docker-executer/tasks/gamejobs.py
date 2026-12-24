"""
The jobs the API queues. They drive the configured backend (tasks/runtime.py)
and record the outcome on the server's row and in its activity history.

``spec`` describes the game server: game_type, image, env, port, internal_port,
protocol, ports (further ones: name, port, internal_port, protocol), data_path,
command (instead of the image's, or None) and resources. Its env holds passwords: never log it.
"""
import datetime
import logging

from tasks.db import is_deleted, record_event, update_server_db
from tasks.runtime import RolledBack, ServerDeleted, create_backend

logger = logging.getLogger("rq.worker")

_backend = None


def get_backend():
    global _backend
    if _backend is None:
        _backend = create_backend()
    return _backend


def _fail(server_id, name, action, e, settled_state="failed"):
    """Records a failure. Returns what update_server_db does."""
    message = _backend.error_message(e) if _backend else str(e)
    logger.error(f"Failed to {action} server {name}: {message}")
    updated = update_server_db(server_id, state=settled_state, status_message=f"Failed to {action}: {message}")
    if updated:
        record_event(server_id, "failed", f"Couldn't {action}: {message}")
    return updated


def _clean_up(server_id, name):
    """
    Removes what a job made for a server that was deleted meanwhile: the delete
    job may have run before those objects existed. Only for backends that name
    objects by server id. By name, they could belong to a new server.
    """
    logger.info(f"Server {name} was deleted in the meantime")
    if _backend and _backend.named_by_id:
        _backend.delete(server_id, name)
    return "Deleted"


def _run(server_id, name, action, work, settled_state="failed", **on_success):
    """
    Runs ``work(backend)`` and records the outcome. ``settled_state`` is the
    server's state if it fails. ``work`` may return a new container id.
    """
    if is_deleted(server_id):
        logger.info(f"Not going to {action} server {name}: it was deleted")
        return "Deleted"
    try:
        container_id = work(get_backend())
    except ServerDeleted:
        return _clean_up(server_id, name)
    except Exception as e:
        if isinstance(e, RolledBack):
            e, settled_state = e.cause, e.state
        if _fail(server_id, name, action, e, settled_state) is False:
            return _clean_up(server_id, name)
        raise e
    # The row is marked deleted before the delete job is queued. So if it isn't
    # yet, that job is still to come and will find everything made here.
    if update_server_db(server_id, container_id=container_id, status_message=None, **on_success) is False:
        return _clean_up(server_id, name)
    return "Finished"


def create_server(server_id: int, name: str, spec: dict):
    logger.info(f"Creating server {name} with image {spec['image']}")
    return _run(server_id, name, "create", lambda backend: backend.create(server_id, name, spec),
                state="running", created=datetime.datetime.now(datetime.timezone.utc))


def recreate_server(server_id: int, name: str, spec: dict):
    """
    Applies new settings to a server, keeping its data. Goes back to the old
    settings if it can't start with the new ones.
    """
    logger.info(f"Recreating server {name} with new settings")
    return _run(server_id, name, "apply settings", lambda backend: backend.recreate(server_id, name, spec),
                state="running")


def start_server(server_id: int, name: str):
    logger.info(f"Starting server {name}")
    return _run(server_id, name, "start", lambda backend: backend.start(server_id, name), state="running")


def stop_server(server_id: int, name: str):
    logger.info(f"Stopping server {name}")
    return _run(server_id, name, "stop", lambda backend: backend.stop(server_id, name),
                settled_state="running", state="exited")


def restart_server(server_id: int, name: str):
    logger.info(f"Restarting server {name}")
    return _run(server_id, name, "restart", lambda backend: backend.restart(server_id, name), state="running")


def delete_server(server_id: int, name: str):
    """
    Removes a server and its data. The API has already marked the row deleted
    and renamed it, so there is nothing to update.
    """
    logger.info(f"Deleting server {name}")
    try:
        get_backend().delete(server_id, name)
        return "Finished"
    except Exception as e:
        logger.error(f"Failed to delete server {name}: {_backend.error_message(e) if _backend else e}")
        raise
