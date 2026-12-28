"""Picks the backend that runs the game servers (GAME_RUNTIME)."""
import os

RUNTIMES = ("docker", "kubernetes", "none")


class ServerDeleted(Exception):
    """The server was deleted while a job was working on it."""


class RolledBack(Exception):
    """New settings couldn't be applied (``cause``); the server is back in ``state`` with its old ones."""

    def __init__(self, cause: Exception, state: str):
        super().__init__(str(cause))
        self.cause = cause
        self.state = state


def protocols(entry: dict) -> list[str]:
    """The protocols of a spec's port."""
    return ["tcp", "udp"] if entry["protocol"] == "both" else [entry["protocol"]]


def game_runtime() -> str:
    value = os.environ.get("GAME_RUNTIME", "").strip() or "none"
    if value not in RUNTIMES:
        raise ValueError(f"GAME_RUNTIME must be docker, kubernetes or none, not '{value}'")
    return value


def create_backend():
    """
    The configured backend. Each one's libraries are only imported when it is
    used. Raises ValueError if the configuration is invalid.
    """
    runtime = game_runtime()
    if runtime == "docker":
        from tasks.docker_backend import DockerBackend
        return DockerBackend()
    if runtime == "kubernetes":
        from tasks.kubernetes_backend import KubernetesBackend, KubernetesSettings
        return KubernetesBackend(KubernetesSettings.from_env())
    raise ValueError("No game runtime is configured (set GAME_RUNTIME to docker or kubernetes)")
