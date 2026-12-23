"""
Runs each game server as its own pod in KUBE_NAMESPACE. A server is a Secret
(its settings), a PersistentVolumeClaim (its data), a StatefulSet and a Service,
all named gs-<server id>. Stopped servers have a StatefulSet with no replicas.
"""
import json
import logging
import os
import time
from dataclasses import dataclass, field
from functools import partial

from kubernetes import client as k8s
from kubernetes import config as k8s_config
from kubernetes.client.exceptions import ApiException
from kubernetes.utils.quantity import parse_quantity
from rq import get_current_job
from urllib3.exceptions import HTTPError

from tasks.db import is_deleted
from tasks.runtime import RolledBack, ServerDeleted, protocols

logger = logging.getLogger("rq.worker")

NAME_ANNOTATION = "playhub/server-name"
PORT_ANNOTATION = "playhub/port"
STORAGE_ANNOTATION = "playhub/storage"
CONTAINER = "game"

# How long a game gets to save and shut down before Kubernetes kills it.
GRACE_PERIOD_SECONDS = 120
STOP_TIMEOUT_SECONDS = GRACE_PERIOD_SECONDS + 60

# A job must be done, including any clean-up or rollback, before RQ kills it.
DEFAULT_JOB_TIMEOUT_SECONDS = 900
JOB_MARGIN_SECONDS = 30
STOP_RESERVE_SECONDS = 30
ROLLBACK_RESERVE_SECONDS = 150

POLL_SECONDS = 2
REQUEST_TIMEOUT_SECONDS = 30
# A game counts as started once it has been running this long, so one that
# crashes right away is noticed.
STABLE_SECONDS = 10
# How long problems that can solve themselves may last: a registry hiccup, a
# volume being provisioned, a namespace quota freeing up.
CONTAINER_PROBLEM_GRACE_SECONDS = 30
UNSCHEDULABLE_GRACE_SECONDS = 120
NO_POD_GRACE_SECONDS = 30

# Reasons a container waits that mean something is wrong.
CONTAINER_PROBLEMS = {
    "ErrImagePull", "ImagePullBackOff", "InvalidImageName", "ErrImageNeverPull", "RegistryUnavailable",
    "CreateContainerConfigError", "CreateContainerError", "RunContainerError",
}
# Events an autoscaler puts on an unschedulable pod it is adding a node for.
SCALE_UP_EVENTS = {"TriggeredScaleUp", "Nominated"}

MAX_MESSAGE_LENGTH = 500


class GameServerError(Exception):
    """Something is wrong with a game server, in words its owner can read."""


def object_name(server_id) -> str:
    return f"gs-{server_id}"


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
def _env(name, default=None):
    return os.environ.get(name, "").strip() or default


def _json_map(name) -> dict[str, str]:
    raw = _env(name)
    if raw is None:
        return {}
    try:
        value = json.loads(raw)
    except ValueError as e:
        raise ValueError(f"{name} is not valid JSON: {e}")
    if not isinstance(value, dict) or not all(isinstance(v, str) for v in value.values()):
        raise ValueError(f"{name} must be a JSON object with text values")
    return value


def _quantity(name, default=None):
    value = _env(name, default)
    if value is not None:
        try:
            parse_quantity(value)
        except ValueError:
            raise ValueError(f"{name} is not a valid Kubernetes quantity: '{value}'")
    return value


