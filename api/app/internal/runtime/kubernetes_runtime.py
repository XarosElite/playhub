"""
Game servers as Kubernetes pods. The worker creates one StatefulSet and Service
per server, both named gs-<server id>, in KUBE_NAMESPACE; stopping a server
scales it to 0. This module only reads them, plus logs and exec.

Permissions used, all in KUBE_NAMESPACE: get/list pods, list statefulsets,
get pods/log, get+create pods/exec, and list pods.metrics.k8s.io.
"""
import json
import logging
import re
import select
import socket
import ssl
import textwrap
import threading
import time
from typing import Optional

import urllib3
from kubernetes import client, config
from kubernetes.client.exceptions import ApiException
from kubernetes.config.config_exception import ConfigException
from kubernetes.stream import stream
from websocket import ABNF, WebSocketTimeoutException

from app.internal.config import parse_quantity
from app.internal.runtime.base import (
    GameRuntime,
    Inspection,
    LogStream,
    RuntimeUnavailable,
    ServerRef,
    Stats,
    Status,
    TerminalSession,
)
from app.internal.runtime.settings import kube_namespace

CONTAINER = "game"
SELECTOR = "app.kubernetes.io/managed-by=playhub,app.kubernetes.io/name=playhub-game"
# (connect, read) seconds, so an unresponsive API server can't hang the monitor.
REQUEST_TIMEOUT = (5, 15)
# How long a log may stay quiet. The client requires some limit.
LOG_IDLE_SECONDS = 7 * 24 * 3600
SHELL = "/bin/sh"

# Reasons a container is waiting that need someone to fix something.
_IMAGE_ERRORS = {"ImagePullBackOff", "InvalidImageName", "ErrImageNeverPull", "ImageInspectError"}
_CONTAINER_ERRORS = {"CreateContainerConfigError", "CreateContainerError", "RunContainerError"}

# Channels of the exec protocol: the first byte of each websocket message.
_STDIN, _STDOUT, _STDERR, _ERROR = 0, 1, 2, 3


def object_name(server_id: int) -> str:
    return f"gs-{server_id}"


def pod_name(server_id: int) -> str:
    return f"{object_name(server_id)}-0"


def _error_message(e: Exception) -> str:
    """ApiException prints its headers and raw body; keep the part a person can use."""
    if isinstance(e, ApiException):
        try:
            message = json.loads(e.body)["message"]
        except (TypeError, ValueError, KeyError):
            # Failed exec handshakes only have a reason, with the response appended to it.
            message = str(e.reason).split(" -+-+- ")[0]
        return f"Kubernetes API error: {message}"
    if isinstance(e, urllib3.exceptions.HTTPError):
        return f"Can't reach the Kubernetes API: {e}"
    return str(e) or type(e).__name__


# ---------------------------------------------------------------------------
# Status
# ---------------------------------------------------------------------------
def _game_container(statuses):
    return next((c for c in statuses or [] if c.name == CONTAINER), None)


def _memory_limit_mb(pod) -> Optional[float]:
    container = _game_container(pod.spec.containers)
    limits = (container.resources and container.resources.limits) or {} if container else {}
    return round(float(parse_quantity(limits["memory"])) / 2**20, 1) if "memory" in limits else None


def _crash_message(pod, terminated, looping: bool) -> str:
    if terminated is not None and terminated.reason == "OOMKilled":
        limit = _memory_limit_mb(pod)
        limit = f" (its limit is {limit:.0f} MB)" if limit else ""
        return f"Keeps running out of memory{limit}" if looping else f"Ran out of memory{limit}. Restarting it"
    code = f" (exit code {terminated.exit_code})" if terminated is not None else ""
    return f"Keeps crashing{code}. Retrying automatically" if looping else f"Stopped unexpectedly{code}. Restarting it"


def _inspect_waiting(pod, container) -> Inspection:
    waiting = container.state.waiting
    detail = f": {textwrap.shorten(waiting.message, 300)}" if waiting.message else ""
    if waiting.reason == "CrashLoopBackOff":
        last = container.last_state and container.last_state.terminated
        return Inspection(Status.EXITED, exit_code=last.exit_code if last else None, restarts=True,
                          message=_crash_message(pod, last, looping=True))
    if waiting.reason in _IMAGE_ERRORS:
        return Inspection(Status.FAILED, event="failed", message=f"Couldn't download the game's image{detail}")
    if waiting.reason in _CONTAINER_ERRORS:
        return Inspection(Status.FAILED, event="failed", message=f"Couldn't start the container{detail}")
    # ContainerCreating, PodInitializing, or a first failed download that is about to be retried.
    return Inspection(Status.PENDING, message=f"Waiting for its container to start ({waiting.reason}{detail})")


