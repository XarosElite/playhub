"""The Kubernetes runtime (app/internal/runtime/kubernetes_runtime.py) against a fake API server."""
import threading
import time

import pytest
from kubernetes import client

import app.internal.live as live
from app.internal.runtime import RuntimeUnavailable, ServerRef, Status, get_runtime
from app.internal.runtime import kubernetes_runtime
from app.models.servers import Server, ServerEvent
from tests.fake_kubernetes import STARTED, FakeKubernetes, make_pod, running, terminated, waiting


def ref(server_id=1):
    return ServerRef(id=server_id, name="mc1", container_id=f"gs-{server_id}", port=30001)


@pytest.fixture
def cluster():
    fake = FakeKubernetes()
    yield fake
    fake.close()


@pytest.fixture
def runtime(cluster, monkeypatch):
    monkeypatch.setenv("GAME_RUNTIME", "kubernetes")
    runtime = get_runtime()
    runtime._configuration = cluster.configuration()
    monkeypatch.setattr(runtime, "_exec_client", lambda: client.ApiClient(cluster.configuration("exec")))
    return runtime


@pytest.fixture
def inspect(cluster, runtime):
    def inspect(*args, **kwargs):
        cluster.add_server(1, *args, **kwargs)
        return runtime.inspect([ref()])[1]
    return inspect


# ---------------------------------------------------------------------------
# Status
# ---------------------------------------------------------------------------
class TestInspect:
    def test_running(self, inspect):
        found = inspect()
        assert found.status == Status.RUNNING
        assert found.started_at.replace("+00:00", "Z") == STARTED

    def test_scaled_to_zero_is_stopped_even_while_the_pod_shuts_down(self, inspect):
        found = inspect(running(), replicas=0)
        assert (found.status, found.event, found.restarts) == (Status.EXITED, "stopped", False)

    @pytest.mark.parametrize("container, message", [
        (terminated(137), "Stopped unexpectedly (exit code 137). Restarting it"),
        (terminated(137, "OOMKilled"), "Ran out of memory (its limit is 3072 MB). Restarting it"),
        (waiting("CrashLoopBackOff", "back-off 5m0s", last=terminated(1)), "Keeps crashing (exit code 1). Retrying automatically"),
        (waiting("CrashLoopBackOff", last=terminated(137, "OOMKilled")), "Keeps running out of memory (its limit is 3072 MB)"),
        (waiting("CrashLoopBackOff"), "Keeps crashing. Retrying automatically"),
    ])
    def test_crashes(self, inspect, container, message):
        found = inspect(container)
        assert (found.status, found.message, found.restarts) == (Status.EXITED, message, True)

    def test_out_of_memory_without_a_limit(self, inspect):
        assert inspect(terminated(137, "OOMKilled"), memory_limit=None).message == "Ran out of memory. Restarting it"

    @pytest.mark.parametrize("reason, message", [
        ("ImagePullBackOff", "Couldn't download the game's image: details"),
        ("InvalidImageName", "Couldn't download the game's image: details"),
        ("CreateContainerConfigError", "Couldn't start the container: details"),
    ])
    def test_cannot_run(self, inspect, reason, message):
        found = inspect(waiting(reason, "details"), phase="Pending")
        assert (found.status, found.message) == (Status.FAILED, message)

    @pytest.mark.parametrize("pod, message", [
        ({"pod": False}, "Its pod is being replaced"),
        ({"deleting": True}, "Its pod is being replaced"),
        ({"phase": "Failed", "reason": "Evicted", "message": "The node was low on memory."},
         "Its pod is being replaced: The node was low on memory."),
        ({"container": None, "phase": "Pending"}, "Waiting for its pod to start"),
        ({"container": None, "phase": "Pending", "conditions": [
            {"type": "PodScheduled", "status": "False", "reason": "Unschedulable", "message": "0/3 nodes are available"}]},
         "No node can run it: 0/3 nodes are available"),
        ({"container": waiting("ContainerCreating"), "phase": "Pending"},
         "Waiting for its container to start (ContainerCreating)"),
        ({"container": waiting("ErrImagePull", "timeout"), "phase": "Pending"},
         "Waiting for its container to start (ErrImagePull: timeout)"),
    ])
    def test_may_be_running_soon(self, inspect, pod, message):
        found = inspect(**pod)
        assert (found.status, found.message) == (Status.PENDING, message)

    def test_missing(self, runtime):
        assert runtime.inspect([ref()])[1].status == Status.MISSING

    def test_two_requests_however_many_servers(self, cluster, runtime):
        for server_id in range(1, 6):
            cluster.add_server(server_id)
        found = runtime.inspect([ref(server_id) for server_id in range(1, 6)])
        assert {f.status for f in found.values()} == {Status.RUNNING}
        assert len(cluster.requests) == 2
        assert all(query["labelSelector"] == kubernetes_runtime.SELECTOR for _, query in cluster.requests)

    def test_no_servers_no_requests(self, cluster, runtime):
        assert runtime.inspect([]) == {}
        assert cluster.requests == []

    def test_api_errors_are_readable(self, cluster, runtime):
        cluster.error = (403, "pods is forbidden")
        with pytest.raises(RuntimeUnavailable) as error:
            runtime.inspect([ref()])
        assert str(error.value) == "Kubernetes API error: pods is forbidden"

    def test_unreachable_api(self, cluster, runtime):
        cluster.close()
        with pytest.raises(RuntimeUnavailable, match="Can't reach the Kubernetes API"):
            runtime.inspect([ref()])

    def test_no_credentials(self, monkeypatch, tmp_path):
        monkeypatch.setenv("GAME_RUNTIME", "kubernetes")
        monkeypatch.delenv("KUBERNETES_SERVICE_HOST", raising=False)
        monkeypatch.setattr("kubernetes.config.kube_config.KUBE_CONFIG_DEFAULT_LOCATION", str(tmp_path / "missing"))
        with pytest.raises(RuntimeUnavailable, match="No Kubernetes credentials found"):
            get_runtime().inspect([ref()])