@dataclass(frozen=True)
class KubernetesSettings:
    namespace: str = "playhub-games"
    service_type: str = "NodePort"
    service_annotations: dict = field(default_factory=dict)
    load_balancer_class: str | None = None
    storage_class: str | None = None
    storage_size: str = "10Gi"
    cpu_request: str = "250m"
    memory_request: str = "1Gi"
    memory_limit: str = "4Gi"
    cpu_limit: str | None = None
    node_selector: dict = field(default_factory=dict)
    start_timeout: int = 600

    @classmethod
    def from_env(cls):
        """Reads the KUBE_* variables. Raises ValueError if one is invalid."""
        service_type = _env("KUBE_SERVICE_TYPE", cls.service_type)
        if service_type not in ("LoadBalancer", "NodePort", "ClusterIP"):
            raise ValueError(f"KUBE_SERVICE_TYPE must be LoadBalancer, NodePort or ClusterIP, not '{service_type}'")
        start_timeout = _env("KUBE_START_TIMEOUT_SECONDS", str(cls.start_timeout))
        if not start_timeout.isdigit() or int(start_timeout) == 0:
            raise ValueError(f"KUBE_START_TIMEOUT_SECONDS must be a positive whole number, not '{start_timeout}'")
        return cls(
            namespace=_env("KUBE_NAMESPACE", cls.namespace),
            service_type=service_type,
            service_annotations=_json_map("KUBE_SERVICE_ANNOTATIONS"),
            load_balancer_class=_env("KUBE_LOAD_BALANCER_CLASS"),
            storage_class=_env("KUBE_STORAGE_CLASS"),
            storage_size=_quantity("KUBE_STORAGE_SIZE", cls.storage_size),
            cpu_request=_quantity("KUBE_CPU_REQUEST", cls.cpu_request),
            memory_request=_quantity("KUBE_MEMORY_REQUEST", cls.memory_request),
            memory_limit=_quantity("KUBE_MEMORY_LIMIT", cls.memory_limit),
            cpu_limit=_quantity("KUBE_CPU_LIMIT"),
            node_selector=_json_map("KUBE_NODE_SELECTOR"),
            start_timeout=int(start_timeout),
        )


def load_kubernetes_config():
    """Uses the pod's service account, or a kubeconfig outside a cluster."""
    try:
        k8s_config.load_incluster_config()
    except k8s_config.ConfigException:
        try:
            k8s_config.load_kube_config()
        except (k8s_config.ConfigException, OSError) as e:
            raise ValueError(f"No Kubernetes access: not running in a cluster, and no usable kubeconfig ({e})")


# ---------------------------------------------------------------------------
# Objects
# ---------------------------------------------------------------------------
def _selector(server_id) -> dict:
    return {"app.kubernetes.io/name": "playhub-game", "playhub/server-id": str(server_id)}


def _metadata(server_id, name, game_type, annotations=None):
    return k8s.V1ObjectMeta(
        name=object_name(server_id),
        labels={"app.kubernetes.io/managed-by": "playhub", "playhub/game": game_type, **_selector(server_id)},
        annotations={NAME_ANNOTATION: name, **(annotations or {})},
    )


def _resources(settings, overrides) -> k8s.V1ResourceRequirements:
    def amounts(resource):
        def amount(bound):
            value = overrides.get(f"{resource}_{bound}") or getattr(settings, f"{resource}_{bound}")
            return str(value) if value else None

        request, limit = amount("request"), amount("limit")
        # The two must fit together: what a game sets itself wins over the defaults.
        if limit and parse_quantity(request) > parse_quantity(limit):
            if overrides.get(f"{resource}_limit"):
                request = limit
            else:
                limit = request
        return request, limit

    cpu_request, cpu_limit = amounts("cpu")
    memory_request, memory_limit = amounts("memory")
    limits = {"memory": memory_limit}
    if cpu_limit:
        limits["cpu"] = cpu_limit
    return k8s.V1ResourceRequirements(requests={"cpu": cpu_request, "memory": memory_request}, limits=limits)


def _container_ports(spec) -> list[k8s.V1ContainerPort]:
    """The game port comes first. The names of the others hold their public port, for build_service."""
    ports = []
    for entry in [spec, *spec.get("ports", [])]:
        for protocol in protocols(entry):
            ports.append(k8s.V1ContainerPort(name=f"{entry['port']}-{protocol}" if ports else CONTAINER,
                                             container_port=int(entry["internal_port"]), protocol=protocol.upper()))
    return ports


def build_secret(server_id, name, spec) -> k8s.V1Secret:
    return k8s.V1Secret(metadata=_metadata(server_id, name, spec["game_type"]),
                        string_data={key: str(value) for key, value in spec["env"].items()})


