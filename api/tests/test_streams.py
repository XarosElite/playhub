"""
WebSockets: /servers/live, /servers/{id}/logs and /servers/{id}/terminal.

Each is authenticated from the session cookie sent when it connects.
"""
import json
import time

import pytest
from kubernetes.client import ApiClient
from starlette.websockets import WebSocketDisconnect

import app.internal.auth as auth
import app.internal.runtime.docker_runtime as docker_runtime
import app.routers.server_streams as streams
from app.internal.runtime import get_runtime
from tests.fake_kubernetes import FakeKubernetes
from tests.fakes import FakeLogStream


def receive_close(ws):
    """Reads until the server closes the socket; returns the close code."""
    with pytest.raises(WebSocketDisconnect) as closed:
        while True:
            ws.receive_text()
    return closed.value.code


@pytest.fixture(params=["/servers/live", "/servers/mc1/logs", "/servers/mc1/terminal"])
def socket_path(request):
    return request.param


class TestWebSocketAuth:
    def test_no_session(self, client, running_server, socket_path):
        with client.websocket_connect(socket_path) as ws:
            assert receive_close(ws) == auth.WEBSOCKET_UNAUTHORIZED

    def test_invalid_session(self, client, running_server, socket_path):
        with client.websocket_connect(socket_path, headers={"Cookie": "playhub_session=forged"}) as ws:
            with pytest.raises(WebSocketDisconnect) as closed:
                ws.receive_text()
        assert closed.value.code == auth.WEBSOCKET_UNAUTHORIZED
        assert closed.value.reason == "Invalid or expired session"

    def test_expired_session(self, client, make_user, running_server, socket_path):
        with client.websocket_connect(socket_path, headers=make_user("uid-alice", expires_in=-1).headers) as ws:
            assert receive_close(ws) == auth.WEBSOCKET_UNAUTHORIZED

    def test_the_first_message_is_not_a_credential(self, client, alice, running_server, socket_path):
        with client.websocket_connect(socket_path) as ws:
            ws.send_text(alice.token)
            assert receive_close(ws) == auth.WEBSOCKET_UNAUTHORIZED

    def test_not_configured(self, client, alice, running_server, socket_path, monkeypatch):
        monkeypatch.setattr(auth, "settings", None)
        with client.websocket_connect(socket_path, headers=alice.headers) as ws:
            assert receive_close(ws) == auth.WEBSOCKET_UNAUTHORIZED

    def test_allowlist_applies(self, client, alice, running_server, socket_path, monkeypatch):
        monkeypatch.setattr(auth, "ALLOWED_EMAILS", {"someone@example.com"})
        with client.websocket_connect(socket_path, headers=alice.headers) as ws:
            assert receive_close(ws) == auth.WEBSOCKET_UNAUTHORIZED

    @pytest.mark.parametrize("origin", [
        "https://evil.example", "https://other.example.test", "http://playhub.example.test", "null",
    ])
    def test_other_origins_are_refused_before_connecting(self, client, alice, running_server, socket_path, origin):
        with pytest.raises(WebSocketDisconnect) as closed:
            with client.websocket_connect(socket_path, headers={**alice.headers, "Origin": origin}):
                pytest.fail("connected")
        assert closed.value.code == 1008

    def test_own_origin(self, client, alice, running_server):
        headers = {**alice.headers, "Origin": "https://playhub.example.test"}
        with client.websocket_connect("/servers/live", headers=headers) as ws:
            assert json.loads(ws.receive_text())["type"] == "servers"


class TestLive:
    def test_pushes_the_users_servers(self, client, alice, running_server):
        with client.websocket_connect("/servers/live", headers=alice.headers) as ws:
            message = json.loads(ws.receive_text())
        assert message["type"] == "servers"
        assert [s["Name"] for s in message["servers"]] == ["mc1"]
        assert message["servers"][0]["State"] == "running"
        assert message["servers"][0]["IsOwner"] is True

    def test_only_accessible_servers(self, client, alice, bob, running_server):
        with client.websocket_connect("/servers/live", headers=bob.headers) as ws:
            assert json.loads(ws.receive_text())["servers"] == []

    def test_refresh_pushes_changes_immediately(self, client, alice, running_server, set_state):
        with client.websocket_connect("/servers/live", headers=alice.headers) as ws:
            json.loads(ws.receive_text())
            set_state("mc1", "stopping")
            ws.send_text("refresh")
            assert json.loads(ws.receive_text())["servers"][0]["State"] == "stopping"

    def test_pushes_changes_on_its_own(self, client, alice, running_server, set_state, monkeypatch):
        monkeypatch.setattr(streams, "LIVE_PUSH_SECONDS", 0.05)
        with client.websocket_connect("/servers/live", headers=alice.headers) as ws:
            json.loads(ws.receive_text())
            set_state("mc1", "exited")
            assert json.loads(ws.receive_text())["servers"][0]["State"] == "exited"

    def test_unchanged_lists_are_not_resent(self, client, alice, running_server, set_state, monkeypatch):
        monkeypatch.setattr(streams, "LIVE_PUSH_SECONDS", 0.02)
        with client.websocket_connect("/servers/live", headers=alice.headers) as ws:
            first = json.loads(ws.receive_text())
            for _ in range(3):
                ws.send_text("refresh")  # nothing changed: no message
            time.sleep(0.1)
            set_state("mc1", "exited")
            second = json.loads(ws.receive_text())
        assert first["servers"][0]["State"] == "running"
        assert second["servers"][0]["State"] == "exited"  # the very next message is the change

    def test_closes_when_the_session_expires(self, client, make_user, running_server, monkeypatch):
        monkeypatch.setattr(streams, "LIVE_PUSH_SECONDS", 0.05)
        person = make_user("uid-short", expires_in=2)
        with client.websocket_connect("/servers/live", headers=person.headers) as ws:
            json.loads(ws.receive_text())
            assert receive_close(ws) == auth.WEBSOCKET_UNAUTHORIZED

    def test_no_live_stats_until_the_monitor_samples(self, client, alice, running_server):
        with client.websocket_connect("/servers/live", headers=alice.headers) as ws:
            server = json.loads(ws.receive_text())["servers"][0]
        assert server["Live"] is None