# ---------------------------------------------------------------------------
# Stats and the monitor
# ---------------------------------------------------------------------------
class TestMonitor:
    @pytest.fixture(autouse=True)
    def _server(self, runtime, SessionLocal, db, pings):
        db.add(Server(name="mc1", state="running", container_id="gs-1", game_type="minecraft", port=30001, owner_id="u"))
        db.commit()

    @pytest.fixture
    def poll(self, SessionLocal):
        def poll():
            live.poll_once()
            with SessionLocal() as session:
                server = session.query(Server).one()
                return server.state, server.status_message
        return poll

    @pytest.fixture
    def recorded(self, SessionLocal):
        def recorded():
            with SessionLocal() as session:
                return [(e.action, e.detail) for e in session.query(ServerEvent).order_by(ServerEvent.id)]
        return recorded

    def test_stats_and_players(self, cluster, poll, pings):
        cluster.add_server(1)
        cluster.metrics = {"gs-1-0": "1536000Ki"}
        assert poll() == ("running", None)
        snapshot = live.get_live(1)
        assert (snapshot["cpu_pct"], snapshot["mem_used_mb"], snapshot["mem_limit_mb"]) == (None, 1500.0, 3072.0)
        assert snapshot["players"]["online"] == 3
        assert pings == [("gs-1.playhub-games.svc", 30001)]

    def test_without_metrics(self, cluster, poll, caplog):
        cluster.add_server(1)
        cluster.metrics = None
        for _ in range(3):
            assert poll() == ("running", None)
        assert (live.get_live(1)["mem_used_mb"], live.get_live(1)["mem_limit_mb"]) == (None, 3072.0)
        assert caplog.text.count("Memory use is unavailable") == 1

    def test_no_metrics_for_a_new_pod_yet(self, cluster, poll):
        cluster.add_server(1)
        poll()
        assert live.get_live(1)["mem_used_mb"] is None

    def test_briefly_missing_pod_is_not_a_crash(self, cluster, poll, recorded):
        cluster.add_server(1, pod=False)
        assert poll() == ("running", None)
        assert live.get_live(1) is None
        cluster.add_server(1)
        assert poll() == ("running", None)
        assert recorded() == []

    def test_pod_that_does_not_come_back(self, cluster, poll, recorded, monkeypatch):
        cluster.add_server(1, pod=False)
        poll()
        monkeypatch.setattr(live, "PENDING_GRACE_SECONDS", 0)
        assert poll() == ("failed", "Not running. Its pod is being replaced")
        assert recorded() == [("failed", "Not running. Its pod is being replaced")]
        cluster.add_server(1)
        assert poll() == ("running", None)

    def test_grace_period_starts_over_after_running(self, cluster, poll):
        cluster.add_server(1, pod=False)
        poll()
        live._pending_since[1] -= live.PENDING_GRACE_SECONDS - 1
        cluster.add_server(1)
        poll()
        cluster.pods.clear()
        poll()
        assert time.monotonic() - live._pending_since[1] < 10

    def test_api_error_changes_nothing(self, cluster, poll, recorded, SessionLocal):
        cluster.error = (500, "etcd is down")
        with pytest.raises(RuntimeUnavailable):
            poll()
        with SessionLocal() as session:
            assert session.query(Server).one().state == "running"
        assert recorded() == []

    def test_crash_loop_and_recovery(self, cluster, poll, recorded):
        crash = "Stopped unexpectedly (exit code 1). Restarting it"
        cluster.add_server(1, terminated(1))
        assert poll() == ("exited", crash)
        cluster.add_server(1, waiting("CrashLoopBackOff", last=terminated(1)))
        assert poll() == ("exited", "Keeps crashing (exit code 1). Retrying automatically")
        cluster.add_server(1)
        assert poll() == ("running", None)
        cluster.add_server(1, terminated(1))
        assert poll()[0] == "exited"
        assert recorded() == [("crashed", crash)]  # one event for the whole loop

    def test_later_crash_is_recorded_again(self, cluster, poll, recorded, monkeypatch):
        cluster.add_server(1, terminated(1))
        poll()
        cluster.add_server(1)
        poll()
        monkeypatch.setattr(live, "CRASH_EVENT_INTERVAL", live.CRASH_EVENT_INTERVAL * 0)
        cluster.add_server(1, terminated(1))
        poll()
        assert [action for action, _ in recorded()] == ["crashed", "crashed"]

    def test_image_cannot_be_downloaded(self, cluster, poll, recorded):
        cluster.add_server(1, waiting("ImagePullBackOff", "not found"), phase="Pending")
        assert poll() == ("failed", "Couldn't download the game's image: not found")
        assert [action for action, _ in recorded()] == ["failed"]

    def test_scaled_down_by_hand(self, cluster, poll, recorded):
        cluster.add_server(1, replicas=0, pod=False)
        assert poll() == ("exited", "Stopped outside PlayHub")
        assert recorded() == [("stopped", "Stopped outside PlayHub")]

    def test_stopped_server_stays_stopped(self, cluster, poll, db, recorded):
        db.query(Server).update({"state": "exited"})
        db.commit()
        cluster.add_server(1, replicas=0)  # its pod is still shutting down
        assert poll() == ("exited", None)
        assert recorded() == []

    def test_deleted_outside_playhub(self, poll, recorded):
        assert poll() == ("failed", "The server no longer exists in Kubernetes")
        assert [action for action, _ in recorded()] == ["missing"]


