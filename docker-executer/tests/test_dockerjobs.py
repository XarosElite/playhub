"""The worker's jobs with the Docker backend, against a fake Docker and a real database."""
import docker
import pytest

from tasks import docker_backend, gamejobs as jobs
from tasks.docker_backend import DockerBackend, _run_kwargs

ENV = {"EULA": "true", "MAX_PLAYERS": "20"}
PORTS = {"25565/tcp": "10000"}
SID = 1  # the first row add_server makes
IMAGE = "itzg/minecraft-server"


def spec(env=ENV, image=IMAGE, data_path="/data"):
    return {"game_type": "minecraft", "image": image, "env": env, "port": 10000, "internal_port": 25565,
            "protocol": "tcp", "data_path": data_path, "resources": {}}


def api_error(explanation):
    return docker.errors.APIError("500 Server Error", explanation=explanation)


class TestRunKwargs:
    def test_further_ports_and_command(self):
        kwargs = _run_kwargs(SID, "s", {**spec(), "protocol": "both", "command": ["sh", "-c", "x"], "ports": [
            {"name": "query", "port": 10001, "internal_port": 27015, "protocol": "udp"}]})
        assert kwargs["ports"] == {"25565/tcp": "10000", "25565/udp": "10000", "27015/udp": "10001"}
        # The image's own command would otherwise be added to the entrypoint.
        assert (kwargs["entrypoint"], kwargs["command"]) == (["sh", "-c", "x"], [])

    def test_jobs_queued_before_games_could_have_several_ports(self):
        assert _run_kwargs(SID, "s", spec())["ports"] == {"25565/tcp": "10000"}


class TestErrorMessage:
    def test_docker_explanation(self):
        assert DockerBackend.error_message(api_error("port is already allocated")) == "port is already allocated"

    def test_docker_error_without_explanation(self):
        assert "Not Found" in DockerBackend.error_message(docker.errors.NotFound("Not Found"))

    def test_plain_exception(self):
        assert DockerBackend.error_message(RuntimeError("boom")) == "boom"

    def test_exception_without_a_message(self):
        assert DockerBackend.error_message(TimeoutError()) == "TimeoutError"


def test_volume_names():
    assert docker_backend.volume_name("mc1") == "playhub-mc1-data"
    assert docker_backend._volumes("mc1", "/data") == {"playhub-mc1-data": {"bind": "/data", "mode": "rw"}}
    assert docker_backend._volumes("mc1", None) is None


class TestInterruptedUpdate:
    """A worker was killed after renaming the old container and before making the new one."""

    @pytest.fixture
    def left_behind(self, add_server, docker_fake):
        add_server(state="exited")
        mounts = [{"Name": "playhub-mc1-data", "Destination": "/data"}]
        labels = {"playhub.server-id": "1"}
        docker_fake.containers.add("mc1-replaced-1700000000", status="exited", labels=labels)
        return docker_fake.containers.add("mc1-replaced-1800000000", status="exited", mounts=mounts, labels=labels)

    @pytest.mark.parametrize("job", [jobs.start_server, jobs.restart_server])
    def test_start_brings_the_latest_container_back(self, left_behind, server_row, docker_fake, job):
        assert job(SID, "mc1") == "Finished"
        assert docker_fake.containers.by_name["mc1"] is left_behind
        assert left_behind.status == "running"
        assert (server_row()["state"], server_row()["container_id"]) == ("running", left_behind.id)

    def test_new_settings_keep_the_world(self, left_behind, server_row, docker_fake):
        assert jobs.recreate_server(SID, "mc1", spec()) == "Finished"
        assert docker_fake.containers.runs[0]["volumes"] == {"playhub-mc1-data": {"bind": "/data", "mode": "rw"}}
        assert server_row()["container_id"] == docker_fake.containers.by_name["mc1"].id

    @pytest.mark.parametrize("name, labels", [
        ("mc1-replaced-1800000000", {}),                             # not known to be this server's
        ("mc1-replaced-1800000000", {"playhub.server-id": "2"}),
        ("other-replaced-1800000000", {"playhub.server-id": "1"}),
    ])
    def test_other_containers_are_left_alone(self, add_server, server_row, docker_fake, name, labels):
        add_server(state="exited")
        docker_fake.containers.add(name, status="exited", labels=labels)
        with pytest.raises(docker.errors.NotFound):
            jobs.start_server(SID, "mc1")
        assert list(docker_fake.containers.by_name) == [name]


