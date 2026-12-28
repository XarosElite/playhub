"""The worker's jobs with the Kubernetes backend, against a fake cluster and a real database."""
import pytest
from kubernetes import client as k8s
from kubernetes.client.exceptions import ApiException
from urllib3.exceptions import MaxRetryError

from tasks import gamejobs as jobs
from tasks.kubernetes_backend import GameServerError, KubernetesBackend, KubernetesSettings
from tests.fake_kubernetes import api_error, exited, healthy, running, unschedulable, waiting

ENV = {"EULA": "true", "ADMIN_PASSWORD": "hunter2"}
NEW_ENV = {"EULA": "true", "MAX_PLAYERS": "40"}
KINDS = {"secret", "stateful_set", "persistent_volume_claim", "service"}


def spec(env=ENV, **changes):
    return {"game_type": "minecraft", "image": "itzg/minecraft-server", "env": env, "port": 30005,
            "internal_port": 25565, "protocol": "tcp", "data_path": "/data", "resources": {}, **changes}


def configure(kube, **settings):
    jobs._backend = KubernetesBackend(KubernetesSettings(**settings), core=kube, apps=kube)


def kinds(kube, server_id):
    return {kind for kind, name in kube.objects if name == f"gs-{server_id}"}


def replicas(kube, server_id):
    return kube.objects[("stateful_set", f"gs-{server_id}")].spec.replicas


@pytest.fixture
def server(add_server, kube):
    """A running server."""
    server_id = add_server()
    jobs.create_server(server_id, "mc1", spec())
    kube.log.clear()
    return server_id


