"""Selecting a runtime, its settings, and running without one (app/internal/runtime/)."""
import pytest

import app.internal.live as live
from app.internal.runtime import (
    RuntimeConfigError, RuntimeUnavailable, ServerRef, get_runtime, port_range, runtime_name, validate_runtime_config,
)
from app.models.servers import Server


class TestSelection:
    @pytest.mark.parametrize("value, name", [
        (None, "none"), ("", "none"), ("  ", "none"), ("none", "none"), ("docker", "docker"), ("kubernetes", "kubernetes"),
    ])
    def test_names(self, monkeypatch, value, name):
        monkeypatch.delenv("GAME_RUNTIME")
        if value is not None:
            monkeypatch.setenv("GAME_RUNTIME", value)
        assert runtime_name() == name
        assert get_runtime().name == name
        assert get_runtime() is get_runtime()

    @pytest.mark.parametrize("value", ["podman", "Docker", "k8s"])
    def test_anything_else_is_an_error(self, monkeypatch, value):
        monkeypatch.setenv("GAME_RUNTIME", value)
        with pytest.raises(RuntimeConfigError, match=f"must be one of docker, kubernetes, none .got '{value}'"):
            validate_runtime_config()


class TestValidation:
    @pytest.fixture
    def check(self, monkeypatch):
        def check(**env):
            for key, value in env.items():
                monkeypatch.setenv(key, value)
            return validate_runtime_config()
        return check

    def test_defaults(self, check):
        assert check() == "docker"
        assert port_range() == (10000, 10250)

    def test_empty_values_are_defaults(self, check):
        check(GAME_PORT_MIN="", GAME_PORT_MAX=" ")
        assert port_range() == (10000, 10250)

    def test_none_is_allowed_but_logged(self, check, caplog):
        assert check(GAME_RUNTIME="") == "none"
        assert "No game runtime is configured" in caplog.text

    @pytest.mark.parametrize("env, message", [
        ({"GAME_PORT_MIN": "abc"}, "GAME_PORT_MIN must be a port number"),
        ({"GAME_PORT_MAX": "70000"}, "GAME_PORT_MAX must be a port number"),
        ({"GAME_PORT_MIN": "0"}, "GAME_PORT_MIN must be a port number"),
        ({"GAME_PORT_MIN": "20000"}, "must not be greater than GAME_PORT_MAX"),
        ({"GAME_RUNTIME": "kubernetes"}, r"must be within 30000-32767 \(got 10000-10250\)"),
        ({"GAME_RUNTIME": "kubernetes", "GAME_PORT_MIN": "32000", "GAME_PORT_MAX": "32768"}, "must be within 30000-32767"),
        ({"GAME_RUNTIME": "kubernetes", "KUBE_SERVICE_TYPE": "nodeport"}, "KUBE_SERVICE_TYPE must be one of"),
        ({"GAME_RUNTIME": "kubernetes", "KUBE_NAMESPACE": "Play Hub"}, "KUBE_NAMESPACE is not a valid"),
    ])
    def test_invalid(self, check, env, message):
        with pytest.raises(RuntimeConfigError, match=message):
            check(**env)

    @pytest.mark.parametrize("env", [
        {"GAME_PORT_MIN": "30000", "GAME_PORT_MAX": "32767"},
        {"KUBE_SERVICE_TYPE": "LoadBalancer"},
        {"KUBE_SERVICE_TYPE": "ClusterIP"},
    ])
    def test_valid_on_kubernetes(self, check, env):
        assert check(GAME_RUNTIME="kubernetes", **env) == "kubernetes"


class TestNoRuntime:
    @pytest.fixture(autouse=True)
    def _none(self, monkeypatch):
        monkeypatch.setenv("GAME_RUNTIME", "none")

    def test_the_monitor_leaves_servers_alone(self, db):
        db.add(Server(name="mc1", state="running", container_id="cid", game_type="minecraft", port=10000, owner_id="u"))
        db.commit()
        live.poll_once()
        db.expire_all()
        assert db.query(Server).one().state == "running"

    def test_streams_say_why_not(self):
        server = ServerRef(1, "mc1", "cid", 10000)
        for open_stream in (lambda: get_runtime().logs(server, 10), lambda: get_runtime().terminal(server)):
            with pytest.raises(RuntimeUnavailable, match="No game runtime is configured"):
                open_stream()
