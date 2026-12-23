"""
The worker against a real Kubernetes cluster. Opt-in, and only meant for a
throwaway cluster; the Docker runner starts one (k3s) for it:

    RUN_KUBE_TESTS=1 ./run-tests.sh worker

KUBE_TEST_KUBECONFIG names an admin kubeconfig. The tests make a namespace that
enforces the "baseline" Pod Security Standard, and run the jobs as a service
account with only the permissions PlayHub's worker needs. redis:7 stands in for
a game server: it runs until stopped and keeps its data in /data.
"""
import os
import socket
import time
import uuid

import pytest
from kubernetes import client as k8s
from kubernetes import config as k8s_config
from kubernetes.client.exceptions import ApiException
from kubernetes.stream import stream

from tasks import gamejobs as jobs
from tasks.kubernetes_backend import GameServerError, KubernetesBackend, KubernetesSettings

pytestmark = [
    pytest.mark.skipif(os.environ.get("RUN_KUBE_TESTS") != "1", reason="set RUN_KUBE_TESTS=1 to run"),
    pytest.mark.timeout(400),
]

IMAGE = os.environ.get("KUBE_TEST_IMAGE", "redis:7")
MISSING_IMAGE = "docker.io/library/playhub-itest-does-not-exist:never"
PORT = 30005
SID = 1  # the only row in each test's database

# Everything the worker may do, all within the games namespace.
WORKER_RULES = [
    ("apps", ["statefulsets"], ["get", "list", "watch", "create", "patch", "update", "delete"]),
    ("", ["services", "persistentvolumeclaims", "secrets"],
     ["get", "list", "watch", "create", "patch", "update", "delete"]),
    ("", ["pods", "events"], ["get", "list", "watch"]),
]


def spec(env=None, image=IMAGE, **changes):
    return {"game_type": "redis", "image": image, "env": env or {}, "port": PORT, "internal_port": 6379,
            "protocol": "tcp", "data_path": "/data", "resources": {}, **changes}


class Cluster:
    def __init__(self, admin: k8s.ApiClient, namespace: str):
        self.core = k8s.CoreV1Api(admin)
        self.apps = k8s.AppsV1Api(admin)
        self.namespace = namespace

    def names(self) -> list[str]:
        """Every object a server can leave behind."""
        found = [
            *self.apps.list_namespaced_stateful_set(self.namespace).items,
            *self.core.list_namespaced_pod(self.namespace).items,
            *self.core.list_namespaced_service(self.namespace).items,
            *self.core.list_namespaced_secret(self.namespace).items,
            *self.core.list_namespaced_persistent_volume_claim(self.namespace).items,
        ]
        return [obj.metadata.name for obj in found]

    def replicas(self) -> int:
        return self.apps.read_namespaced_stateful_set(f"gs-{SID}", self.namespace).spec.replicas

    def pod_uid(self) -> str:
        return self.core.read_namespaced_pod(f"gs-{SID}-0", self.namespace).metadata.uid

    def run(self, command) -> str:
        # On its own client: stream() temporarily changes how the client it uses makes requests.
        core = k8s.CoreV1Api(k8s.ApiClient(self.core.api_client.configuration))
        return stream(core.connect_get_namespaced_pod_exec, f"gs-{SID}-0", self.namespace, container="game",
                      command=["sh", "-c", command], stdout=True, stderr=True).strip()

    def answers(self) -> bool:
        """Whether the game can be reached on its public port."""
        addresses = self.core.list_node().items[0].status.addresses
        node_ip = next(a.address for a in addresses if a.type == "InternalIP")
        with socket.create_connection((node_ip, PORT), timeout=5) as connection:
            connection.sendall(b"PING\r\n")
            return connection.recv(100).startswith(b"+PONG")


def wait_for(check, seconds=120):
    until = time.monotonic() + seconds
    while True:
        try:
            result = check()
            if result:
                return result
        except Exception as e:
            result = e
        assert time.monotonic() < until, f"gave up waiting: {result}"
        time.sleep(1)