# ---------------------------------------------------------------------------
# Logs
# ---------------------------------------------------------------------------
class TestLogs:
    def test_streams_the_game_containers_log(self, cluster, runtime):
        cluster.add_server(1)
        cluster.log_chunks = [b"Starting\n", b"Done!\n"]
        assert b"".join(runtime.logs(ref(), 300)) == b"Starting\nDone!\n"
        path, query = cluster.requests[-1]
        assert path.endswith("/pods/gs-1-0/log")
        assert query == {"container": "game", "follow": "true", "tailLines": "300"}

    def test_closing_wakes_the_reader(self, cluster, runtime):
        cluster.add_server(1)
        cluster.log_chunks, cluster.log_follow = [b"line\n"], True
        stream = runtime.logs(ref(), 300)
        first, ended = threading.Event(), threading.Event()

        def read():
            try:
                for _ in stream:
                    first.set()
            except Exception:
                pass
            ended.set()

        threading.Thread(target=read, daemon=True).start()
        assert first.wait(5)
        assert not ended.wait(0.1)
        stream.close()
        assert ended.wait(5)
        assert cluster.log_client_left.wait(5)

    def test_stopped_server(self, runtime):
        with pytest.raises(RuntimeUnavailable, match="the server isn't running"):
            runtime.logs(ref(), 300)

    def test_other_errors(self, cluster, runtime):
        cluster.error = (400, 'container "game" is waiting to start')
        with pytest.raises(RuntimeUnavailable, match='container "game" is waiting to start'):
            runtime.logs(ref(), 300)


