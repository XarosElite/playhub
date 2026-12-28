"""Runs each game server as a container, named after the server, on one Docker host."""
import logging
import os
import re
import time

import docker

from tasks.runtime import RolledBack, protocols

logger = logging.getLogger("rq.worker")

# How long to wait for a game to save and shut down before Docker kills it.
# Big worlds take a while to save. A game that is done sooner stops sooner.
STOP_TIMEOUT_SECONDS = 120
SERVER_LABEL = "playhub.server-id"


def volume_name(name):
    return f"playhub-{name}-data"


def _volumes(name, data_path):
    """Named volume holding the game's data, so it survives recreating the container."""
    if not data_path:
        return None
    return {volume_name(name): {"bind": data_path, "mode": "rw"}}


def _run_kwargs(server_id, name, spec):
    published = {}
    for entry in [spec, *spec.get("ports", [])]:
        for protocol in protocols(entry):
            published[f"{entry['internal_port']}/{protocol}"] = str(entry["port"]) if entry["port"] else None
    kwargs = dict(image=spec["image"], name=name, labels={SERVER_LABEL: str(server_id)}, environment=spec["env"], detach=True, ports=published,
                  # PlayHub doesn't use the images' health checks, and LinuxGSM's can start a second copy of a game
                  # that is still starting. Kubernetes ignores them too.
                  healthcheck={"test": ["NONE"]})
    if spec.get("command"):
        kwargs.update(entrypoint=spec["command"], command=[])
    return kwargs


class DockerBackend:
    named_by_id = False

    def __init__(self, client=None):
        self._client = client

    @property
    def client(self):
        if self._client is None:
            self._client = docker.DockerClient(base_url=os.environ.get("DOCKER_HOST", "tcp://docker-proxy:2375"))
        return self._client

    @staticmethod
    def error_message(e: Exception) -> str:
        if isinstance(e, docker.errors.APIError) and e.explanation:
            return str(e.explanation)
        return str(e) or type(e).__name__

    def _get(self, server_id, name):
        """
        The server's container. If a worker was killed in the middle of recreate(),
        the old container may still have its temporary name: gives it its own back.
        """
        try:
            return self.client.containers.get(name)
        except docker.errors.NotFound:
            replaced = [c for c in self.client.containers.list(all=True, filters={"label": f"{SERVER_LABEL}={server_id}"})
                        if re.fullmatch(re.escape(name) + r"-replaced-[0-9]+", c.name)]
            if not replaced:
                raise
            container = max(replaced, key=lambda c: int(c.name.rsplit("-", 1)[1]))
            logger.warning(f"Restoring {container.name}, left by an interrupted job")
            container.rename(name)
            return container

    def create(self, server_id, name, spec) -> str:
        try:
            self.client.containers.get(name).remove(force=True)
        except docker.errors.NotFound:
            pass
        container = self.client.containers.run(volumes=_volumes(name, spec["data_path"]), **_run_kwargs(server_id, name, spec))
        return container.id

    def recreate(self, server_id, name, spec) -> str:
        """
        Replaces a server's container with one using new settings, keeping its data.
        Containers created before named volumes were introduced keep their data by
        inheriting the old container's volumes. Rolls back to the old container if
        the new one can't be created.
        """
        client = self.client
        try:
            old = self._get(server_id, name)
        except docker.errors.NotFound:
            return self.create(server_id, name, spec)

        was_running = old.status == "running"
        data_path = spec["data_path"]
        mounts = old.attrs.get("Mounts") or []
        has_named_volume = any(m.get("Name") == volume_name(name) for m in mounts)
        run_kwargs = _run_kwargs(server_id, name, spec)
        if data_path and (has_named_volume or not mounts):
            run_kwargs["volumes"] = _volumes(name, data_path)
        elif mounts:
            run_kwargs["volumes_from"] = [old.id]

        backup_name = f"{name}-replaced-{int(time.time())}"
        try:
            old.stop(timeout=STOP_TIMEOUT_SECONDS)
            old.rename(backup_name)
            new = client.containers.run(**run_kwargs)
        except Exception as e:
            # Put the old container back the way it was. If the new container was
            # created but failed to start (e.g. its port is taken), it holds the
            # name, so remove it first. Its data volumes are shared with the old
            # container, so they are kept.
            try:
                leftover = client.containers.get(name)
                if leftover.id != old.id:
                    leftover.remove(force=True)
            except docker.errors.NotFound:
                pass
            except Exception as cleanup_error:
                logger.error(f"Failed to remove the new container for {name}: {cleanup_error}")
            try:
                old.reload()
                if old.name == backup_name:
                    old.rename(name)
                if was_running:
                    old.start()
            except Exception as restore_error:
                logger.error(f"Failed to restore old container for {name}: {restore_error}")
            raise RolledBack(e, "running" if was_running else "exited") from e

        try:
            old.remove()  # keeps volumes; the new container uses them
        except Exception as e:
            logger.warning(f"Could not remove replaced container {backup_name}: {e}")
        return new.id

    # start() and restart() return the container's id, in case an interrupted job didn't get to save it.
    def start(self, server_id, name) -> str:
        container = self._get(server_id, name)
        container.start()
        return container.id

    def stop(self, server_id, name):
        self.client.containers.get(name).stop(timeout=STOP_TIMEOUT_SECONDS)

    def restart(self, server_id, name) -> str:
        container = self._get(server_id, name)
        container.restart(timeout=STOP_TIMEOUT_SECONDS)
        return container.id

    def delete(self, server_id, name):
        try:
            self.client.containers.get(name).remove(force=True, v=True)
        except docker.errors.NotFound:
            pass
        try:
            self.client.volumes.get(volume_name(name)).remove(force=True)
        except docker.errors.NotFound:
            pass
