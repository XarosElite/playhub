"""
Runtime settings from the environment. An empty variable counts as unset,
because Compose passes unset ones through as "".

    GAME_RUNTIME                   docker | kubernetes | none (default: none)
    GAME_PORT_MIN / GAME_PORT_MAX  range server ports are allocated from (default: 10000-10250)
    KUBE_NAMESPACE                 namespace of the game servers (default: playhub-games)
    KUBE_SERVICE_TYPE              LoadBalancer | NodePort | ClusterIP (default: NodePort)

The remaining KUBE_* variables only concern the worker.
"""
import logging
import os
import re

RUNTIMES = ("docker", "kubernetes", "none")
SERVICE_TYPES = ("LoadBalancer", "NodePort", "ClusterIP")
NODE_PORT_MIN, NODE_PORT_MAX = 30000, 32767

NO_RUNTIME_MESSAGE = "No game runtime is configured (set GAME_RUNTIME)"

_NAMESPACE_FORMAT = re.compile(r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?")


class RuntimeConfigError(Exception):
    """The runtime's environment variables are invalid."""


def _env(name: str, default: str) -> str:
    return os.environ.get(name, "").strip() or default


def runtime_name() -> str:
    name = _env("GAME_RUNTIME", "none")
    if name not in RUNTIMES:
        raise RuntimeConfigError(f"GAME_RUNTIME must be one of {', '.join(RUNTIMES)} (got '{name}')")
    return name


def _port(name: str, default: int) -> int:
    value = _env(name, str(default))
    if not re.fullmatch(r"[0-9]{1,5}", value) or not 1 <= int(value) <= 65535:
        raise RuntimeConfigError(f"{name} must be a port number between 1 and 65535 (got '{value}')")
    return int(value)


def port_range() -> tuple[int, int]:
    """The first and last port servers may use (both inclusive)."""
    low, high = _port("GAME_PORT_MIN", 10000), _port("GAME_PORT_MAX", 10250)
    if low > high:
        raise RuntimeConfigError(f"GAME_PORT_MIN ({low}) must not be greater than GAME_PORT_MAX ({high})")
    return low, high


def kube_namespace() -> str:
    namespace = _env("KUBE_NAMESPACE", "playhub-games")
    if not _NAMESPACE_FORMAT.fullmatch(namespace):
        raise RuntimeConfigError(f"KUBE_NAMESPACE is not a valid namespace name (got '{namespace}')")
    return namespace


def kube_service_type() -> str:
    service_type = _env("KUBE_SERVICE_TYPE", "NodePort")
    if service_type not in SERVICE_TYPES:
        raise RuntimeConfigError(f"KUBE_SERVICE_TYPE must be one of {', '.join(SERVICE_TYPES)} (got '{service_type}')")
    return service_type


def validate_runtime_config() -> str:
    """Checks the settings on startup. Returns the runtime's name, or raises RuntimeConfigError."""
    name = runtime_name()
    low, high = port_range()
    if name == "kubernetes":
        kube_namespace()
        if kube_service_type() == "NodePort" and not NODE_PORT_MIN <= low <= high <= NODE_PORT_MAX:
            raise RuntimeConfigError(
                f"With KUBE_SERVICE_TYPE=NodePort, GAME_PORT_MIN and GAME_PORT_MAX must be within "
                f"{NODE_PORT_MIN}-{NODE_PORT_MAX} (got {low}-{high})"
            )
    if name == "none":
        logging.warning(f"{NO_RUNTIME_MESSAGE}: servers can't be created or controlled")
    else:
        logging.info(f"Game runtime: {name}, server ports {low}-{high}")
    return name
