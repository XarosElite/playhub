import os
import re
from typing import Annotated, Optional, Any
from fastapi import Depends, Request, HTTPException
from redis import Redis
from rq import Queue
from sqlalchemy import select
from pydantic import BaseModel

from app.database import get_db
from app.models.servers import Server, ServerPort
from app.internal.config import GAMES, EnvironmentValidationError, validate_environment
from app.internal.runtime import port_range, runtime_name

# ---------------------------------------------------------------------------
# Redis
# ---------------------------------------------------------------------------
REDIS_URL = os.environ.get("REDIS_URL", "").strip() or "redis://redis:6379/0"
redis_conn = Redis.from_url(REDIS_URL)
redis_queue = Queue("default", connection=redis_conn)


async def get_redis() -> Redis:
    return redis_conn


async def get_redis_queue() -> Queue:
    return redis_queue


r_queue = Annotated[Queue, Depends(get_redis_queue)]

# ---------------------------------------------------------------------------
# Server creation payload
# ---------------------------------------------------------------------------
class CreateServerPayload(BaseModel):
    name: str
    game_type: str
    # Typed settings keyed by field name (stored in the DB).
    settings: dict[str, Any]
    # String env vars keyed by container env var name (passed to Docker).
    container_env: dict[str, str]


SERVER_NAME_MIN_LENGTH = 3
SERVER_NAME_MAX_LENGTH = 36
# Kubernetes servers get the ID "gs-<number>"; a server with such a name could be mistaken for another.
_RESERVED_NAME_FORMAT = re.compile(r"gs-[0-9]+", re.IGNORECASE)
_SERVER_NAME_FORMAT = re.compile(r"[A-Za-z0-9]+(?:[._-][A-Za-z0-9]+)*")


def validate_server_name(name: str) -> Optional[str]:
    """
    The error for an invalid server name, or None. Names become Docker
    container and volume names, so only letters, digits and single . _ -
    separators are allowed. Mirrors validateServerName in the frontend.
    """
    if not SERVER_NAME_MIN_LENGTH <= len(name) <= SERVER_NAME_MAX_LENGTH:
        return f"Must be between {SERVER_NAME_MIN_LENGTH} and {SERVER_NAME_MAX_LENGTH} characters"
    if name[0] in "._-" or name[-1] in "._-":
        return 'Cannot start or end with ".", "_", or "-"'
    if re.search(r"[._-]{2,}", name):
        return 'Cannot contain sequential symbols like "..", "__", or "--"'
    if not _SERVER_NAME_FORMAT.fullmatch(name):
        return 'Can only contain letters, numbers, ".", "_", or "-"'
    return None


async def load_game_validator(request: Request) -> CreateServerPayload:
    """Validate a server-creation payload against the game's schema in games.yaml."""
    try:
        body = await request.json()
    except ValueError:
        raise HTTPException(status_code=400, detail="Request body must be JSON")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Request body must be an object")

    game_type = body.get("game_type")
    game = GAMES.get(game_type) if isinstance(game_type, str) else None
    if game is None:
        raise HTTPException(status_code=400, detail=f"Unsupported or missing game_type: '{game_type}'")

    server_name = body.get("name")
    if not isinstance(server_name, str) or not server_name.strip():
        raise HTTPException(status_code=422, detail="Server 'name' is required")
    name_error = validate_server_name(server_name.strip())
    if name_error:
        raise HTTPException(status_code=422, detail=f"Invalid server name: {name_error}")
    if runtime_name() == "kubernetes" and _RESERVED_NAME_FORMAT.fullmatch(server_name.strip()):
        raise HTTPException(status_code=422, detail='Invalid server name: Names like "gs-1" are reserved')

    try:
        settings, container_env = validate_environment(game, body.get("environment"))
    except EnvironmentValidationError as e:
        raise HTTPException(status_code=422, detail={"msg": str(e), "fields": e.errors})

    return CreateServerPayload(
        name=server_name.strip(),
        game_type=game_type,
        settings=settings,
        container_env=container_env,
    )


def is_port_available_on_host(port: int) -> bool:
    """Checks if a port can be bound on the local interface."""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(('0.0.0.0', port))
            return True
        except Exception:
            return False


def get_next_available_port(requested_port: Optional[int] = None, db = Depends(get_db), count: int = 1) -> int:
    """
    Dynamically finds the next available port using PostgreSQL database records and, with Docker, host
    socket checks (on Kubernetes the ports aren't on this machine). Defaults to automatically finding the
    next free port in the configured range (GAME_PORT_MIN to GAME_PORT_MAX). With a count, it is the first
    of that many free ports in a row.
    """
    lowest, highest = port_range()
    check_host = runtime_name() != "kubernetes"

    def is_free(first: int) -> bool:
        return all(port not in db_used_ports and (not check_host or is_port_available_on_host(port))
                   for port in range(first, first + count))

    # Deleted servers release their port (see release_name_and_port), so any port still on a row is taken.
    db_used_ports = {*db.scalars(select(Server.port).where(Server.port.is_not(None))), *db.scalars(select(ServerPort.port))}

    if requested_port and requested_port > 0 and is_free(requested_port):
        return requested_port

    for port in range(lowest, highest + 2 - count):
        if is_free(port):
            return port

    raise HTTPException(status_code=507, detail=f"No available server ports in the range {lowest}-{highest}")