# ---------------------------------------------------------------------------
# create_server
# ---------------------------------------------------------------------------
class TestCreate:
    def test_runs_the_container_and_marks_it_running(self, add_server, server_row, docker_fake):
        add_server(status_message="stale")
        assert jobs.create_server(SID, "mc1", spec()) == "Finished"
        [run] = docker_fake.containers.runs
        assert run == {
            "image": IMAGE, "name": "mc1", "ports": PORTS, "environment": ENV,
            "volumes": {"playhub-mc1-data": {"bind": "/data", "mode": "rw"}}, "detach": True, "labels": {"playhub.server-id": "1"},
            "healthcheck": {"test": ["NONE"]},
        }
        row = server_row()
        assert row["state"] == "running"
        assert row["container_id"] == docker_fake.containers.by_name["mc1"].id
        assert row["status_message"] is None
        assert row["created"] is not None

    def test_without_a_data_path(self, add_server, docker_fake):
        add_server()
        jobs.create_server(SID, "mc1", spec(data_path=None))
        assert docker_fake.containers.runs[0]["volumes"] is None

    def test_replaces_a_leftover_container_with_the_same_name(self, add_server, docker_fake):
        add_server()
        docker_fake.containers.add("mc1", status="exited")
        jobs.create_server(SID, "mc1", spec())
        assert docker_fake.log[:2] == [("remove", "mc1", {"force": True, "v": False}), ("run", "mc1")]

    def test_failure_marks_the_server_failed_and_reraises(self, add_server, server_row, server_events, docker_fake):
        add_server()
        docker_fake.containers.run_error = api_error("port is already allocated")
        with pytest.raises(docker.errors.APIError):
            jobs.create_server(SID, "mc1", spec())
        row = server_row()
        assert (row["state"], row["status_message"]) == ("failed", "Failed to create: port is already allocated")
        assert server_events() == [("failed", None, "Couldn't create: port is already allocated")]

    def test_image_pull_failure(self, add_server, server_row, docker_fake):
        add_server()
        docker_fake.containers.run_error = docker.errors.ImageNotFound("pull access denied for nope")
        with pytest.raises(docker.errors.ImageNotFound):
            jobs.create_server(SID, "mc1", spec(image="nope"))
        assert server_row()["state"] == "failed"

    def test_server_deleted_while_creating_stays_deleted(self, add_server, server_row, mark_deleted, docker_fake):
        server_id = add_server()
        docker_fake.containers.on_run = lambda: mark_deleted(server_id)
        assert jobs.create_server(server_id, "mc1", spec()) == "Deleted"
        assert server_row("mc1 (deleted)")["state"] == "deleted"
        # Left for the delete job, which is queued by now: a container is only
        # known by its name, which a new server may use.
        assert "mc1" in docker_fake.containers.by_name

    def test_server_deleted_before_its_job_runs_is_not_created(self, add_server, docker_fake):
        add_server(state="deleted")
        assert jobs.create_server(SID, "mc1", spec()) == "Deleted"
        assert docker_fake.log == []