# ---------------------------------------------------------------------------
# Objects
# ---------------------------------------------------------------------------
class TestObjects:
    def create(self, add_server, kube, **changes):
        server_id = add_server()
        jobs.create_server(server_id, "mc1", spec(**changes))
        return {kind: kube.objects.get((kind, f"gs-{server_id}")) for kind in KINDS}, server_id

    def test_names_labels_and_annotations(self, add_server, kube):
        made, server_id = self.create(add_server, kube)
        for obj in made.values():
            assert obj.metadata.name == f"gs-{server_id}"
            assert obj.metadata.labels == {
                "app.kubernetes.io/managed-by": "playhub", "app.kubernetes.io/name": "playhub-game",
                "playhub/server-id": str(server_id), "playhub/game": "minecraft",
            }
            assert obj.metadata.annotations["playhub/server-name"] == "mc1"
        assert made["stateful_set"].spec.template.metadata.labels == made["stateful_set"].metadata.labels

    def test_pod(self, add_server, kube):
        made, server_id = self.create(add_server, kube)
        pod = made["stateful_set"].spec.template.spec
        [container] = pod.containers
        assert (container.name, container.image) == ("game", "itzg/minecraft-server")
        assert container.env is None  # only in the Secret
        assert container.env_from[0].secret_ref.name == f"gs-{server_id}"
        assert kube.env(f"gs-{server_id}") == ENV
        assert container.volume_mounts[0].mount_path == "/data"
        assert pod.volumes[0].persistent_volume_claim.claim_name == f"gs-{server_id}"
        assert pod.automount_service_account_token is False
        assert pod.enable_service_links is False
        assert pod.security_context.seccomp_profile.type == "RuntimeDefault"
        assert pod.termination_grace_period_seconds >= 30

    def test_default_resources(self, add_server, kube):
        made, _ = self.create(add_server, kube)
        resources = made["stateful_set"].spec.template.spec.containers[0].resources
        assert resources.requests == {"cpu": "250m", "memory": "1Gi"}
        assert resources.limits == {"memory": "4Gi"}

    def test_a_games_own_resources(self, add_server, kube):
        made, _ = self.create(add_server, kube, resources={"memory_request": "8Gi", "cpu_request": 1, "cpu_limit": 2})
        resources = made["stateful_set"].spec.template.spec.containers[0].resources
        assert resources.requests == {"cpu": "1", "memory": "8Gi"}
        assert resources.limits == {"cpu": "2", "memory": "8Gi"}  # never below the request

    def test_the_shipped_palworld_resources(self, add_server, kube):
        made, _ = self.create(add_server, kube, resources={
            "cpu_request": "1", "memory_request": "8Gi", "memory_limit": "16Gi"})
        resources = made["stateful_set"].spec.template.spec.containers[0].resources
        assert resources.requests == {"cpu": "1", "memory": "8Gi"}
        assert resources.limits == {"memory": "16Gi"}

    def test_a_game_with_a_low_limit(self, add_server, kube):
        made, _ = self.create(add_server, kube, resources={"memory_limit": "512Mi"})
        resources = made["stateful_set"].spec.template.spec.containers[0].resources
        assert (resources.requests["memory"], resources.limits["memory"]) == ("512Mi", "512Mi")

    def test_without_a_data_path(self, add_server, kube):
        made, _ = self.create(add_server, kube, data_path=None)
        assert made["persistent_volume_claim"] is None
        assert made["stateful_set"].spec.template.spec.volumes is None

    def test_node_port_service(self, add_server, kube):
        made, server_id = self.create(add_server, kube, protocol="udp")
        service = made["service"].spec
        assert service.type == "NodePort"
        [port] = service.ports
        assert (port.port, port.node_port, port.target_port, port.protocol) == (30005, 30005, 25565, "UDP")
        assert service.selector == {"app.kubernetes.io/name": "playhub-game", "playhub/server-id": str(server_id)}

    def test_further_ports_command_and_storage(self, add_server, kube):
        made, _ = self.create(add_server, kube, protocol="both", command=["/bin/sh", "-c", "x"],
                           resources={"storage": "60Gi"},
                           ports=[{"name": "query", "port": 30006, "internal_port": 27015, "protocol": "udp"}])
        [container] = made["stateful_set"].spec.template.spec.containers
        assert container.command == ["/bin/sh", "-c", "x"]
        assert [(p.name, p.container_port, p.protocol) for p in container.ports] == [
            ("game", 25565, "TCP"), ("30005-udp", 25565, "UDP"), ("30006-udp", 27015, "UDP")]
        assert [(p.name, p.port, p.target_port, p.node_port, p.protocol) for p in made["service"].spec.ports] == [
            ("game", 30005, 25565, 30005, "TCP"), ("30005-udp", 30005, 25565, 30005, "UDP"),
            ("30006-udp", 30006, 27015, 30006, "UDP")]
        assert made["persistent_volume_claim"].spec.resources.requests == {"storage": "60Gi"}

    def test_load_balancer_service(self, add_server, kube):
        configure(kube, service_type="LoadBalancer", load_balancer_class="metallb",
                  service_annotations={"metallb.io/allow-shared-ip": "games"})
        made, _ = self.create(add_server, kube)
        assert made["service"].spec.type == "LoadBalancer"
        assert made["service"].spec.load_balancer_class == "metallb"
        assert made["service"].spec.ports[0].node_port is None
        assert made["service"].metadata.annotations["metallb.io/allow-shared-ip"] == "games"

    def test_cluster_ip_service_ignores_load_balancer_settings(self, add_server, kube):
        configure(kube, service_type="ClusterIP", load_balancer_class="metallb")
        made, _ = self.create(add_server, kube)
        assert made["service"].spec.load_balancer_class is None
        assert made["service"].spec.ports[0].node_port is None

    def test_storage_and_node_settings(self, add_server, kube):
        configure(kube, storage_class="longhorn", storage_size="50Gi", node_selector={"games": "yes"})
        made, _ = self.create(add_server, kube)
        claim = made["persistent_volume_claim"].spec
        assert (claim.storage_class_name, claim.resources.requests) == ("longhorn", {"storage": "50Gi"})
        assert claim.access_modes == ["ReadWriteOnce"]
        assert made["stateful_set"].spec.template.spec.node_selector == {"games": "yes"}