def build_stateful_set(settings, server_id, name, spec) -> k8s.V1StatefulSet:
    metadata = _metadata(server_id, name, spec["game_type"], {
        PORT_ANNOTATION: str(spec["port"]),
        STORAGE_ANNOTATION: str((spec.get("resources") or {}).get("storage") or settings.storage_size),
    })
    volumes = mounts = None
    if spec.get("data_path"):
        claim = k8s.V1PersistentVolumeClaimVolumeSource(claim_name=object_name(server_id))
        volumes = [k8s.V1Volume(name="data", persistent_volume_claim=claim)]
        mounts = [k8s.V1VolumeMount(name="data", mount_path=spec["data_path"])]

    container = k8s.V1Container(
        name=CONTAINER,
        image=spec["image"],
        env_from=[k8s.V1EnvFromSource(secret_ref=k8s.V1SecretEnvSource(name=object_name(server_id)))],
        command=spec.get("command"),
        ports=_container_ports(spec),
        resources=_resources(settings, spec.get("resources") or {}),
        volume_mounts=mounts,
    )
    pod_spec = k8s.V1PodSpec(
        containers=[container],
        volumes=volumes,
        node_selector=settings.node_selector or None,
        automount_service_account_token=False,
        enable_service_links=False,
        termination_grace_period_seconds=GRACE_PERIOD_SECONDS,
        security_context=k8s.V1PodSecurityContext(seccomp_profile=k8s.V1SeccompProfile(type="RuntimeDefault")),
    )
    return k8s.V1StatefulSet(metadata=metadata, spec=k8s.V1StatefulSetSpec(
        replicas=1,
        service_name=object_name(server_id),
        selector=k8s.V1LabelSelector(match_labels=_selector(server_id)),
        template=k8s.V1PodTemplateSpec(
            metadata=k8s.V1ObjectMeta(labels=metadata.labels, annotations={NAME_ANNOTATION: name}),
            spec=pod_spec,
        ),
    ))


def build_claim(settings, stateful_set) -> k8s.V1PersistentVolumeClaim | None:
    """The claim a server's StatefulSet refers to, or None if the game keeps no data."""
    if not stateful_set.spec.template.spec.volumes:
        return None
    size = stateful_set.metadata.annotations.get(STORAGE_ANNOTATION) or settings.storage_size
    return k8s.V1PersistentVolumeClaim(
        metadata=_metadata_like(stateful_set),
        spec=k8s.V1PersistentVolumeClaimSpec(
            access_modes=["ReadWriteOnce"],
            storage_class_name=settings.storage_class,
            resources=k8s.V1VolumeResourceRequirements(requests={"storage": size}),
        ),
    )


def build_service(settings, stateful_set) -> k8s.V1Service:
    """The Service that makes a server's StatefulSet reachable on the server's ports."""
    metadata = _metadata_like(stateful_set)
    metadata.annotations.update(settings.service_annotations)

    def service_port(container_port) -> k8s.V1ServicePort:
        port = int(stateful_set.metadata.annotations[PORT_ANNOTATION] if container_port.name == CONTAINER
                   else container_port.name.split("-")[0])
        return k8s.V1ServicePort(
            name=container_port.name, port=port, target_port=container_port.container_port,
            protocol=container_port.protocol, node_port=port if settings.service_type == "NodePort" else None,
        )

    is_load_balancer = settings.service_type == "LoadBalancer"
    return k8s.V1Service(metadata=metadata, spec=k8s.V1ServiceSpec(
        type=settings.service_type,
        load_balancer_class=settings.load_balancer_class if is_load_balancer else None,
        selector=dict(stateful_set.spec.selector.match_labels),
        ports=[service_port(p) for p in stateful_set.spec.template.spec.containers[0].ports],
    ))


def _metadata_like(stateful_set):
    meta = stateful_set.metadata
    return k8s.V1ObjectMeta(name=meta.name, labels=dict(meta.labels),
                            annotations={NAME_ANNOTATION: meta.annotations[NAME_ANNOTATION]})


# ---------------------------------------------------------------------------
# Reading a pod's state
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Problem:
    kind: str | None = None  # None: nothing to give up on
    grace: float = 0  # how long it may last
    message: str | None = None