# ---------------------------------------------------------------------------
# recreate_server (applying new settings)
# ---------------------------------------------------------------------------
class TestRecreate:
    NEW_ENV = {"EULA": "true", "MAX_PLAYERS": "40"}

    def test_new_style_server_reuses_its_named_volume(self, add_server, server_row, docker_fake):
        add_server(state="updating")
        old = docker_fake.containers.add("mc1", mounts=[{"Name": "playhub-mc1-data", "Destination": "/data"}])
        assert jobs.recreate_server(SID, "mc1", spec(self.NEW_ENV)) == "Finished"

        run = docker_fake.containers.runs[0]
        assert run["environment"] == self.NEW_ENV
        assert run["volumes"] == {"playhub-mc1-data": {"bind": "/data", "mode": "rw"}}
        assert "volumes_from" not in run
        actions = [entry[0] for entry in docker_fake.log]
        assert actions == ["stop", "rename", "run", "remove"]
        assert docker_fake.log[0] == ("stop", "mc1", docker_backend.STOP_TIMEOUT_SECONDS)
        assert docker_fake.log[1][2].startswith("mc1-replaced-")
        assert docker_fake.log[3] == ("remove", docker_fake.log[1][2], {"force": False, "v": False})  # volumes kept

        row = server_row()
        new = docker_fake.containers.by_name["mc1"]
        assert new is not old
        assert (row["state"], row["container_id"], row["status_message"]) == ("running", new.id, None)

    def test_legacy_server_inherits_its_old_volumes(self, add_server, docker_fake):
        """Servers created before named volumes keep their world through volumes_from."""
        add_server(state="updating")
        old = docker_fake.containers.add("mc1", mounts=[{"Name": "3f2a9c0d", "Destination": "/data"}])
        jobs.recreate_server(SID, "mc1", spec(self.NEW_ENV))
        run = docker_fake.containers.runs[0]
        assert run["volumes_from"] == [old.id]
        assert "volumes" not in run

    def test_container_without_mounts_gets_a_named_volume(self, add_server, docker_fake):
        add_server(state="updating")
        docker_fake.containers.add("mc1", mounts=[])
        jobs.recreate_server(SID, "mc1", spec(self.NEW_ENV))
        assert docker_fake.containers.runs[0]["volumes"] == {"playhub-mc1-data": {"bind": "/data", "mode": "rw"}}

    def test_game_without_a_data_path(self, add_server, docker_fake):
        add_server(state="updating")
        old = docker_fake.containers.add("mc1", mounts=[{"Name": "anon", "Destination": "/x"}])
        jobs.recreate_server(SID, "mc1", spec(self.NEW_ENV, data_path=None))
        run = docker_fake.containers.runs[0]
        assert run.get("volumes_from") == [old.id] and "volumes" not in run

    def test_game_without_a_data_path_or_mounts(self, add_server, docker_fake):
        add_server(state="updating")
        docker_fake.containers.add("mc1", mounts=[])
        jobs.recreate_server(SID, "mc1", spec(self.NEW_ENV, data_path=None))
        run = docker_fake.containers.runs[0]
        assert "volumes" not in run and "volumes_from" not in run

    def test_stopped_server_also_ends_up_running(self, add_server, server_row, docker_fake):
        add_server(state="updating")
        docker_fake.containers.add("mc1", status="exited", mounts=[{"Name": "playhub-mc1-data"}])
        jobs.recreate_server(SID, "mc1", spec(self.NEW_ENV))
        assert server_row()["state"] == "running"

    def test_missing_container_is_created_from_scratch(self, add_server, server_row, docker_fake):
        add_server(state="updating")
        jobs.recreate_server(SID, "mc1", spec(self.NEW_ENV))
        assert [e[0] for e in docker_fake.log] == ["run"]
        assert server_row()["state"] == "running"

    def test_failure_restores_the_old_container(self, add_server, server_row, server_events, docker_fake):
        add_server(state="updating")
        old = docker_fake.containers.add("mc1", mounts=[{"Name": "playhub-mc1-data"}])
        docker_fake.containers.run_error = api_error("port is already allocated")
        with pytest.raises(docker.errors.APIError):
            jobs.recreate_server(SID, "mc1", spec(self.NEW_ENV))

        assert docker_fake.containers.by_name["mc1"] is old
        assert old.status == "running"
        assert [e[0] for e in docker_fake.log] == ["stop", "rename", "run", "reload", "rename", "start"]
        row = server_row()
        assert row["state"] == "running"  # it's back as it was
        assert row["status_message"] == "Failed to apply settings: port is already allocated"
        assert server_events() == [("failed", None, "Couldn't apply settings: port is already allocated")]

    def test_new_container_that_fails_to_start_is_cleaned_up(self, add_server, server_row, docker_fake):
        """Docker creates the container before starting it; a failed start leaves it holding the name."""
        add_server(state="updating")
        old = docker_fake.containers.add("mc1", mounts=[{"Name": "playhub-mc1-data"}])
        docker_fake.containers.start_error = api_error("failed to bind host port 0.0.0.0:10000/tcp: address already in use")
        with pytest.raises(docker.errors.APIError):
            jobs.recreate_server(SID, "mc1", spec(self.NEW_ENV))
        assert docker_fake.containers.by_name == {"mc1": old}
        assert old.status == "running"
        removed = [e for e in docker_fake.log if e[0] == "remove"]
        assert removed == [("remove", "mc1", {"force": True, "v": False})]  # the new one; volumes kept
        assert server_row()["state"] == "running"

    def test_failure_on_a_stopped_server_leaves_it_stopped(self, add_server, server_row, docker_fake):
        add_server(state="updating")
        old = docker_fake.containers.add("mc1", status="exited", mounts=[{"Name": "playhub-mc1-data"}])
        docker_fake.containers.run_error = api_error("no space left on device")
        with pytest.raises(docker.errors.APIError):
            jobs.recreate_server(SID, "mc1", spec(self.NEW_ENV))
        assert old.status == "exited"
        assert ("start", "mc1") not in docker_fake.log
        assert server_row()["state"] == "exited"

    def test_failure_to_stop(self, add_server, server_row, docker_fake):
        add_server(state="updating")
        old = docker_fake.containers.add("mc1", mounts=[{"Name": "playhub-mc1-data"}])
        old.fail["stop"] = api_error("container is restarting")
        with pytest.raises(docker.errors.APIError):
            jobs.recreate_server(SID, "mc1", spec(self.NEW_ENV))
        assert old.name == "mc1"  # never renamed
        assert docker_fake.containers.runs == []
        assert server_row()["state"] == "running"

    def test_failure_to_restore_is_logged(self, add_server, server_row, docker_fake, caplog):
        add_server(state="updating")
        old = docker_fake.containers.add("mc1", mounts=[{"Name": "playhub-mc1-data"}])
        docker_fake.containers.run_error = api_error("boom")
        old.fail["start"] = api_error("cannot start")
        with pytest.raises(docker.errors.APIError):
            jobs.recreate_server(SID, "mc1", spec(self.NEW_ENV))
        assert "Failed to restore old container for mc1" in caplog.text
        assert server_row()["status_message"] == "Failed to apply settings: boom"

    def test_old_container_that_cannot_be_removed_is_left_behind(self, add_server, server_row, docker_fake, caplog):
        add_server(state="updating")
        old = docker_fake.containers.add("mc1", mounts=[{"Name": "playhub-mc1-data"}])
        old.fail["remove"] = api_error("removal in progress")
        assert jobs.recreate_server(SID, "mc1", spec(self.NEW_ENV)) == "Finished"
        assert "Could not remove replaced container" in caplog.text
        assert server_row()["state"] == "running"

    def test_docker_unreachable(self, add_server, server_row, server_events, docker_fake):
        add_server(state="updating")
        docker_fake.containers.get_error = api_error("proxy unreachable")
        with pytest.raises(docker.errors.APIError):
            jobs.recreate_server(SID, "mc1", spec(self.NEW_ENV))
        assert server_row()["state"] == "failed"
        assert server_events() == [("failed", None, "Couldn't apply settings: proxy unreachable")]


