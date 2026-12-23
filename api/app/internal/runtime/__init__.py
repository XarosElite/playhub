"""
Where game servers run. GAME_RUNTIME selects the implementation:

    docker      containers on a Docker host (docker_runtime.py)
    kubernetes  one StatefulSet pod per server (kubernetes_runtime.py)
    none        nothing: servers can be viewed but not created or controlled

The API only observes servers through this interface (status, stats, logs and
terminals); creating and changing them is the worker's job.
"""
import threading
from typing import Optional

from app.internal.runtime.base import (  # noqa: F401 – re-exported
    GameRuntime,
    Inspection,
    LogStream,
    RuntimeUnavailable,
    ServerRef,
    Stats,
    Status,
    TerminalSession,
)
from app.internal.runtime.settings import (  # noqa: F401 – re-exported
    NO_RUNTIME_MESSAGE,
    RuntimeConfigError,
    port_range,
    runtime_name,
    validate_runtime_config,
)

_runtime: Optional[GameRuntime] = None
_lock = threading.Lock()


def _create(name: str) -> GameRuntime:
    # Imported on demand: the Kubernetes client is large and most installs don't need it.
    if name == "docker":
        from app.internal.runtime.docker_runtime import DockerRuntime
        return DockerRuntime()
    if name == "kubernetes":
        from app.internal.runtime.kubernetes_runtime import KubernetesRuntime
        return KubernetesRuntime()
    from app.internal.runtime.none_runtime import NoRuntime
    return NoRuntime()


def get_runtime() -> GameRuntime:
    """The configured runtime, shared by the whole process. Doesn't connect to anything yet."""
    global _runtime
    name = runtime_name()
    with _lock:
        if _runtime is None or _runtime.name != name:
            _runtime = _create(name)
        return _runtime