@pytest.fixture(scope="module")
def cluster():
    path = os.environ["KUBE_TEST_KUBECONFIG"]
    admin = wait_for(lambda: k8s_config.new_client_from_config(path))
    core, rbac = k8s.CoreV1Api(admin), k8s.RbacAuthorizationV1Api(admin)
    wait_for(lambda: any(c.type == "Ready" and c.status == "True"
                         for node in core.list_node().items for c in node.status.conditions))
    wait_for(lambda: k8s.StorageV1Api(admin).list_storage_class().items)

    namespace = f"playhub-itest-{uuid.uuid4().hex[:8]}"
    core.create_namespace(k8s.V1Namespace(metadata=k8s.V1ObjectMeta(
        name=namespace, labels={"pod-security.kubernetes.io/enforce": "baseline"})))
    core.create_namespaced_service_account(namespace, k8s.V1ServiceAccount(metadata=k8s.V1ObjectMeta(name="worker")))
    rbac.create_namespaced_role(namespace, k8s.V1Role(metadata=k8s.V1ObjectMeta(name="worker"), rules=[
        k8s.V1PolicyRule(api_groups=[group], resources=resources, verbs=verbs)
        for group, resources, verbs in WORKER_RULES]))
    rbac.create_namespaced_role_binding(namespace, k8s.V1RoleBinding(
        metadata=k8s.V1ObjectMeta(name="worker"),
        role_ref=k8s.V1RoleRef(api_group="rbac.authorization.k8s.io", kind="Role", name="worker"),
        subjects=[k8s.RbacV1Subject(kind="ServiceAccount", name="worker", namespace=namespace)]))
    yield Cluster(admin, namespace)
    core.delete_namespace(namespace)


@pytest.fixture(scope="module")
def backend(cluster):
    """A backend that is signed in as the worker's service account."""
    request = k8s.AuthenticationV1TokenRequest(spec=k8s.V1TokenRequestSpec(audiences=[], expiration_seconds=3600))
    token = cluster.core.create_namespaced_service_account_token("worker", cluster.namespace, request).status.token
    admin = cluster.core.api_client.configuration
    config = k8s.Configuration(host=admin.host)
    config.ssl_ca_cert = admin.ssl_ca_cert
    config.api_key["authorization"] = f"Bearer {token}"
    worker = k8s.ApiClient(config)
    settings = KubernetesSettings(namespace=cluster.namespace, storage_size="64Mi", cpu_request="50m",
                                  memory_request="32Mi", memory_limit="128Mi", start_timeout=180)
    return KubernetesBackend(settings, core=k8s.CoreV1Api(worker), apps=k8s.AppsV1Api(worker))


@pytest.fixture
def server(cluster, backend, monkeypatch, add_server):
    monkeypatch.setattr(jobs, "_backend", backend)
    assert add_server("mc1", state="starting") == SID
    yield SID
    jobs.delete_server(SID, "mc1")
    assert cluster.names() == []


def test_the_worker_has_no_other_permissions(cluster, backend):
    for forbidden in (
        lambda: backend.core.list_namespaced_secret("kube-system"),
        lambda: backend.core.delete_namespaced_pod("gs-1-0", cluster.namespace),
        lambda: backend.core.list_node(),
    ):
        with pytest.raises(ApiException) as e:
            forbidden()
        assert e.value.status == 403


def test_full_lifecycle_keeps_the_world(cluster, server, server_row):
    jobs.create_server(SID, "mc1", spec({"PLAYHUB": "1", "REMOVED": "x"}))
    assert (server_row()["state"], server_row()["container_id"]) == ("running", "gs-1")
    assert sorted(cluster.names()) == ["gs-1", "gs-1", "gs-1", "gs-1", "gs-1-0"]
    assert cluster.run("echo $PLAYHUB") == "1"
    assert cluster.run("ls /var/run/secrets/kubernetes.io 2>/dev/null; echo done") == "done"  # no API token
    wait_for(cluster.answers, 30)
    cluster.run("echo world-save-1 > /data/marker")
    first_pod = cluster.pod_uid()

    jobs.stop_server(SID, "mc1")
    assert server_row()["state"] == "exited"
    assert "gs-1-0" not in cluster.names()

    jobs.start_server(SID, "mc1")
    assert server_row()["state"] == "running"
    assert cluster.run("cat /data/marker") == "world-save-1"

    jobs.restart_server(SID, "mc1")
    assert server_row()["state"] == "running"

    second_pod = cluster.pod_uid()
    assert second_pod != first_pod
    jobs.recreate_server(SID, "mc1", spec({"PLAYHUB": "2"}))
    assert cluster.pod_uid() != second_pod
    assert cluster.run("echo $PLAYHUB-$REMOVED") == "2-"
    assert cluster.run("cat /data/marker") == "world-save-1"
    wait_for(cluster.answers, 30)

    # A second attempt at creating it (a retried job) doesn't lose anything.
    jobs.create_server(SID, "mc1", spec({"PLAYHUB": "3"}))
    assert cluster.run("echo $PLAYHUB; cat /data/marker").split() == ["3", "world-save-1"]

    jobs.delete_server(SID, "mc1")
    assert cluster.names() == []