class TestLogs:
    def test_streams_container_logs(self, client, alice, running_server, docker_fake):
        docker_fake.api.log_streams["cid-mc1"] = FakeLogStream([b"[Server] Starting\n", b"[Server] Done!\n"])
        with client.websocket_connect("/servers/mc1/logs", headers=alice.headers) as ws:
            assert ws.receive_text() == "[Server] Starting\n"
            assert ws.receive_text() == "[Server] Done!\n"
            assert "Log stream ended" in ws.receive_text()
        container, options = docker_fake.api.logs_calls[0]
        assert container == "cid-mc1"
        assert options == {"stream": True, "follow": True, "tail": streams.LOG_TAIL_LINES, "timestamps": False}

    def test_falls_back_to_the_name_before_the_container_exists(self, client, alice, create_server, docker_fake):
        create_server(alice, "mc1")
        with client.websocket_connect("/servers/mc1/logs", headers=alice.headers) as ws:
            ws.receive_text()
        assert docker_fake.api.logs_calls[0][0] == "mc1"

    def test_invalid_utf8_is_replaced(self, client, alice, running_server, docker_fake):
        docker_fake.api.log_streams["cid-mc1"] = FakeLogStream([b"caf\xe9\n"])
        with client.websocket_connect("/servers/mc1/logs", headers=alice.headers) as ws:
            assert ws.receive_text() == "caf�\n"

    def test_disconnecting_closes_the_docker_stream(self, client, alice, running_server, docker_fake):
        stream = FakeLogStream([b"line\n"], block=True)
        docker_fake.api.log_streams["cid-mc1"] = stream
        with client.websocket_connect("/servers/mc1/logs", headers=alice.headers) as ws:
            assert ws.receive_text() == "line\n"
        assert stream.closed.wait(2)
        assert docker_fake.closed

    def test_server_not_found(self, client, bob, running_server, docker_fake):
        with client.websocket_connect("/servers/mc1/logs", headers=bob.headers) as ws:
            assert "Server mc1 not found" in ws.receive_text()
            receive_close(ws)
        assert docker_fake.api.logs_calls == []

    def test_docker_unavailable(self, client, alice, running_server, docker_fake):
        docker_fake.api.logs_error = ConnectionError("proxy down")
        with client.websocket_connect("/servers/mc1/logs", headers=alice.headers) as ws:
            assert "Unable to read logs: proxy down" in ws.receive_text()
            receive_close(ws)

    def test_shared_users_can_read_logs(self, client, alice, bob, running_server, docker_fake):
        client.get("/auth/me", headers=bob.headers)
        client.put("/servers/mc1/shares", headers=alice.headers, json={"user_ids": [bob.uid]})
        docker_fake.api.log_streams["cid-mc1"] = FakeLogStream([b"hi\n"])
        with client.websocket_connect("/servers/mc1/logs", headers=bob.headers) as ws:
            assert ws.receive_text() == "hi\n"