# ---------------------------------------------------------------------------
# start / stop / restart
# ---------------------------------------------------------------------------
class TestLifecycle:
    @pytest.fixture
    def container(self, add_server, docker_fake):
        def make(state, status):
            add_server(state=state, status_message="Stopped unexpectedly (exit code 1)")
            return docker_fake.containers.add("mc1", status=status)
        return make

    def test_stop(self, container, server_row, docker_fake):
        c = container("stopping", "running")
        assert jobs.stop_server(SID, "mc1") == "Finished"
        assert docker_fake.log == [("stop", "mc1", docker_backend.STOP_TIMEOUT_SECONDS)]
        assert c.status == "exited"
        assert (server_row()["state"], server_row()["status_message"]) == ("exited", None)

    def test_start(self, container, server_row, docker_fake):
        container("starting", "exited")
        assert jobs.start_server(SID, "mc1") == "Finished"
        assert docker_fake.log == [("start", "mc1")]
        assert (server_row()["state"], server_row()["status_message"]) == ("running", None)

    def test_restart(self, container, server_row, docker_fake):
        container("restarting", "running")
        assert jobs.restart_server(SID, "mc1") == "Finished"
        assert docker_fake.log == [("restart", "mc1", docker_backend.STOP_TIMEOUT_SECONDS)]
        assert server_row()["state"] == "running"

    def test_failed_stop_leaves_it_running(self, container, server_row, server_events):
        c = container("stopping", "running")
        c.fail["stop"] = api_error("timeout")
        with pytest.raises(docker.errors.APIError):
            jobs.stop_server(SID, "mc1")
        assert (server_row()["state"], server_row()["status_message"]) == ("running", "Failed to stop: timeout")
        assert server_events() == [("failed", None, "Couldn't stop: timeout")]

    def test_failed_start(self, container, server_row, server_events):
        c = container("starting", "exited")
        c.fail["start"] = api_error("port is already allocated")
        with pytest.raises(docker.errors.APIError):
            jobs.start_server(SID, "mc1")
        assert (server_row()["state"], server_row()["status_message"]) == ("failed", "Failed to start: port is already allocated")
        assert server_events() == [("failed", None, "Couldn't start: port is already allocated")]

    def test_failed_restart(self, container, server_row):
        c = container("restarting", "running")
        c.fail["restart"] = api_error("boom")
        with pytest.raises(docker.errors.APIError):
            jobs.restart_server(SID, "mc1")
        assert server_row()["state"] == "failed"

    @pytest.mark.parametrize("job, settled", [
        (jobs.start_server, "failed"), (jobs.stop_server, "running"), (jobs.restart_server, "failed"),
    ])
    def test_container_gone(self, add_server, server_row, docker_fake, job, settled):
        add_server(state="starting")
        with pytest.raises(docker.errors.NotFound):
            job(SID, "mc1")
        assert server_row()["state"] == settled
        assert "No such container: mc1" in server_row()["status_message"]