def inspect_pod(replicas: int, pod) -> Inspection:
    """
    A server's status from its StatefulSet's desired replicas and its pod. The
    pod's phase alone isn't enough: it is "Running" for a pod in a crash loop.
    """
    if replicas == 0:
        # Wins over the pod, which can take a while to save and shut down.
        return Inspection(Status.EXITED, event="stopped", message="Stopped outside PlayHub")
    if pod is None or pod.metadata.deletion_timestamp:
        return Inspection(Status.PENDING, message="Its pod is being replaced")

    if pod.status.phase in ("Failed", "Succeeded"):
        # E.g. evicted from a full node. The StatefulSet replaces the pod.
        reason = pod.status.message or pod.status.reason or f"its pod {pod.status.phase.lower()}"
        return Inspection(Status.PENDING, message=f"Its pod is being replaced: {reason}")

    container = _game_container(pod.status.container_statuses)
    if container is None or container.state is None:
        for condition in pod.status.conditions or []:
            if condition.type == "PodScheduled" and condition.status == "False":
                return Inspection(Status.PENDING, message=f"No node can run it: {condition.message or condition.reason}")
        return Inspection(Status.PENDING, message="Waiting for its pod to start")

    if container.state.running:
        started_at = container.state.running.started_at
        return Inspection(Status.RUNNING, started_at=started_at.isoformat() if started_at else None, handle=pod)
    if container.state.terminated:
        terminated = container.state.terminated
        return Inspection(Status.EXITED, exit_code=terminated.exit_code, restarts=True,
                          message=_crash_message(pod, terminated, looping=False))
    if container.state.waiting:
        return _inspect_waiting(pod, container)
    return Inspection(Status.PENDING, message="Waiting for its container to start")


# ---------------------------------------------------------------------------
# Streams
# ---------------------------------------------------------------------------
class KubernetesLogStream(LogStream):
    def __init__(self, response):
        self._response = response

    def __iter__(self):
        return self._response.stream(4096, decode_content=False)

    def close(self):
        # shutdown() wakes the thread blocked reading; close() alone would wait for it.
        try:
            self._response.shutdown()
        except (OSError, RuntimeError, ValueError):
            pass  # already ended
        self._response.close()


class KubernetesTerminal(TerminalSession):
    """
    Speaks the exec protocol on the websocket opened by the Kubernetes client,
    whose own WSClient can't be woken from a blocking read.
    """
    POLL_MS = 500
    IO_TIMEOUT_SECONDS = 10
    INTERRUPT_SECONDS = 0.3

    def __init__(self, ws):
        self._ws = ws
        self._ws.settimeout(self.IO_TIMEOUT_SECONDS)
        # One thread receives while others send. A TLS connection can't do both at once.
        self._lock = threading.Lock()
        self._closed = threading.Event()
        self._had_output = False

    def _wait_readable(self) -> None:
        """Waits without holding the lock, so typing isn't blocked while the shell is quiet."""
        poll = select.poll()
        poll.register(self._ws.sock, select.POLLIN)
        while not self._closed.is_set():
            # Decrypted data already in the TLS buffer is invisible to poll().
            if isinstance(self._ws.sock, ssl.SSLSocket) and self._ws.sock.pending():
                return
            if poll.poll(self.POLL_MS):
                return

    def recv(self) -> bytes:
        while not self._closed.is_set():
            try:
                self._wait_readable()
                with self._lock:
                    opcode, data = self._ws.recv_data()
            except WebSocketTimeoutException:
                continue  # part of a message; the rest is still to come
            except Exception:
                return b""
            if opcode == ABNF.OPCODE_CLOSE:
                return b""
            channel, payload = data[:1], data[1:]
            if channel in (bytes([_STDOUT]), bytes([_STDERR])) and payload:
                self._had_output = True
                return payload
            if channel == bytes([_ERROR]):
                return self._exit_message(payload)
        return b""

    def _exit_message(self, payload: bytes) -> bytes:
        """The command ended. If it never got going (e.g. the image has no shell), say why."""
        self._closed.set()
        try:
            status = json.loads(payload)
        except ValueError:
            return b""
        if status.get("status") == "Failure" and not self._had_output:
            return f"\033[31m{status.get('message', 'Could not start a shell')}\033[0m".encode()
        return b""

    def send(self, data: bytes) -> None:
        with self._lock:
            self._ws.send(bytes([_STDIN]) + data, opcode=ABNF.OPCODE_BINARY)

    def close(self) -> None:
        already_over = self._closed.is_set()
        self._closed.set()
        try:
            if not already_over:
                # Dropping the connection doesn't end the shell, so interrupt
                # what is running (Ctrl-C) and leave (Ctrl-D). Not at once: an
                # interrupt makes the terminal discard the input behind it.
                self.send(b"\x03")
                time.sleep(self.INTERRUPT_SECONDS)
                self.send(b"\x04")
        except Exception:
            pass
        for end in (lambda: self._ws.sock.shutdown(socket.SHUT_RDWR), self._ws.shutdown):
            try:
                end()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Runtime
