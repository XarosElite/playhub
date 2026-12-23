"""No runtime: PlayHub is a read-only view of what's in the database."""
from app.internal.runtime.base import GameRuntime, RuntimeUnavailable
from app.internal.runtime.settings import NO_RUNTIME_MESSAGE


class NoRuntime(GameRuntime):
    name = "none"

    def inspect(self, servers):
        raise RuntimeUnavailable(NO_RUNTIME_MESSAGE)

    def stats(self, running):
        return {}

    def ping_address(self, server):
        raise RuntimeUnavailable(NO_RUNTIME_MESSAGE)

    def logs(self, server, tail):
        raise RuntimeUnavailable(NO_RUNTIME_MESSAGE)

    def terminal(self, server):
        raise RuntimeUnavailable(NO_RUNTIME_MESSAGE)