class TestTerminal:
    def test_relays_keystrokes_and_output(self, client, alice, running_server, docker_fake):
        with client.websocket_connect("/servers/mc1/terminal", headers=alice.headers) as ws:
            assert ws.receive_text() == "/ # "
            ws.send_text("ls\n")
            assert ws.receive_text() == "echo:ls\n"
        shell = docker_fake.api.exec_sockets[0]
        assert shell.received == [b"ls\n"]
        assert docker_fake.api.exec_commands == [("cid-mc1", ("/bin/sh",))]

    def test_falls_back_to_bash(self, client, alice, running_server, docker_fake):
        docker_fake.api.exec_fail_commands = {"/bin/sh"}
        with client.websocket_connect("/servers/mc1/terminal", headers=alice.headers) as ws:
            assert ws.receive_text() == "/ # "
        assert [cmd for _, cmd in docker_fake.api.exec_commands] == [("/bin/sh",), ("/bin/bash",)]

    def test_no_shell_available(self, client, alice, running_server, docker_fake):
        docker_fake.api.exec_fail_commands = {"/bin/sh", "/bin/bash"}
        with client.websocket_connect("/servers/mc1/terminal", headers=alice.headers) as ws:
            assert "Error starting container terminal exec session" in ws.receive_text()
            receive_close(ws)

    def test_docker_unavailable(self, client, alice, running_server, monkeypatch):
        def broken():
            raise ConnectionError("proxy down")
        monkeypatch.setattr(docker_runtime, "new_docker_client", broken)
        with client.websocket_connect("/servers/mc1/terminal", headers=alice.headers) as ws:
            assert "Error connecting to Docker API: proxy down" in ws.receive_text()
            receive_close(ws)

    def test_server_not_found(self, client, bob, running_server, docker_fake):
        with client.websocket_connect("/servers/mc1/terminal", headers=bob.headers) as ws:
            assert "Server mc1 not found" in ws.receive_text()
            receive_close(ws)
        assert docker_fake.api.exec_commands == []

    def test_shared_users_get_a_terminal(self, client, alice, bob, running_server, docker_fake):
        client.get("/auth/me", headers=bob.headers)
        client.put("/servers/mc1/shares", headers=alice.headers, json={"user_ids": [bob.uid]})
        with client.websocket_connect("/servers/mc1/terminal", headers=bob.headers) as ws:
            assert ws.receive_text() == "/ # "

    def test_disconnect_closes_the_exec_socket(self, client, alice, running_server, docker_fake):
        with client.websocket_connect("/servers/mc1/terminal", headers=alice.headers) as ws:
            ws.receive_text()
        shell = docker_fake.api.exec_sockets[0]
        deadline = time.time() + 2
        while time.time() < deadline and shell._sock.fileno() != -1:
            time.sleep(0.01)
        assert shell._sock.fileno() == -1

    def test_disconnect_ends_the_shell(self, client, alice, running_server, docker_fake):
        """Closing the browser tab must not leave a shell (and a blocked thread) behind."""
        with client.websocket_connect("/servers/mc1/terminal", headers=alice.headers) as ws:
            ws.receive_text()
        shell = docker_fake.api.exec_sockets[0]
        shell.shell.settimeout(2)
        assert shell.shell.recv(10) == b""  # the container side sees EOF

    def test_shell_exiting_ends_the_session(self, client, alice, running_server, docker_fake):
        with client.websocket_connect("/servers/mc1/terminal", headers=alice.headers) as ws:
            assert ws.receive_text() == "/ # "
            docker_fake.api.exec_sockets[0].exit_shell()
            assert "Session ended" in ws.receive_text()
            receive_close(ws)


class TestNoRuntime:
    @pytest.mark.parametrize("path", ["/servers/mc1/logs", "/servers/mc1/terminal"])
    def test_says_why_there_is_nothing_to_show(self, client, alice, running_server, docker_fake, monkeypatch, path):
        monkeypatch.setenv("GAME_RUNTIME", "none")
        with client.websocket_connect(path, headers=alice.headers) as ws:
            assert "No game runtime is configured (set GAME_RUNTIME)" in ws.receive_text()
            receive_close(ws)
        assert docker_fake.api.logs_calls == docker_fake.api.exec_commands == []


class TestKubernetes:
    """The routes with the Kubernetes runtime (see test_kubernetes_runtime.py for the runtime itself)."""

    @pytest.fixture
    def cluster(self, running_server, get_server_row, set_state, monkeypatch):
        server_id = get_server_row("mc1").id
        set_state("mc1", "running", container_id=f"gs-{server_id}")
        monkeypatch.setenv("GAME_RUNTIME", "kubernetes")
        fake = FakeKubernetes()
        fake.add_server(server_id)
        runtime = get_runtime()
        runtime._configuration = fake.configuration()
        monkeypatch.setattr(runtime, "_exec_client", lambda: ApiClient(fake.configuration("exec")))
        yield fake
        fake.close()

    def test_logs(self, client, alice, cluster):
        cluster.log_chunks = [b"Done!\n"]
        with client.websocket_connect("/servers/mc1/logs", headers=alice.headers) as ws:
            assert ws.receive_text() == "Done!\n"
            assert "Log stream ended" in ws.receive_text()

    def test_leaving_the_terminal_ends_the_shell(self, client, alice, cluster):
        with client.websocket_connect("/servers/mc1/terminal", headers=alice.headers) as ws:
            assert ws.receive_text() == "/ # "
            ws.send_text("ls\n")
            assert ws.receive_text() == "echo:ls\n"
        assert cluster.exec_ended.wait(5)
        assert cluster.exec_received == [b"ls\n", b"\x03", b"\x04"]