# ---------------------------------------------------------------------------
class KubernetesRuntime(GameRuntime):
    name = "kubernetes"

    def __init__(self):
        self.namespace = kube_namespace()
        self._configuration = None
        self._api_client = None
        self._lock = threading.Lock()
        self._metrics_available = True

    def _load_configuration(self) -> client.Configuration:
        """The pod's service account, or a kubeconfig outside a cluster."""
        if self._configuration is None:
            configuration = client.Configuration()
            try:
                config.load_incluster_config(client_configuration=configuration)
            except ConfigException:
                try:
                    config.load_kube_config(client_configuration=configuration)
                except (ConfigException, OSError) as e:
                    raise RuntimeUnavailable(f"No Kubernetes credentials found: {e}") from e
            self._configuration = configuration
        return self._configuration

    def _shared_client(self) -> client.ApiClient:
        """Lazily created so the API can start without the cluster."""
        with self._lock:
            if self._api_client is None:
                self._api_client = client.ApiClient(self._load_configuration())
            return self._api_client

    def _exec_client(self) -> client.ApiClient:
        """stream() swaps out its client's request function, so exec never uses the shared one."""
        with self._lock:
            return client.ApiClient(self._load_configuration())

    def _call(self, method, *args, **kwargs):
        try:
            return method(*args, _request_timeout=REQUEST_TIMEOUT, **kwargs)
        except (ApiException, urllib3.exceptions.HTTPError) as e:
            raise RuntimeUnavailable(_error_message(e)) from e

    def inspect(self, servers):
        if not servers:
            return {}
        # One list of each, however many servers there are.
        api_client = self._shared_client()
        stateful_sets = {
            item.metadata.name: item
            for item in self._call(client.AppsV1Api(api_client).list_namespaced_stateful_set,
                                   self.namespace, label_selector=SELECTOR).items
        }
        pods = {
            item.metadata.name: item
            for item in self._call(client.CoreV1Api(api_client).list_namespaced_pod,
                                   self.namespace, label_selector=SELECTOR).items
        }
        found = {}
        for server in servers:
            stateful_set = stateful_sets.get(object_name(server.id))
            if stateful_set is None or stateful_set.metadata.deletion_timestamp:
                found[server.id] = Inspection(Status.MISSING, message="The server no longer exists in Kubernetes")
            else:
                replicas = stateful_set.spec.replicas
                found[server.id] = inspect_pod(1 if replicas is None else replicas, pods.get(pod_name(server.id)))
        return found

    def stats(self, running):
        """
        Memory comes from the metrics API, if the cluster has one. CPU stays
        unknown: it is shown as a share of the host, and reading a node's size
        needs cluster-wide permissions this app doesn't ask for.
        """
        if not running:
            return {}
        used = self._memory_used_mb()
        return {
            server.id: Stats(mem_used_mb=used.get(pod_name(server.id)), mem_limit_mb=_memory_limit_mb(found.handle))
            for server, found in running
        }

    def _memory_used_mb(self) -> dict[str, float]:
        """Memory in use by pod name."""
        try:
            metrics = self._call(client.CustomObjectsApi(self._shared_client()).list_namespaced_custom_object,
                                 "metrics.k8s.io", "v1beta1", self.namespace, "pods", label_selector=SELECTOR)
            used = {
                item["metadata"]["name"]: round(float(parse_quantity(container["usage"]["memory"])) / 2**20, 1)
                for item in metrics["items"] for container in item["containers"] if container["name"] == CONTAINER
            }
        except (RuntimeUnavailable, KeyError, ValueError) as e:
            if self._metrics_available:
                logging.warning(f"Memory use is unavailable (is metrics-server installed?): {e}")
            self._metrics_available = False
            return {}
        self._metrics_available = True
        return used

    def ping_address(self, server):
        return f"{object_name(server.id)}.{self.namespace}.svc", server.port

    def logs(self, server, tail):
        core = client.CoreV1Api(self._shared_client())
        try:
            response = core.read_namespaced_pod_log(
                pod_name(server.id), self.namespace, container=CONTAINER, follow=True, tail_lines=tail,
                _preload_content=False, _request_timeout=(REQUEST_TIMEOUT[0], LOG_IDLE_SECONDS),
            )
        except ApiException as e:
            if e.status == 404:
                raise RuntimeUnavailable("the server isn't running") from e
            raise RuntimeUnavailable(_error_message(e)) from e
        except urllib3.exceptions.HTTPError as e:
            raise RuntimeUnavailable(_error_message(e)) from e
        return KubernetesLogStream(response)

    def terminal(self, server):
        core = client.CoreV1Api(self._shared_client())
        try:
            pod = core.read_namespaced_pod(pod_name(server.id), self.namespace, _request_timeout=REQUEST_TIMEOUT)
            if inspect_pod(1, pod).status != Status.RUNNING:
                raise RuntimeUnavailable("The server isn't running")
            ws = stream(
                client.CoreV1Api(self._exec_client()).connect_get_namespaced_pod_exec,
                pod_name(server.id), self.namespace, container=CONTAINER, command=[SHELL],
                stdin=True, stdout=True, stderr=False, tty=True, _preload_content=False,
            )
        except ApiException as e:
            if e.status == 404:
                raise RuntimeUnavailable("The server isn't running") from e
            raise RuntimeUnavailable(f"Error starting terminal: {_error_message(e)}") from e
        except urllib3.exceptions.HTTPError as e:
            raise RuntimeUnavailable(_error_message(e)) from e
        return KubernetesTerminal(ws.sock)