class TestSettings:
    @pytest.fixture(autouse=True)
    def clean_env(self, monkeypatch):
        import os
        for name in [n for n in os.environ if n.startswith("KUBE_")]:
            monkeypatch.delenv(name)

    def test_defaults(self, monkeypatch):
        monkeypatch.setenv("KUBE_STORAGE_CLASS", "")  # as in an env file
        assert KubernetesSettings.from_env() == KubernetesSettings()

    def test_everything_set(self, monkeypatch):
        for name, value in {
            "KUBE_NAMESPACE": "games", "KUBE_SERVICE_TYPE": "LoadBalancer", "KUBE_SERVICE_ANNOTATIONS": '{"a": "b"}',
            "KUBE_LOAD_BALANCER_CLASS": "lb", "KUBE_STORAGE_CLASS": "fast", "KUBE_STORAGE_SIZE": "1Gi",
            "KUBE_CPU_REQUEST": "1", "KUBE_MEMORY_REQUEST": "2Gi", "KUBE_MEMORY_LIMIT": "3Gi", "KUBE_CPU_LIMIT": "4",
            "KUBE_NODE_SELECTOR": '{"c": "d"}', "KUBE_START_TIMEOUT_SECONDS": "60",
        }.items():
            monkeypatch.setenv(name, value)
        assert KubernetesSettings.from_env() == KubernetesSettings(
            "games", "LoadBalancer", {"a": "b"}, "lb", "fast", "1Gi", "1", "2Gi", "3Gi", "4", {"c": "d"}, 60)

    @pytest.mark.parametrize("name, value", [
        ("KUBE_SERVICE_TYPE", "nodeport"), ("KUBE_SERVICE_ANNOTATIONS", "a=b"), ("KUBE_SERVICE_ANNOTATIONS", '["a"]'),
        ("KUBE_NODE_SELECTOR", '{"a": 1}'), ("KUBE_MEMORY_LIMIT", "lots"), ("KUBE_START_TIMEOUT_SECONDS", "10m"),
        ("KUBE_START_TIMEOUT_SECONDS", "0"),
    ])
    def test_invalid_values_name_the_variable(self, monkeypatch, name, value):
        monkeypatch.setenv(name, value)
        with pytest.raises(ValueError, match=name):
            KubernetesSettings.from_env()


# ---------------------------------------------------------------------------
# create_server
# ---------------------------------------------------------------------------
class TestCreate:
    def test_marks_it_running(self, add_server, server_row, kube):
        server_id = add_server(status_message="stale")
        assert jobs.create_server(server_id, "mc1", spec()) == "Finished"
        assert kinds(kube, server_id) == KINDS
        row = server_row()
        assert (row["state"], row["container_id"], row["status_message"]) == ("running", f"gs-{server_id}", None)

    def test_can_be_repeated(self, server, server_row, kube):
        """E.g. after the worker died half-way: ends up with the new settings and the same volume."""
        jobs.create_server(server, "mc1", spec(NEW_ENV))
        assert kube.env(f"gs-{server}") == NEW_ENV
        assert ("scale to 0", "stateful_set", f"gs-{server}") in kube.log  # its pod had the old settings
        assert not [entry for entry in kube.log if entry[1] == "persistent_volume_claim"]
        assert replicas(kube, server) == 1
        assert server_row()["state"] == "running"

    def test_leaves_another_installations_server_alone(self, server, add_server, server_row, engine, kube):
        with pytest.raises(GameServerError, match=r"belongs to another server \(mc1\)"):
            jobs._backend.create(server, "other", spec(NEW_ENV))
        assert kube.env(f"gs-{server}") == ENV
        jobs._backend.delete(server, "other")
        assert kinds(kube, server) == KINDS

    def test_api_error(self, add_server, server_row, server_events, kube):
        server_id = add_server()
        kube.fail[("create", "stateful_set")] = api_error(403, "exceeded quota: games")
        with pytest.raises(ApiException):
            jobs.create_server(server_id, "mc1", spec())
        assert (server_row()["state"], server_row()["status_message"]) == ("failed", "Failed to create: exceeded quota: games")
        assert server_events() == [("failed", None, "Couldn't create: exceeded quota: games")]

    def test_port_conflict_can_be_solved_by_starting(self, add_server, server_row, kube):
        server_id = add_server()
        kube.fail[("create", "service")] = api_error(422, "provided port is already allocated")
        with pytest.raises(ApiException):
            jobs.create_server(server_id, "mc1", spec())
        assert server_row()["state"] == "failed"
        assert replicas(kube, server_id) == 0  # nobody could reach it

        kube.fail.clear()
        jobs.start_server(server_id, "mc1")
        assert kinds(kube, server_id) == KINDS
        assert kube.objects[("service", f"gs-{server_id}")].spec.ports[0].node_port == 30005
        assert server_row()["state"] == "running"


