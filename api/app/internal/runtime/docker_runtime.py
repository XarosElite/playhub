"""Game servers as containers on a Docker host (see DOCKER_HOST), found by container id or name."""
import logging
import os
import socket
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

import docker

from app.internal.runtime.base import (
    GameRuntime,
    Inspection,
    LogStream,
    RuntimeUnavailable,
    ServerRef,
    Stats,
    Status,
    TerminalSession,
)

# Address the API uses to reach game servers' published ports on the Docker host.
GAME_HOST = os.environ.get("GAME_HOST", "host.docker.internal")
SHELLS = ("/bin/sh", "/bin/bash")

_client = None
_lock = threading.Lock()


def new_docker_client() -> docker.DockerClient:
    return docker.DockerClient(base_url=os.environ.get("DOCKER_HOST", "tcp://docker-proxy:2375"))


def get_docker() -> docker.DockerClient:
    """Lazily created so the API can start even if the Docker proxy is down."""
    global _client
    with _lock:
        if _client is None:
            _client = new_docker_client()
        return _client


def _target(server: ServerRef) -> str:
    return server.container_id or server.name


def _memory_mb(stats: dict) -> tuple[Optional[float], Optional[float]]:
    mem = stats.get("memory_stats") or {}
    usage = mem.get("usage")
    if usage is None:
        return None, None
    detail = mem.get("stats") or {}
    # Exclude reclaimable page cache, like `docker stats` does.
    cache = detail.get("inactive_file") or detail.get("total_inactive_file") or 0
    limit = mem.get("limit")
    return round((usage - cache) / 2**20, 1), (round(limit / 2**20, 1) if limit else None)


class DockerLogStream(LogStream):
    def __init__(self, client, stream):
        self._client = client
        self._stream = stream

    def __iter__(self):
        return iter(self._stream)

    def close(self):
        self._stream.close()
        self._client.close()


class DockerTerminal(TerminalSession):
    def __init__(self, client, sock):
        self._client = client
        self._sock = sock._sock if hasattr(sock, "_sock") else sock

    def recv(self) -> bytes:
        try:
            return self._sock.recv(4096)
        except Exception:
            return b""

    def send(self, data: bytes) -> None:
        self._sock.sendall(data)

    def close(self) -> None:
        # shutdown() (unlike close()) wakes the thread blocked in recv() and
        # tells Docker the session is over, so the shell in the container exits.
        for end in (lambda: self._sock.shutdown(socket.SHUT_RDWR), self._sock.close, self._client.close):
            try:
                end()
            except Exception:
                pass


class DockerRuntime(GameRuntime):
    name = "docker"

    def __init__(self):
        # Last CPU counters by container id, to work out the use between samples.
        self._prev_cpu: dict[str, tuple[int, int]] = {}
        self._executor = ThreadPoolExecutor(max_workers=8, thread_name_prefix="docker-stats")

    def inspect(self, servers):
        client = get_docker()
        return {server.id: self._inspect(client, server) for server in servers}

    def _inspect(self, client, server: ServerRef) -> Inspection:
        try:
            container = client.containers.get(_target(server))
        except docker.errors.NotFound:
            return Inspection(Status.MISSING, message="The server's container no longer exists")
        state = container.attrs.get("State") or {}
        if container.status == "running":
            return Inspection(Status.RUNNING, started_at=state.get("StartedAt"), handle=container)
        exit_code = state.get("ExitCode")
        return Inspection(Status.EXITED, exit_code=exit_code, handle=container,
                          message=f"Stopped unexpectedly (exit code {exit_code})")

    def stats(self, running):
        samples = self._executor.map(lambda item: self._stats(item[0], item[1].handle), running)
        return {server.id: sample for (server, _), sample in zip(running, samples)}

    def _stats(self, server: ServerRef, container) -> Stats:
        try:
            stats = container.stats(stream=False, one_shot=True)
            cpu_pct = self._cpu_percent(container.id, stats)
            mem_used_mb, mem_limit_mb = _memory_mb(stats)
            return Stats(cpu_pct, mem_used_mb, mem_limit_mb)
        except Exception as e:
            logging.debug(f"Stats failed for server {server.id}: {e}")
            return Stats()

    def _cpu_percent(self, container_id: str, stats: dict) -> Optional[float]:
        """CPU use as a percentage of the whole host, from the change since the last sample."""
        cpu = stats.get("cpu_stats") or {}
        total = (cpu.get("cpu_usage") or {}).get("total_usage")
        system = cpu.get("system_cpu_usage")
        if total is None or system is None:
            return None
        previous = self._prev_cpu.get(container_id)
        self._prev_cpu[container_id] = (total, system)
        if previous is None:
            return None
        d_total, d_system = total - previous[0], system - previous[1]
        if d_system <= 0 or d_total < 0:
            return 0.0
        return round(d_total / d_system * 100, 1)

    def ping_address(self, server):
        return GAME_HOST, server.port

    def logs(self, server, tail):
        # Streams get their own client, so closing one can't affect the monitor's connections.
        client = new_docker_client()
        try:
            stream = client.api.logs(_target(server), stream=True, follow=True, tail=tail, timestamps=False)
        except Exception:
            client.close()
            raise
        return DockerLogStream(client, stream)

    def terminal(self, server):
        try:
            client = new_docker_client()
        except Exception as e:
            raise RuntimeUnavailable(f"Error connecting to Docker API: {e}") from e
        for shell in SHELLS:
            try:
                exec_inst = client.api.exec_create(container=_target(server), cmd=[shell],
                                                   stdin=True, stdout=True, stderr=True, tty=True)
                sock = client.api.exec_start(exec_inst["Id"], detach=False, tty=True, stream=False, socket=True)
                return DockerTerminal(client, sock)
            except Exception as e:
                error = e
        client.close()
        raise RuntimeUnavailable(f"Error starting container terminal exec session: {error}") from error