# ---------------------------------------------------------------------------
# Terminal
# ---------------------------------------------------------------------------
class TestTerminal:
    def test_relays_input_and_output(self, cluster, runtime):
        cluster.add_server(1)
        session = runtime.terminal(ref())
        assert session.recv() == b"/ # "
        session.send("ls é\n".encode())
        assert session.recv() == "echo:ls é\n".encode()
        session.close()
        [(path, query)] = cluster.exec_requests
        assert path == "/api/v1/namespaces/playhub-games/pods/gs-1-0/exec"
        assert query == {"command": ["/bin/sh"], "container": ["game"], "stdin": ["true"], "stdout": ["true"],
                         "stderr": ["false"], "tty": ["true"]}

    def test_typing_works_while_waiting_for_output(self, cluster, runtime):
        cluster.add_server(1)
        session = runtime.terminal(ref())
        session.recv()
        output = []
        reader = threading.Thread(target=lambda: output.append(session.recv()), daemon=True)
        reader.start()
        time.sleep(0.1)  # the reader is blocked
        session.send(b"x")
        reader.join(5)
        assert output == [b"echo:x"]
        session.close()

    def test_closing_ends_the_shell_and_wakes_the_reader(self, cluster, runtime):
        cluster.add_server(1)
        session = runtime.terminal(ref())
        session.recv()
        reader = threading.Thread(target=session.recv, daemon=True)
        reader.start()
        session.close()
        reader.join(5)
        assert not reader.is_alive()
        assert cluster.exec_ended.wait(5)
        assert cluster.exec_received == [b"\x03", b"\x04"]
        assert session.recv() == b""
        session.close()  # harmless

    def test_shell_exits(self, cluster, runtime):
        cluster.add_server(1)
        session = runtime.terminal(ref())
        session.recv()
        session.send(b"exit\n")
        assert session.recv() == b""
        session.close()

    def test_image_without_a_shell(self, cluster, runtime):
        cluster.add_server(1)
        cluster.exec_failure = "exec: /bin/sh: no such file or directory"
        session = runtime.terminal(ref())
        assert b"no such file or directory" in session.recv()
        assert session.recv() == b""
        session.close()

    @pytest.mark.parametrize("container", [None, waiting("CrashLoopBackOff")])
    def test_not_running(self, cluster, runtime, container):
        if container:
            cluster.pods["gs-1-0"] = make_pod(1, container)
        with pytest.raises(RuntimeUnavailable, match="The server isn't running"):
            runtime.terminal(ref())
        assert cluster.exec_requests == []

    def test_exec_leaves_the_shared_client_alone(self, cluster, runtime):
        cluster.add_server(1)
        session = runtime.terminal(ref())
        assert runtime.inspect([ref()])[1].status == Status.RUNNING
        session.close()