def test_bad_image(cluster, server, server_row):
    started = time.monotonic()
    with pytest.raises(GameServerError):
        jobs.create_server(SID, "mc1", spec(image=MISSING_IMAGE))
    assert time.monotonic() - started < 120
    assert server_row()["state"] == "failed"
    assert "ImagePull" in server_row()["status_message"]
    assert cluster.replicas() == 0


def test_settings_that_do_not_work_are_rolled_back(cluster, server, server_row):
    jobs.create_server(SID, "mc1", spec({"PLAYHUB": "1"}))
    cluster.run("echo world-save-1 > /data/marker")
    with pytest.raises(GameServerError):
        jobs.recreate_server(SID, "mc1", spec({"PLAYHUB": "2"}, image=MISSING_IMAGE))
    assert server_row()["state"] == "running"
    assert server_row()["status_message"].startswith("Failed to apply settings:")
    assert cluster.run("echo $PLAYHUB; cat /data/marker").split() == ["1", "world-save-1"]


def test_crash_loop(server, server_row):
    # hello-world exits right after it starts.
    with pytest.raises(GameServerError, match="keeps crashing"):
        jobs.create_server(SID, "mc1", spec(image="hello-world"))
    assert server_row()["state"] == "failed"


@pytest.fixture(params=["limit range", "quota"])
def memory_policy(request, cluster):
    """Lets a container (or the namespace) have at most 256Mi. Returns what the rejection mentions."""
    meta = k8s.V1ObjectMeta(name="policy")
    if request.param == "quota":
        cluster.core.create_namespaced_resource_quota(cluster.namespace, k8s.V1ResourceQuota(
            metadata=meta, spec=k8s.V1ResourceQuotaSpec(hard={"limits.memory": "256Mi"})))
        # Enforced once the cluster has counted what is in use.
        wait_for(lambda: cluster.core.read_namespaced_resource_quota("policy", cluster.namespace).status.used, 30)
        yield "exceeded quota"
        cluster.core.delete_namespaced_resource_quota("policy", cluster.namespace)
    else:
        cluster.core.create_namespaced_limit_range(cluster.namespace, k8s.V1LimitRange(
            metadata=meta, spec=k8s.V1LimitRangeSpec(
                limits=[k8s.V1LimitRangeItem(type="Container", max={"memory": "256Mi"})])))
        yield "maximum memory usage per Container is 256Mi"
        cluster.core.delete_namespaced_limit_range("policy", cluster.namespace)


def test_pod_the_namespace_does_not_allow(cluster, server, server_row, memory_policy):
    """Such a pod never appears; only an event on the StatefulSet says why."""
    started = time.monotonic()
    with pytest.raises(GameServerError, match=memory_policy):
        jobs.create_server(SID, "mc1", spec(resources={"memory_limit": "512Mi"}))
    assert time.monotonic() - started < 60
    assert server_row()["state"] == "failed"
    assert memory_policy in server_row()["status_message"]
    assert cluster.replicas() == 0


def test_port_in_use(cluster, server, server_row):
    """The start after a port conflict makes the missing Service."""
    holder = k8s.V1Service(metadata=k8s.V1ObjectMeta(name="holder"), spec=k8s.V1ServiceSpec(
        type="NodePort", ports=[k8s.V1ServicePort(port=1, node_port=PORT)]))
    cluster.core.create_namespaced_service(cluster.namespace, holder)
    try:
        with pytest.raises(ApiException):
            jobs.create_server(SID, "mc1", spec())
        assert "already allocated" in server_row()["status_message"]
    finally:
        cluster.core.delete_namespaced_service("holder", cluster.namespace)
    jobs.start_server(SID, "mc1")
    assert server_row()["state"] == "running"
    wait_for(cluster.answers, 30)


def test_deleted_while_starting(cluster, server, mark_deleted, monkeypatch):
    """The delete job finished before this job's last objects were made."""
    apply = jobs._backend._apply_network_and_storage

    def delete_first(stateful_set, name):
        mark_deleted(SID)
        jobs._backend.delete(SID, name)
        apply(stateful_set, name)
    monkeypatch.setattr(jobs._backend, "_apply_network_and_storage", delete_first)
    assert jobs.create_server(SID, "mc1", spec()) == "Deleted"
    assert cluster.names() == []
