"""
Background monitor for game servers. Every few seconds it:

* reconciles each server's DB state with the game runtime (e.g. a server whose
  container crashed is marked exited, with the exit code, and an activity
  event is recorded),
* gives servers whose job was cut off (e.g. the worker was killed) a state again,
* samples CPU and memory for running servers, keeping a short history for
  the dashboard sparklines,
* reads player counts for games that support a status query.

Results are kept in memory and attached to server payloads by the routers.
"""
import datetime
import logging
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

from sqlalchemy import select, update

from app.database import SessionLocal
from app.internal import a2s
from app.internal.config import GAMES, status_port_offset
from app.internal.events import record_event
from app.internal.jobs import servers_with_jobs
from app.internal.mcping import ping
from app.internal.runtime import Inspection, ServerRef, Stats, Status, get_runtime, runtime_name
from app.models.servers import SETTLED_STATES, TRANSITIONAL_STATES, Server, ServerEvent

POLL_SECONDS = 3
HISTORY_LENGTH = 40  # ~2 minutes at POLL_SECONDS
# How long a running server may be pending (e.g. moving to another node) before it is marked failed.
PENDING_GRACE_SECONDS = 120
# How long a server may be e.g. "starting" without a job for it. Jobs are queued just after the state is
# set, and are in no list for a moment when a worker picks them up.
INTERRUPTED_GRACE_SECONDS = 30
# A server that keeps crashing and being restarted gets one activity event per this long.
CRASH_EVENT_INTERVAL = datetime.timedelta(hours=1)

_lock = threading.Lock()
_live: dict[int, dict] = {}
_history: dict[int, deque] = {}
_pending_since: dict[int, float] = {}
_jobless_since: dict[int, float] = {}
_stop = threading.Event()
_thread: Optional[threading.Thread] = None
_executor = ThreadPoolExecutor(max_workers=8, thread_name_prefix="live")


def get_live(server_id: int, with_history: bool = True) -> Optional[dict]:
    """Latest stats for a running server, or None."""
    with _lock:
        snapshot = _live.get(server_id)
        if snapshot is None:
            return None
        result = dict(snapshot)
        if with_history:
            result["history"] = list(_history.get(server_id, ()))
        return result


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _settle(db, server: Server, state: str, message: Optional[str], event: Optional[str] = None) -> None:
    """
    Moves a server to another settled state, unless something else (a user's
    action or the worker) has changed its state since this poll read it.
    """
    changed = db.execute(
        update(Server)
        .where(Server.id == server.id, Server.state == server.state)
        .values(state=state, status_message=message)
        .execution_options(synchronize_session=False)
    )
    if changed.rowcount and event:
        record_event(db, server, None, event, message)


def _crashed_recently(db, server: Server) -> bool:
    """Whether the latest activity is a crash that was recorded not long ago."""
    latest = db.scalars(
        select(ServerEvent)
        .where(ServerEvent.server_id == server.id,
               ServerEvent.created > datetime.datetime.now(datetime.timezone.utc) - CRASH_EVENT_INTERVAL)
        .order_by(ServerEvent.id.desc())
        .limit(1)
    ).first()
    return latest is not None and latest.action == "crashed"


def _settle_interrupted(db, server: Server, found: Inspection) -> None:
    """Gives a server whose job was cut off the state it is really in, and says how to go on."""
    doing = server.state
    interrupted = f"PlayHub was interrupted while {doing} this server"
    again = f"{interrupted}. Save its settings to try again"
    if found.status == Status.RUNNING:
        # An update may not have been applied yet. The other jobs have nothing left to do.
        state, message = "running", again if doing == "updating" else None
    elif found.status == Status.MISSING:
        state, message = "failed", again
    elif doing == "stopping":
        state, message = "exited", None
    else:
        # If it is still coming up, the next polls mark it running.
        state, message = "exited", again if doing == "updating" else f"{interrupted}. Start it to try again"
    _settle(db, server, state, message)
    record_event(db, server, None, "failed", interrupted)


def _find_interrupted(servers: list[Server]) -> set[int]:
    """Ids of the servers that wait for a job which no longer exists."""
    waiting = {server.id for server in servers if server.state in TRANSITIONAL_STATES}
    try:
        jobless = waiting - servers_with_jobs() if waiting else set()
    except Exception as e:
        logging.warning(f"Can't tell which jobs are running: {e}")
        jobless = set()
    for server_id in set(_jobless_since) - jobless:
        del _jobless_since[server_id]
    now = time.monotonic()
    return {server_id for server_id in jobless
            if now - _jobless_since.setdefault(server_id, now) >= INTERRUPTED_GRACE_SECONDS}