# ---------------------------------------------------------------------------
# delete_server
# ---------------------------------------------------------------------------
class TestDelete:
    def test_removes_the_container_and_its_volume(self, add_server, docker_fake):
        add_server("mc1 (deleted #1)", state="deleted")
        docker_fake.containers.add("mc1")
        docker_fake.volumes.names.add("playhub-mc1-data")
        assert jobs.delete_server(SID, "mc1") == "Finished"
        assert docker_fake.log == [
            ("remove", "mc1", {"force": True, "v": True}),
            ("remove-volume", "playhub-mc1-data", True),
        ]
        assert "mc1" not in docker_fake.containers.by_name
        assert docker_fake.volumes.names == set()

    def test_already_gone(self, docker_fake):
        assert jobs.delete_server(SID, "mc1") == "Finished"
        assert docker_fake.log == []

    def test_legacy_server_without_a_named_volume(self, docker_fake):
        docker_fake.containers.add("mc1")
        assert jobs.delete_server(SID, "mc1") == "Finished"
        assert [e[0] for e in docker_fake.log] == ["remove"]

    def test_does_not_touch_a_new_server_with_the_same_name(self, add_server, server_row, docker_fake):
        """Delete mc1, create a new mc1, then the delete job runs: the new row must survive."""
        add_server("mc1 (deleted #1)", state="deleted", port=None)
        add_server("mc1", state="starting", port=10000)
        jobs.delete_server(SID, "mc1")
        assert server_row("mc1")["state"] == "starting"

    def test_docker_failure_is_raised(self, docker_fake, caplog):
        c = docker_fake.containers.add("mc1")
        c.fail["remove"] = api_error("device busy")
        with pytest.raises(docker.errors.APIError):
            jobs.delete_server(SID, "mc1")
        assert "Failed to delete server mc1" in caplog.text


def test_jobs_are_importable_by_the_names_the_api_enqueues():
    """The API enqueues jobs by dotted path; a rename here would break it silently."""
    import importlib
    for name in ("create_server", "recreate_server", "start_server", "stop_server", "restart_server", "delete_server"):
        module, _, func = f"tasks.gamejobs.{name}".rpartition(".")
        assert callable(getattr(importlib.import_module(module), func))
