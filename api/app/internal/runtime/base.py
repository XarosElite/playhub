"""The interface between the API and whatever runs the game servers."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any, Iterator, Optional


class RuntimeUnavailable(Exception):
    """The runtime can't do what was asked. The message is shown to the user."""


@dataclass(frozen=True)
class ServerRef:
    """What a runtime needs to know about a server, usable outside a DB session."""
    id: int
    name: str
    container_id: Optional[str]
    port: Optional[int]

    @classmethod
    def of(cls, server) -> "ServerRef":
        return cls(id=server.id, name=server.name, container_id=server.container_id, port=server.port)


class Status(str, Enum):
    RUNNING = "running"
    PENDING = "pending"  # meant to be running and may be soon, e.g. moving to another node
    EXITED = "exited"    # exists, but isn't running
    FAILED = "failed"    # can't run, e.g. its image can't be downloaded
    MISSING = "missing"


@dataclass(frozen=True)
class Inspection:
    status: Status
    exit_code: Optional[int] = None
    started_at: Optional[str] = None
    # Shown to the user when this isn't the state the server should be in.
    message: Optional[str] = None
    # Activity to record when a running server is found like this.
    event: str = "crashed"
    # The runtime restarts the server by itself.
    restarts: bool = False
    # Implementation detail, handed back to stats().
    handle: Any = None


@dataclass(frozen=True)
class Stats:
    cpu_pct: Optional[float] = None  # of the whole host
    mem_used_mb: Optional[float] = None
    mem_limit_mb: Optional[float] = None


class LogStream(ABC):
    """Iterating blocks until there is output, and ends when the server stops or the stream is closed."""

    @abstractmethod
    def __iter__(self) -> Iterator[bytes]: ...

    @abstractmethod
    def close(self) -> None:
        """Ends the stream, waking a thread blocked iterating it."""


class TerminalSession(ABC):
    @abstractmethod
    def recv(self) -> bytes:
        """Blocks until there is output. Empty once the session is over."""

    @abstractmethod
    def send(self, data: bytes) -> None: ...

    @abstractmethod
    def close(self) -> None:
        """Ends the shell, waking a thread blocked in recv()."""


class GameRuntime(ABC):
    name: str

    @abstractmethod
    def inspect(self, servers: list[ServerRef]) -> dict[int, Inspection]:
        """
        The servers' current status by server id. Raises if the runtime can't be
        reached, so that an outage is never mistaken for servers having stopped.
        """

    @abstractmethod
    def stats(self, running: list[tuple[ServerRef, Inspection]]) -> dict[int, Stats]:
        """CPU and memory of running servers by server id. Values that aren't available are None."""

    @abstractmethod
    def ping_address(self, server: ServerRef) -> tuple[str, int]:
        """Where the API can reach the server's game port."""

    @abstractmethod
    def logs(self, server: ServerRef, tail: int) -> LogStream:
        """The last ``tail`` lines, then new output as it is written."""

    @abstractmethod
    def terminal(self, server: ServerRef) -> TerminalSession:
        """An interactive shell next to the game."""