class TestFailedStarts:
    def fail_to_create(self, add_server, kube, behave):
        """Returns the message shown to the user and how long it took to give up."""
        server_id = add_server()
        kube.behave = lambda env, age: behave(age)
        started = kube.clock.now
        with pytest.raises(GameServerError) as e:
            jobs.create_server(server_id, "mc1", spec())
        assert replicas(kube, server_id) == 0  # doesn't keep trying
        return str(e.value), kube.clock.now - started

    def test_bad_image(self, add_server, server_row, kube):
        message, seconds = self.fail_to_create(add_server, kube, lambda age: (
            waiting("ErrImagePull", "pull access denied for nope") if age < 5
            else waiting("ImagePullBackOff", "Back-off pulling image nope")))
        assert message == "ImagePullBackOff: pull access denied for nope"
        assert seconds < 60
        assert (server_row()["state"], server_row()["status_message"]) == ("failed", f"Failed to create: {message}")

    def test_invalid_image_name_fails_at_once(self, add_server, kube):
        message, seconds = self.fail_to_create(add_server, kube, lambda age: waiting("InvalidImageName", "bad name"))
        assert message == "InvalidImageName: bad name"
        assert seconds == 0

    def test_crash_loop(self, add_server, kube):
        def crash(age):
            return running() if age < 3 else waiting("CrashLoopBackOff", "back-off", restarts=1, last=exited(1))
        message, seconds = self.fail_to_create(add_server, kube, crash)
        assert "keeps crashing (exit code 1)" in message
        assert seconds < 10

    def test_quick_restarts(self, add_server, kube):
        message, _ = self.fail_to_create(add_server, kube, lambda age: running(restarts=int(age // 5)))
        assert "keeps crashing" in message

    def test_out_of_memory(self, add_server, kube):
        message, _ = self.fail_to_create(
            add_server, kube, lambda age: waiting("CrashLoopBackOff", last=exited(137, "OOMKilled")))
        assert "ran out of memory" in message

    def test_unschedulable(self, add_server, kube):
        message, seconds = self.fail_to_create(
            add_server, kube, lambda age: unschedulable("0/3 nodes are available: 3 Insufficient memory."))
        assert message == "No node can run it: 0/3 nodes are available: 3 Insufficient memory."
        assert 120 <= seconds < 130

    def test_pod_that_is_not_allowed(self, add_server, kube):
        kube.add_event("StatefulSet", "gs-1", "FailedCreate", "pods gs-1-0 is forbidden: violates PodSecurity")
        message, seconds = self.fail_to_create(add_server, kube, lambda age: None)
        assert message == "pods gs-1-0 is forbidden: violates PodSecurity"
        assert seconds < 40

    def test_timeout_says_what_it_was_waiting_for(self, add_server, kube):
        kube.add_event("Pod", "gs-1-0", "FailedMount", "Unable to attach or mount volumes")
        message, seconds = self.fail_to_create(add_server, kube, lambda age: waiting("ContainerCreating"))
        assert message == "The game didn't start within 600 seconds: Unable to attach or mount volumes"
        assert 600 <= seconds < 610

    def test_a_long_start_timeout_still_fits_in_the_job(self, add_server, kube):
        configure(kube, start_timeout=3600)
        _, seconds = self.fail_to_create(add_server, kube, lambda age: waiting("ContainerCreating"))
        assert seconds < 900

    def test_can_be_started_again(self, add_server, server_row, kube):
        self.fail_to_create(add_server, kube, lambda age: waiting("ImagePullBackOff"))
        kube.behave = lambda env, age: healthy(age)
        jobs.start_server(1, "mc1")
        assert (server_row()["state"], server_row()["status_message"]) == ("running", None)

    def test_can_be_deleted(self, add_server, mark_deleted, kube):
        self.fail_to_create(add_server, kube, lambda age: waiting("ImagePullBackOff"))
        mark_deleted(1)
        jobs.delete_server(1, "mc1")
        assert kube.objects == {}


class TestPatience:
    """Things that look bad but aren't."""

    def create(self, add_server, kube, behave):
        kube.behave = lambda env, age: behave(age)
        assert jobs.create_server(add_server(), "mc1", spec()) == "Finished"

    def test_a_failed_pull_that_works_the_second_time(self, add_server, kube):
        self.create(add_server, kube, lambda age: waiting("ErrImagePull", "timeout") if age < 20 else running())

    def test_a_volume_that_is_still_being_made(self, add_server, kube):
        self.create(add_server, kube, lambda age: unschedulable("unbound claims") if age < 60 else running())

    def test_a_cluster_that_adds_a_node(self, add_server, kube):
        kube.add_event("Pod", "gs-1-0", "TriggeredScaleUp", "pod triggered scale-up", type="Normal")
        self.create(add_server, kube, lambda age: unschedulable("Insufficient cpu") if age < 300 else running())

    def test_one_crash(self, add_server, kube):
        self.create(add_server, kube, lambda age: running(restarts=0 if age < 5 else 1))

    def test_a_large_image(self, add_server, kube):
        self.create(add_server, kube, lambda age: waiting("ContainerCreating") if age < 500 else running())

    @pytest.mark.parametrize("hiccup", [
        ApiException(status=503, reason="Service Unavailable"), MaxRetryError(None, "/"),
    ])
    def test_an_api_hiccup(self, add_server, kube, hiccup):
        def recover():
            kube.fail[("read", "pod")] = hiccup
            sleep = kube.clock.sleep

            def sleep_and_recover(seconds):
                kube.fail.clear()
                sleep(seconds)
            kube.clock.sleep = sleep_and_recover
        kube.before[("create", "service")] = recover
        self.create(add_server, kube, healthy)


# ---------------------------------------------------------------------------
# recreate_server
# ---------------------------------------------------------------------------
class TestRecreate:
    def test_applies_the_new_settings_and_keeps_the_volume(self, server, server_row, kube):
        assert jobs.recreate_server(server, "mc1", spec(NEW_ENV, image="itzg/minecraft-server:2")) == "Finished"
        name = f"gs-{server}"
        assert kube.env(name) == NEW_ENV  # removed settings are gone too
        assert kube.objects[("stateful_set", name)].spec.template.spec.containers[0].image == "itzg/minecraft-server:2"
        assert kube.log == [
            ("scale to 0", "stateful_set", name), ("replace", "secret", name), ("replace", "stateful_set", name),
            ("replace", "service", name),
        ]
        assert (server_row()["state"], server_row()["status_message"]) == ("running", None)

    def test_stopped_server_also_ends_up_running(self, server, server_row, kube):
        jobs.stop_server(server, "mc1")
        jobs.recreate_server(server, "mc1", spec(NEW_ENV))
        assert server_row()["state"] == "running"

    def test_missing_server_is_created(self, add_server, server_row, kube):
        server_id = add_server(state="updating")
        jobs.recreate_server(server_id, "mc1", spec())
        assert kinds(kube, server_id) == KINDS
        assert server_row()["state"] == "running"

    def test_goes_back_to_the_old_settings(self, server, server_row, server_events, kube):
        before = kube.objects[("stateful_set", f"gs-{server}")].spec.template
        kube.behave = lambda env, age: waiting("CrashLoopBackOff", last=exited(2)) if env == NEW_ENV else healthy(age)
        with pytest.raises(GameServerError):
            jobs.recreate_server(server, "mc1", spec(NEW_ENV, image="broken"))
        assert kube.env(f"gs-{server}") == ENV
        assert kube.objects[("stateful_set", f"gs-{server}")].spec.template == before
        assert replicas(kube, server) == 1
        assert "persistent_volume_claim" not in {kind for _, kind, _ in kube.log}
        message = "The game keeps crashing (exit code 2). See its logs or settings"
        assert (server_row()["state"], server_row()["status_message"]) == ("running", f"Failed to apply settings: {message}")
        assert server_events() == [("failed", None, f"Couldn't apply settings: {message}")]

    def test_a_stopped_server_stays_stopped_if_it_fails(self, server, server_row, kube):
        jobs.stop_server(server, "mc1")
        kube.behave = lambda env, age: waiting("InvalidImageName")
        with pytest.raises(GameServerError):
            jobs.recreate_server(server, "mc1", spec(NEW_ENV))
        assert replicas(kube, server) == 0
        assert kube.env(f"gs-{server}") == ENV
        assert server_row()["state"] == "exited"

    def test_failed_if_the_old_settings_do_not_work_either(self, server, server_row, kube):
        kube.behave = lambda env, age: waiting("InvalidImageName", str(env == NEW_ENV))
        with pytest.raises(GameServerError):
            jobs.recreate_server(server, "mc1", spec(NEW_ENV))
        assert server_row()["state"] == "failed"
        assert server_row()["status_message"].endswith("InvalidImageName: True")  # about the new settings
        assert replicas(kube, server) == 0

    def test_a_rollback_fits_in_the_job(self, server, kube):
        kube.shutdown_seconds = 60
        kube.behave = lambda env, age: waiting("ContainerCreating")
        started = kube.clock.now
        with pytest.raises(GameServerError):
            jobs.recreate_server(server, "mc1", spec(NEW_ENV))
        assert kube.clock.now - started < 900
        assert kube.env(f"gs-{server}") == ENV


# ---------------------------------------------------------------------------
# start / stop / restart
# ---------------------------------------------------------------------------
class TestLifecycle:
    def test_stop_waits_for_the_pod(self, server, server_row, kube):
        kube.shutdown_seconds = 20
        started = kube.clock.now
        assert jobs.stop_server(server, "mc1") == "Finished"
        assert kube.clock.now - started >= 20
        assert kinds(kube, server) == KINDS
        assert replicas(kube, server) == 0
        assert server_row()["state"] == "exited"

    def test_failed_stop(self, server, server_row, kube):
        kube.shutdown_seconds = 1000
        with pytest.raises(GameServerError):
            jobs.stop_server(server, "mc1")
        assert (server_row()["state"], server_row()["status_message"]) == (
            "running", "Failed to stop: The game didn't shut down in time")

    def test_start(self, server, server_row, kube):
        jobs.stop_server(server, "mc1")
        assert jobs.start_server(server, "mc1") == "Finished"
        assert replicas(kube, server) == 1
        assert server_row()["state"] == "running"

    def test_start_does_not_disturb_a_running_game(self, server, kube):
        kube.behave = lambda env, age: running(restarts=7)  # over its lifetime
        jobs.start_server(server, "mc1")
        assert ("scale to 0", "stateful_set", f"gs-{server}") not in kube.log

    def test_start_replaces_a_crashing_pod(self, server, server_row, kube):
        since = kube.clock.now
        kube.behave = lambda env, age: (
            waiting("CrashLoopBackOff") if kube.clock.now - age < since else healthy(age))
        jobs.start_server(server, "mc1")
        assert server_row()["state"] == "running"

    def test_restart(self, server, server_row, kube):
        assert jobs.restart_server(server, "mc1") == "Finished"
        assert [entry[0] for entry in kube.log if entry[1] == "stateful_set"][0] == "scale to 0"
        assert replicas(kube, server) == 1
        assert server_row()["state"] == "running"

    @pytest.mark.parametrize("job, settled", [
        (jobs.start_server, "failed"), (jobs.stop_server, "running"), (jobs.restart_server, "failed"),
    ])
    def test_not_in_the_cluster(self, add_server, server_row, kube, job, settled):
        server_id = add_server()
        with pytest.raises(GameServerError):
            job(server_id, "mc1")
        assert server_row()["state"] == settled
        assert "doesn't exist in Kubernetes" in server_row()["status_message"]

    def test_start_uses_the_current_service_settings(self, server, kube):
        service = kube.objects[("service", f"gs-{server}")]
        service.metadata.finalizers = ["service.kubernetes.io/load-balancer-cleanup"]
        service.metadata.annotations["controller"] = "note"
        configure(kube, service_type="LoadBalancer", load_balancer_class="a")
        jobs.start_server(server, "mc1")
        service = kube.objects[("service", f"gs-{server}")]
        assert (service.spec.type, service.spec.load_balancer_class) == ("LoadBalancer", "a")
        assert service.metadata.finalizers and service.metadata.annotations["controller"] == "note"

        configure(kube, service_type="LoadBalancer")  # the class can't be unset, so it stays
        jobs.start_server(server, "mc1")
        assert kube.objects[("service", f"gs-{server}")].spec.load_balancer_class == "a"

        kube.log.clear()
        configure(kube, service_type="LoadBalancer", load_balancer_class="b")
        jobs.start_server(server, "mc1")
        assert [verb for verb, kind, _ in kube.log if kind == "service"] == ["delete", "create"]


# ---------------------------------------------------------------------------
# delete_server
# ---------------------------------------------------------------------------
class TestDelete:
    def test_removes_everything_and_waits(self, server, mark_deleted, kube):
        kube.shutdown_seconds = 20
        mark_deleted(server)
        started = kube.clock.now
        assert jobs.delete_server(server, "mc1") == "Finished"
        assert kube.objects == {}
        assert kube.clock.now - started >= 20

    def test_already_gone(self, kube):
        assert jobs.delete_server(1, "mc1") == "Finished"

    def test_one_failure_does_not_keep_the_rest(self, server, kube):
        kube.fail[("delete", "service")] = api_error(500, "boom")
        with pytest.raises(ApiException):
            jobs.delete_server(server, "mc1")
        assert kinds(kube, server) == {"service"}

    def test_only_that_server(self, server, add_server, kube):
        other = add_server("mc2", port=10001)
        jobs.create_server(other, "mc2", spec())
        jobs.delete_server(server, "mc1")
        assert kinds(kube, other) == KINDS


class TestDeletedMeanwhile:
    """The delete job can run on another worker while a server is being made."""

    def test_before_the_job_starts(self, add_server, mark_deleted, kube):
        server_id = add_server()
        mark_deleted(server_id)
        assert jobs.create_server(server_id, "mc1", spec()) == "Deleted"
        assert kube.log == []

    @pytest.mark.parametrize("moment", [
        ("create", "secret"), ("create", "stateful_set"), ("create", "persistent_volume_claim"), ("create", "service"),
        ("read", "pod"),
    ])
    def test_while_creating(self, add_server, mark_deleted, server_row, kube, moment):
        server_id = add_server()

        def delete():
            mark_deleted(server_id)
            jobs.delete_server(server_id, "mc1")
        kube.before[moment] = delete
        assert jobs.create_server(server_id, "mc1", spec()) == "Deleted"
        assert kube.objects == {}
        assert server_row("mc1 (deleted)")["state"] == "deleted"

    def test_stops_waiting_for_a_slow_start(self, add_server, mark_deleted, kube):
        server_id = add_server()

        def behave(env, age):
            if age > 10:
                mark_deleted(server_id)
            return waiting("ContainerCreating")
        kube.behave = behave
        started = kube.clock.now
        assert jobs.create_server(server_id, "mc1", spec()) == "Deleted"
        assert kube.clock.now - started < 30
        assert kube.objects == {}

    @pytest.mark.parametrize("job", [
        lambda i: jobs.recreate_server(i, "mc1", spec(NEW_ENV)), lambda i: jobs.start_server(i, "mc1"),
    ])
    @pytest.mark.parametrize("moment", [("replace", "service"), ("read", "persistent_volume_claim")])
    def test_other_jobs(self, server, mark_deleted, server_events, kube, job, moment):
        def delete():
            mark_deleted(server)
            jobs.delete_server(server, "mc1")
        kube.before[moment] = delete
        assert job(server) == "Deleted"
        assert kube.objects == {}
        assert server_events("mc1 (deleted)") == []


class TestErrorMessage:
    def test_kubernetes_message(self):
        assert KubernetesBackend.error_message(api_error(403, "exceeded quota")) == "exceeded quota"

    @pytest.mark.parametrize("body", [None, "<html>", "[]", "{}"])
    def test_without_a_message(self, body):
        e = ApiException(status=502, reason="Bad Gateway")
        e.body = body
        assert KubernetesBackend.error_message(e) == "Kubernetes answered 502 Bad Gateway"

    def test_unreachable(self):
        assert KubernetesBackend.error_message(MaxRetryError(None, "/")) == "Kubernetes can't be reached"

    def test_long_messages_are_cut(self):
        assert len(KubernetesBackend.error_message(GameServerError("x" * 2000))) == 500

    def test_exception_without_a_message(self):
        assert KubernetesBackend.error_message(TimeoutError()) == "TimeoutError"


def test_objects_are_valid_for_the_client(add_server, kube):
    """Serialises everything, which fails on values of the wrong type."""
    jobs.create_server(add_server(), "mc1", spec())
    for obj in kube.objects.values():
        assert k8s.ApiClient().sanitize_for_serialization(obj)