def _game_status(pod):
    for status in (pod and pod.status and pod.status.container_statuses) or []:
        if status.name == CONTAINER:
            return status
    return None


def _is_running(pod) -> bool:
    status = _game_status(pod)
    return bool(status and not pod.metadata.deletion_timestamp and status.state and status.state.running)


def _crash_message(status) -> str:
    ended = (status.last_state and status.last_state.terminated) or (status.state and status.state.terminated)
    if ended and ended.reason == "OOMKilled":
        return "The game keeps crashing: it ran out of memory"
    return f"The game keeps crashing{f' (exit code {ended.exit_code})' if ended else ''}. See its logs or settings"


# ---------------------------------------------------------------------------
# Backend
# ---------------------------------------------------------------------------
class KubernetesBackend:
    named_by_id = True

    def __init__(self, settings: KubernetesSettings, core=None, apps=None):
        self.settings = settings
        if core is None:
            load_kubernetes_config()
        self.core = core or k8s.CoreV1Api()
        self.apps = apps or k8s.AppsV1Api()

    @staticmethod
    def error_message(e: Exception) -> str:
        message = str(e) or type(e).__name__
        if isinstance(e, ApiException):
            try:
                message = json.loads(e.body)["message"]
            except (TypeError, ValueError, KeyError):
                message = f"Kubernetes answered {e.status} {e.reason}"
        elif isinstance(e, HTTPError):
            message = "Kubernetes can't be reached"
        return message if len(message) <= MAX_MESSAGE_LENGTH else message[:MAX_MESSAGE_LENGTH - 1] + "…"

    # -- API helpers --------------------------------------------------------
    def _call(self, method, *args, **kwargs):
        return method(*args, _request_timeout=REQUEST_TIMEOUT_SECONDS, **kwargs)

    def _find(self, read, name):
        """The object, or None if there is none."""
        try:
            return self._call(read, name, self.settings.namespace)
        except ApiException as e:
            if e.status == 404:
                return None
            raise

    def _find_stateful_set(self, server_id):
        return self._find(self.apps.read_namespaced_stateful_set, object_name(server_id))

    def _get_stateful_set(self, server_id):
        stateful_set = self._find_stateful_set(server_id)
        if stateful_set is None:
            raise GameServerError("The server doesn't exist in Kubernetes. Delete it and create it again")
        return stateful_set

    def _find_pod(self, server_id):
        return self._find(self.core.read_namespaced_pod, f"{object_name(server_id)}-0")

    @staticmethod
    def _owner(obj) -> str | None:
        return (obj.metadata.annotations or {}).get(NAME_ANNOTATION)

    def _check_owner(self, obj, name):
        """
        Refuses to touch an object of another server with the same id, e.g. left
        by an earlier installation: it may hold someone else's world.
        """
        owner = self._owner(obj)
        if owner != name:
            raise GameServerError(f"{obj.metadata.name} already exists in the namespace {self.settings.namespace} and "
                                  f"belongs to another server ({owner or 'not made by PlayHub'})")

    def _apply(self, kind, body, name):
        """Creates an object, or replaces the one a previous attempt left."""
        namespace = self.settings.namespace
        api = self.apps if kind == "stateful_set" else self.core
        existing = self._find(getattr(api, f"read_namespaced_{kind}"), body.metadata.name)
        if existing is None:
            return self._call(getattr(api, f"create_namespaced_{kind}"), namespace, body)
        self._check_owner(existing, name)
        if kind == "persistent_volume_claim":
            return existing  # the data; claims can't be changed anyway
        if kind == "service":
            if existing.spec.type == body.spec.type == "LoadBalancer":
                # The class can't be changed on an existing Service.
                if body.spec.load_balancer_class is None:
                    body.spec.load_balancer_class = existing.spec.load_balancer_class
                elif body.spec.load_balancer_class != existing.spec.load_balancer_class:
                    self._call(api.delete_namespaced_service, body.metadata.name, namespace)
                    return self._call(api.create_namespaced_service, namespace, body)
            # Load balancer controllers keep their own notes here.
            body.metadata.annotations = {**existing.metadata.annotations, **body.metadata.annotations}
            body.metadata.finalizers = existing.metadata.finalizers
        return self._call(getattr(api, f"replace_namespaced_{kind}"), body.metadata.name, namespace, body)

    def _apply_network_and_storage(self, stateful_set, name):
        claim = build_claim(self.settings, stateful_set)
        if claim:
            self._apply("persistent_volume_claim", claim, name)
        self._apply("service", build_service(self.settings, stateful_set), name)

    def _scale(self, server_id, replicas):
        self._call(self.apps.patch_namespaced_stateful_set, object_name(server_id), self.settings.namespace,
                   {"spec": {"replicas": replicas}})

    # -- Waiting ------------------------------------------------------------
    @staticmethod
    def _deadline() -> float:
        """When this job must be done, on the monotonic clock."""
        job = get_current_job()
        timeout = (job and job.timeout) or DEFAULT_JOB_TIMEOUT_SECONDS
        return time.monotonic() + max(timeout - JOB_MARGIN_SECONDS, timeout / 2)

    def _read_for_wait(self, read, *args):
        """
        Returns (True, result), or (False, None) if Kubernetes can't answer right
        now: a hiccup shouldn't fail a job that has been waiting for minutes.
        """
        try:
            return True, read(*args)
        except HTTPError as e:
            logger.warning(f"Kubernetes can't be reached: {e}")
        except ApiException as e:
            if e.status != 429 and e.status < 500:
                raise
            logger.warning(f"Kubernetes answered {e.status} {e.reason}")
        return False, None

    def _wait_until_stopped(self, server_id, deadline):
        until = min(time.monotonic() + STOP_TIMEOUT_SECONDS, deadline)
        while True:
            answered, pod = self._read_for_wait(self._find_pod, server_id)
            if answered and pod is None:
                return
            if time.monotonic() >= until:
                raise GameServerError("The game didn't shut down in time")
            time.sleep(POLL_SECONDS)

    def _wait_until_running(self, server_id, until, timeout):
        """
        Returns once the game runs. Raises ServerDeleted if the server is deleted
        meanwhile, or GameServerError as soon as it is clear it won't start.
        """
        problem = Problem()
        problem_since = running_since = first_restarts = restarts = pull_error = pod = None
        while True:
            if is_deleted(server_id):
                raise ServerDeleted()
            now = time.monotonic()
            answered, found = self._read_for_wait(self._find_pod, server_id)
            if answered:
                pod = found
                status = _game_status(pod)
                if status:
                    if first_restarts is None:
                        first_restarts = status.restart_count
                    waiting = status.state and status.state.waiting
                    if status.restart_count - first_restarts >= 2 or (waiting and waiting.reason == "CrashLoopBackOff"):
                        raise GameServerError(_crash_message(status))
                    # ErrImagePull says why; ImagePullBackOff, which follows, only that it will retry.
                    if waiting and waiting.reason == "ErrImagePull":
                        pull_error = waiting.message or pull_error

                if _is_running(pod):
                    if running_since is None or status.restart_count != restarts:
                        running_since, restarts = now, status.restart_count
                    if now - running_since >= STABLE_SECONDS:
                        return
                    problem = Problem()
                else:
                    running_since = None
                    previous, problem = problem, self._diagnose(server_id, pod, pull_error)
                    if problem.kind != previous.kind:
                        problem_since = now
                    if problem.kind and now - problem_since >= problem.grace:
                        raise GameServerError(problem.message)

            if now >= until:
                message = problem.message or (pod and self._last_warning("Pod", pod.metadata.name, pod.metadata.uid))
                raise GameServerError(f"The game didn't start within {int(timeout)} seconds" +
                                      (f": {message}" if message else ""))
            time.sleep(POLL_SECONDS)

    def _diagnose(self, server_id, pod, pull_error) -> Problem:
        """What keeps a pod that isn't running from it, if anything is wrong."""
        if pod is None:
            reason = self._last_warning("StatefulSet", object_name(server_id))
            return Problem("no pod", NO_POD_GRACE_SECONDS, reason or "Kubernetes didn't create its pod")

        status = _game_status(pod)
        waiting = status and status.state and status.state.waiting
        if waiting and waiting.reason in CONTAINER_PROBLEMS:
            detail = pull_error if waiting.reason == "ImagePullBackOff" and pull_error else waiting.message
            grace = 0 if waiting.reason == "InvalidImageName" else CONTAINER_PROBLEM_GRACE_SECONDS
            return Problem("container", grace, f"{waiting.reason}: {detail}" if detail else waiting.reason)

        for condition in (pod.status and pod.status.conditions) or []:
            if condition.type == "PodScheduled" and condition.reason == "Unschedulable":
                message = f"No node can run it: {condition.message}"
                if any(e.reason in SCALE_UP_EVENTS for e in self._events("Pod", pod.metadata.name, pod.metadata.uid)):
                    return Problem(message=message)  # a node is coming
                return Problem("unschedulable", UNSCHEDULABLE_GRACE_SECONDS, message)
        return Problem()

    def _events(self, kind, name, uid=None) -> list:
        """Events about an object, oldest first. They only improve messages, so failures are ignored."""
        selector = f"involvedObject.kind={kind},involvedObject.name={name}"
        if uid:
            selector += f",involvedObject.uid={uid}"  # not an earlier pod with this name
        try:
            events = self._call(self.core.list_namespaced_event, self.settings.namespace, field_selector=selector).items
        except (ApiException, HTTPError) as e:
            logger.warning(f"Could not read the events of {name}: {self.error_message(e)}")
            return []

        def when(event):
            moment = event.last_timestamp or event.event_time or event.metadata.creation_timestamp
            return moment.timestamp() if moment else 0
        return sorted(events, key=when)

    def _last_warning(self, kind, name, uid=None) -> str | None:
        events = reversed(self._events(kind, name, uid))
        return next((e.message for e in events if e.type == "Warning" and e.message), None)

    # -- Jobs ---------------------------------------------------------------
    def _run_pod(self, server_id, deadline, reserve=STOP_RESERVE_SECONDS):
        """
        Waits for the server's pod to run. If it can't, scales it down again, so
        that it doesn't keep crashing or pulling and the next start is a new try.
        """
        timeout = max(min(self.settings.start_timeout, deadline - reserve - time.monotonic()), POLL_SECONDS)
        try:
            self._wait_until_running(server_id, time.monotonic() + timeout, timeout)
        except ServerDeleted:
            raise
        except Exception:
            self._scale_down_quietly(server_id)
            raise

    def _scale_down_quietly(self, server_id):
        try:
            self._scale(server_id, 0)
        except Exception as e:
            logger.error(f"Could not scale down {object_name(server_id)}: {self.error_message(e)}")

    def _apply_all(self, server_id, name, secret, stateful_set):
        """
        The StatefulSet comes before what can be derived from it: if one of those
        fails (e.g. the port is taken), starting the server makes it again.
        """
        self._apply("secret", secret, name)
        self._apply("stateful_set", stateful_set, name)
        try:
            self._apply_network_and_storage(stateful_set, name)
        except Exception:
            self._scale_down_quietly(server_id)
            raise

    def create(self, server_id, name, spec) -> str:
        deadline = self._deadline()
        existing = self._find_stateful_set(server_id)
        if existing is not None:
            # Left by an earlier attempt. Its pod may have other settings.
            self._check_owner(existing, name)
            self._scale(server_id, 0)
            self._wait_until_stopped(server_id, deadline)
        self._apply_all(server_id, name, build_secret(server_id, name, spec),
                        build_stateful_set(self.settings, server_id, name, spec))
        self._run_pod(server_id, deadline)
        return object_name(server_id)

    def recreate(self, server_id, name, spec) -> str:
        """
        Replaces a server's pod with one using new settings, keeping its volume.
        The old pod is shut down first, so the world is saved and only ever used
        by one pod. Rolls back to the old settings if the new pod can't start.
        """
        deadline = self._deadline()
        old = self._find_stateful_set(server_id)
        if old is None:
            return self.create(server_id, name, spec)
        self._check_owner(old, name)
        old_secret = self._find(self.core.read_namespaced_secret, object_name(server_id))
        was_running = bool(old.spec.replicas)

        try:
            self._scale(server_id, 0)
            self._wait_until_stopped(server_id, deadline)
            self._apply_all(server_id, name, build_secret(server_id, name, spec),
                            build_stateful_set(self.settings, server_id, name, spec))
            self._run_pod(server_id, deadline, reserve=ROLLBACK_RESERVE_SECONDS)
        except ServerDeleted:
            raise
        except Exception as e:
            logger.warning(f"Going back to the old settings of server {name}: {self.error_message(e)}")
            state = self._roll_back(server_id, name, old, old_secret, was_running, deadline)
            raise RolledBack(e, state) from e
        return object_name(server_id)

    def _roll_back(self, server_id, name, old, old_secret, was_running, deadline) -> str:
        """Puts a server back the way it was. Returns the state it ends up in."""
        try:
            # A StatefulSet doesn't replace a pod that never became ready, so
            # make sure the new one is gone before the old settings return.
            self._scale(server_id, 0)
            self._wait_until_stopped(server_id, deadline)
            if old_secret is not None:
                old_secret.metadata = _metadata_like(old)
                self._apply("secret", old_secret, name)
            old.metadata = k8s.V1ObjectMeta(name=old.metadata.name, labels=old.metadata.labels,
                                            annotations=old.metadata.annotations)
            old.status = None
            self._apply("stateful_set", old, name)
            self._apply_network_and_storage(old, name)
            if was_running:
                self._run_pod(server_id, deadline, reserve=0)
        except ServerDeleted:
            raise
        except Exception as e:
            logger.error(f"Failed to restore the old settings of server {name}: {self.error_message(e)}")
            return "failed"
        return "running" if was_running else "exited"

    def start(self, server_id, name, deadline=None):
        deadline = deadline or self._deadline()
        stateful_set = self._get_stateful_set(server_id)
        self._check_owner(stateful_set, name)
        if not _is_running(self._find_pod(server_id)):
            # Whatever is left of the last run, e.g. a crashing pod.
            self._scale(server_id, 0)
            self._wait_until_stopped(server_id, deadline)
        self._apply_network_and_storage(stateful_set, name)
        self._scale(server_id, 1)
        self._run_pod(server_id, deadline)

    def stop(self, server_id, name, deadline=None):
        self._check_owner(self._get_stateful_set(server_id), name)
        self._scale(server_id, 0)
        self._wait_until_stopped(server_id, deadline or self._deadline())

    def restart(self, server_id, name):
        deadline = self._deadline()
        self.stop(server_id, name, deadline)
        self.start(server_id, name, deadline)

    def delete(self, server_id, name):
        """
        Removes a server and its data. Asks for everything to be deleted before
        waiting, so nothing is left even if the pod takes long to shut down.
        """
        deadline = self._deadline()
        object_id = object_name(server_id)
        lookups = [partial(self._find_pod, server_id)]  # its pod goes with the StatefulSet
        errors = []
        for kind, api in (("stateful_set", self.apps), ("service", self.core), ("secret", self.core),
                          ("persistent_volume_claim", self.core)):
            read = getattr(api, f"read_namespaced_{kind}")
            try:
                obj = self._find(read, object_id)
                if obj is None:
                    continue
                if self._owner(obj) != name:
                    logger.warning(f"Leaving the {kind} {object_id} alone: it belongs to {self._owner(obj)}")
                    if kind == "stateful_set":
                        lookups.clear()
                    continue
                self._call(getattr(api, f"delete_namespaced_{kind}"), object_id, self.settings.namespace)
                lookups.append(partial(self._find, read, object_id))
            except Exception as e:
                if not (isinstance(e, ApiException) and e.status == 404):  # 404: another job was faster
                    errors.append(e)
        if errors:
            raise errors[0]

        while not all(self._read_for_wait(lookup) == (True, None) for lookup in lookups):
            if time.monotonic() >= deadline:
                raise GameServerError("Kubernetes didn't finish removing the server in time")
            time.sleep(POLL_SECONDS)