def _reconcile(db, server: Server, found: Inspection) -> None:
    """Fix up a settled server's state if the runtime disagrees."""
    if server.state != "running" or found.status != Status.PENDING:
        _pending_since.pop(server.id, None)
    if server.state not in SETTLED_STATES:
        return  # a job is in flight; the worker will settle it

    if found.status == Status.MISSING:
        if server.state != "failed" and server.container_id:
            _settle(db, server, "failed", found.message, "missing")
    elif found.status == Status.RUNNING:
        if server.state != "running":
            _settle(db, server, "running", None)
    elif server.state == "running":
        if found.status == Status.EXITED:
            repeated = found.restarts and _crashed_recently(db, server)
            _settle(db, server, "exited", found.message, None if repeated else found.event)
        elif found.status == Status.FAILED:
            _settle(db, server, "failed", found.message, found.event)
        elif time.monotonic() - _pending_since.setdefault(server.id, time.monotonic()) >= PENDING_GRACE_SECONDS:
            _settle(db, server, "failed", f"Not running. {found.message}", "failed")
    elif server.state == "exited":
        # A crashed server the runtime is still trying to restart: keep its message current.
        if found.status == Status.FAILED:
            _settle(db, server, "failed", found.message, found.event)
        elif found.status == Status.EXITED and found.restarts and found.message != server.status_message:
            _settle(db, server, "exited", found.message)


def _players(runtime, server: ServerRef, game_type: str) -> Optional[dict]:
    game = GAMES.get(game_type)
    if game is None or game["status_query"] == "none" or not server.port:
        return None
    query = ping if game["status_query"] == "minecraft" else a2s.query
    try:
        host, port = runtime.ping_address(server)
        return query(host, port + status_port_offset(game))
    except Exception:
        return None  # not accepting connections yet (still booting) or unreachable


def poll_once() -> None:
    if runtime_name() == "none":
        return
    runtime = get_runtime()
    with SessionLocal() as db:
        servers = db.scalars(select(Server).where(Server.state != "deleted")).all()
        found = runtime.inspect([ServerRef.of(s) for s in servers])
        interrupted = _find_interrupted(servers)
        for server in servers:
            if server.id in interrupted:
                _settle_interrupted(db, server, found[server.id])
            else:
                _reconcile(db, server, found[server.id])
        db.commit()
        running = [
            (ServerRef.of(s), s.game_type)
            for s in servers
            if s.state == "running" and found[s.id].status == Status.RUNNING
        ]

    stats = runtime.stats([(server, found[server.id]) for server, _ in running])
    players = _executor.map(lambda item: _players(runtime, *item), running)
    samples = []
    for (server, _), online in zip(running, players):
        usage = stats.get(server.id) or Stats()
        samples.append((server.id, {
            "cpu_pct": usage.cpu_pct,
            "mem_used_mb": usage.mem_used_mb,
            "mem_limit_mb": usage.mem_limit_mb,
            "players": online,
            "started_at": found[server.id].started_at,
        }))
    now = _now_iso()
    with _lock:
        running_ids = {server_id for server_id, _ in samples}
        for server_id in list(_live):
            if server_id not in running_ids:
                _live.pop(server_id, None)
                _history.pop(server_id, None)
        for server_id, snapshot in samples:
            snapshot["updated"] = now
            _live[server_id] = snapshot
            history = _history.setdefault(server_id, deque(maxlen=HISTORY_LENGTH))
            history.append({"time": now, "cpu_pct": snapshot["cpu_pct"], "mem_used_mb": snapshot["mem_used_mb"]})


def _run():
    last_error_log = 0.0
    while not _stop.is_set():
        started = time.monotonic()
        try:
            poll_once()
        except Exception as e:
            if time.monotonic() - last_error_log > 60:
                logging.warning(f"Server monitor poll failed: {e}")
                last_error_log = time.monotonic()
        _stop.wait(max(0.0, POLL_SECONDS - (time.monotonic() - started)))


def start_monitor():
    global _thread
    if _thread is None:
        _stop.clear()
        _thread = threading.Thread(target=_run, name="server-monitor", daemon=True)
        _thread.start()


def stop_monitor():
    _stop.set()
