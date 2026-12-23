"""Starting the worker and choosing its backend."""
import os
import subprocess
import sys
from pathlib import Path

import fakeredis
import pytest
from rq import Queue, SimpleWorker

from tasks import runtime

WORKER_DIR = Path(__file__).resolve().parent.parent


def run_python(*args, **env):
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("KUBE", "GAME_"))}
    return subprocess.run([sys.executable, *args], cwd=WORKER_DIR, env={**clean, "HOME": "/nonexistent", **env},
                          capture_output=True, text=True, timeout=60)


@pytest.mark.parametrize("env, message", [
    ({}, "No game runtime is configured"),
    ({"GAME_RUNTIME": ""}, "No game runtime is configured"),
    ({"GAME_RUNTIME": "none"}, "No game runtime is configured"),
    ({"GAME_RUNTIME": "podman"}, "GAME_RUNTIME must be docker, kubernetes or none, not 'podman'"),
    ({"GAME_RUNTIME": "kubernetes", "KUBE_SERVICE_TYPE": "Ingress"}, "KUBE_SERVICE_TYPE must be"),
    ({"GAME_RUNTIME": "kubernetes"}, "No Kubernetes access"),
])
def test_exits_with_a_clear_message(env, message):
    result = run_python("worker.py", **env)
    assert result.returncode == 1
    assert message in result.stderr
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize("module, library", [
    ("tasks.kubernetes_backend", "docker"), ("tasks.docker_backend", "kubernetes"),
    ("tasks.gamejobs", "docker"), ("tasks.gamejobs", "kubernetes"),
])
def test_a_backend_does_not_need_the_other_ones_library(module, library):
    result = run_python("-c", f"import sys; sys.modules['{library}'] = None; import {module}")
    assert result.returncode == 0, result.stderr


def test_runtime_names_are_lowercase(monkeypatch):
    """As in the API, so the two never disagree."""
    monkeypatch.setenv("GAME_RUNTIME", "docker")
    assert runtime.game_runtime() == "docker"
    monkeypatch.setenv("GAME_RUNTIME", "Docker")
    with pytest.raises(ValueError):
        runtime.game_runtime()


def test_game_passwords_are_not_logged(add_server, kube, caplog):
    """Runs a job through RQ the way worker.py does."""
    from kubernetes.client.exceptions import ApiException
    kube.fail[("create", "stateful_set")] = ApiException(status=500, reason="boom")
    connection = fakeredis.FakeStrictRedis()
    queue = Queue("default", connection=connection)
    spec = {"game_type": "minecraft", "image": "game", "env": {"ADMIN_PASSWORD": "hunter2"}, "port": 30000,
            "internal_port": 25565, "protocol": "tcp", "data_path": "/data", "resources": {}}
    queue.enqueue("tasks.gamejobs.create_server", add_server(), "mc1", spec)
    with caplog.at_level("DEBUG"):
        SimpleWorker([queue], connection=connection, log_job_description=False).work(burst=True)
    assert "Failed to create server mc1" in caplog.text
    assert "hunter2" not in caplog.text
