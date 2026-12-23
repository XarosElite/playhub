"""An in-memory Kubernetes API that runs a StatefulSet's pod, on a clock that only moves when the worker sleeps."""
import base64
import copy
import datetime
import json
import re

from kubernetes import client as k8s
from kubernetes.client.exceptions import ApiException


def api_error(status, message, reason="Error"):
    e = ApiException(status=status, reason=reason)
    e.body = json.dumps({"message": message})
    return e


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


# What a pod can do: functions of its age in seconds that return its status.
def _status(state, restarts=0, last=None):
    return k8s.V1PodStatus(container_statuses=[k8s.V1ContainerStatus(
        name="game", image="", image_id="", ready=False, restart_count=restarts, state=state, last_state=last)])


def waiting(reason, message=None, **kwargs):
    return _status(k8s.V1ContainerState(waiting=k8s.V1ContainerStateWaiting(reason=reason, message=message)), **kwargs)


def running(restarts=0):
    return _status(k8s.V1ContainerState(running=k8s.V1ContainerStateRunning()), restarts)


def exited(code, reason="Error"):
    return k8s.V1ContainerState(terminated=k8s.V1ContainerStateTerminated(exit_code=code, reason=reason))


def unschedulable(message):
    return k8s.V1PodStatus(conditions=[k8s.V1PodCondition(
        type="PodScheduled", status="False", reason="Unschedulable", message=message)])


def healthy(age):
    return waiting("ContainerCreating") if age < 6 else running()


class FakeKubernetes:
    """Serves as both CoreV1Api and AppsV1Api."""

    def __init__(self, clock):
        self.clock = clock
        self.objects = {}  # (kind, name) -> object
        self.log = []  # (verb, kind, name) of every change
        self.fail = {}  # (verb, kind) -> exception
        self.before = {}  # (verb, kind) -> function called once, before the call is handled
        self.behave = lambda env, age: healthy(age)  # what pods do; None: the pod isn't created
        self.events = []
        self.shutdown_seconds = 4
        self._pod_since = {}  # StatefulSet name -> when its pod started
        self._pod_until = {}  # StatefulSet name -> when its old pod is gone

    def __getattr__(self, method):
        match = re.fullmatch(r"(read|create|replace|patch|delete)_namespaced_(\w+)", method)
        if not match:
            raise AttributeError(method)
        verb, kind = match.groups()

        def call(*args, _request_timeout):
            hook = self.before.pop((verb, kind), None)
            if hook:
                hook()
            if (verb, kind) in self.fail:
                raise self.fail[(verb, kind)]
            return getattr(self, f"_{verb}")(kind, *args)
        return call

    def list_namespaced_event(self, namespace, field_selector, _request_timeout):
        wanted = dict(part.split("=") for part in field_selector.split(","))
        return k8s.CoreV1EventList(items=[e for e in self.events if e.involved_object.kind == wanted["involvedObject.kind"]
                                          and e.involved_object.name == wanted["involvedObject.name"]])

    def add_event(self, kind, name, reason, message, type="Warning"):
        self.events.append(k8s.CoreV1Event(
            involved_object=k8s.V1ObjectReference(kind=kind, name=name), metadata=k8s.V1ObjectMeta(name="event"),
            reason=reason, message=message, type=type))

    # -- verbs --
    def _get(self, kind, name):
        if (kind, name) not in self.objects:
            raise api_error(404, f'{kind} "{name}" not found')
        return self.objects[(kind, name)]

    def _read(self, kind, name, namespace):
        if kind == "pod":
            return self._pod(name)
        return copy.deepcopy(self._get(kind, name))

    def _store(self, verb, kind, name, body):
        body = copy.deepcopy(body)
        if kind == "secret" and body.string_data is not None:
            body.data = {k: base64.b64encode(v.encode()).decode() for k, v in body.string_data.items()}
            body.string_data = None
        self.objects[(kind, name)] = body
        self.log.append((verb, kind, name))
        self._reconcile()

    def _create(self, kind, namespace, body):
        name = body.metadata.name
        if (kind, name) in self.objects:
            raise api_error(409, f'{kind} "{name}" already exists')
        self._store("create", kind, name, body)

    def _replace(self, kind, name, namespace, body):
        self._get(kind, name)
        self._store("replace", kind, name, body)

    def _patch(self, kind, name, namespace, body):
        assert kind == "stateful_set" and list(body) == ["spec"] and list(body["spec"]) == ["replicas"]
        self._get(kind, name).spec.replicas = body["spec"]["replicas"]
        self.log.append((f"scale to {body['spec']['replicas']}", kind, name))
        self._reconcile()

    def _delete(self, kind, name, namespace):
        self._get(kind, name)
        del self.objects[(kind, name)]
        self.log.append(("delete", kind, name))
        self._reconcile()

    # -- pods --
    def _reconcile(self):
        wanted = {name for (kind, name), obj in self.objects.items() if kind == "stateful_set" and obj.spec.replicas}
        for name in set(self._pod_since) - wanted:
            del self._pod_since[name]
            self._pod_until[name] = self.clock.now + self.shutdown_seconds
        for name in wanted - set(self._pod_since):
            self._pod_since[name] = self.clock.now

    def env(self, name) -> dict:
        data = self.objects[("secret", name)].data
        return {k: base64.b64decode(v).decode() for k, v in data.items()}

    def _pod(self, pod_name):
        name = pod_name.removesuffix("-0")
        missing = api_error(404, f'pods "{pod_name}" not found')
        metadata = k8s.V1ObjectMeta(name=pod_name, uid="uid-1")
        if self._pod_until.get(name, 0) > self.clock.now:
            metadata.deletion_timestamp = datetime.datetime.now(datetime.timezone.utc)
            return k8s.V1Pod(metadata=metadata, status=running())
        if name not in self._pod_since:
            raise missing
        status = self.behave(self.env(name), self.clock.now - self._pod_since[name])
        if status is None:
            raise missing
        return k8s.V1Pod(metadata=metadata, status=status)
