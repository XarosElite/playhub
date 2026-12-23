"""The Docker runtime (app/internal/runtime/docker_runtime.py). See also test_live.py and test_streams.py."""
import pytest

import app.internal.runtime.docker_runtime as docker_runtime
from app.internal.runtime import RuntimeUnavailable, ServerRef
from tests.fakes import stats_sample

SERVER = ServerRef(id=1, name="mc1", container_id="cid-mc1", port=10000)


@pytest.fixture
def runtime():
    return docker_runtime.DockerRuntime()


class TestCalculations:
    def test_cpu_percent_from_deltas(self, runtime):
        assert runtime._cpu_percent("c", stats_sample(100, 1000)) is None
        assert runtime._cpu_percent("c", stats_sample(350, 2000)) == 25.0

    def test_cpu_counter_reset_or_idle_host(self, runtime):
        runtime._cpu_percent("c", stats_sample(500, 1000))
        assert runtime._cpu_percent("c", stats_sample(100, 2000)) == 0.0  # container restarted
        assert runtime._cpu_percent("c", stats_sample(200, 2000)) == 0.0  # no system time passed

    def test_cpu_missing_fields(self, runtime):
        assert runtime._cpu_percent("c", {}) is None
        assert runtime._cpu_percent("c", {"cpu_stats": {"cpu_usage": {}}}) is None

    def test_cpu_is_tracked_per_container(self, runtime):
        runtime._cpu_percent("a", stats_sample(100, 1000))
        assert runtime._cpu_percent("b", stats_sample(500, 5000)) is None

    def test_memory_excludes_page_cache(self):
        assert docker_runtime._memory_mb(stats_sample(0, 0, mem_usage_mb=1024, mem_limit_mb=2048, inactive_file_mb=24)) == (1000.0, 2048.0)

    def test_memory_cgroup_v1_cache_key(self):
        stats = {"memory_stats": {"usage": 300 * 2**20, "limit": 0, "stats": {"total_inactive_file": 100 * 2**20}}}
        assert docker_runtime._memory_mb(stats) == (200.0, None)

    def test_memory_missing(self):
        assert docker_runtime._memory_mb({}) == (None, None)
        assert docker_runtime._memory_mb({"memory_stats": {}}) == (None, None)


class TestClients:
    def test_shared_client_is_created_lazily(self, monkeypatch):
        created = []

        class FakeClient:
            def __init__(self, base_url):
                created.append(base_url)

        monkeypatch.setattr(docker_runtime, "_client", None)
        monkeypatch.setattr(docker_runtime.docker, "DockerClient", FakeClient)
        monkeypatch.setenv("DOCKER_HOST", "tcp://proxy:2375")
        docker_runtime.DockerRuntime()
        assert created == []
        first = docker_runtime.get_docker()
        assert docker_runtime.get_docker() is first
        assert created == ["tcp://proxy:2375"]

    def test_failed_streams_close_their_client(self, runtime, docker_fake):
        docker_fake.api.logs_error = ConnectionError("proxy down")
        with pytest.raises(ConnectionError):
            runtime.logs(SERVER, 10)
        assert docker_fake.closed

    def test_failed_terminals_close_their_client(self, runtime, docker_fake):
        docker_fake.api.exec_fail_commands = {"/bin/sh", "/bin/bash"}
        with pytest.raises(RuntimeUnavailable):
            runtime.terminal(SERVER)
        assert docker_fake.closed
