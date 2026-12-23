"""
A small Kubernetes API server on localhost, so the real client library is used:
lists, pod logs and metrics over HTTP, and pod exec over a websocket.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from kubernetes import client
from websockets.exceptions import ConnectionClosed
from websockets.sync.server import serve

NAMESPACE = "playhub-games"
STARTED = "2026-11-01T10:00:00Z"


# ---------------------------------------------------------------------------
# Objects, as the API returns them
# ---------------------------------------------------------------------------
def running():
    return {"state": {"running": {"startedAt": STARTED}}}


def terminated(exit_code=1, reason="Error"):
    return {"state": {"terminated": {"exitCode": exit_code, "reason": reason}}}


def waiting(reason, message=None, last=None):
    return {"state": {"waiting": {"reason": reason, "message": message}},
            "lastState": last["state"] if last else {}}


def make_pod(server_id, container=None, phase="Running", deleting=False, memory_limit="3Gi", **status):
    """A game server's pod. ``container`` is one of the states above, or None if it has no status yet."""
    base = {"image": "i", "imageID": "", "ready": True, "restartCount": 0}
    if container:
        status["containerStatuses"] = [{"name": "sidecar", **base, **running()}, {"name": "game", **base, **container}]
    resources = {"limits": {"memory": memory_limit}} if memory_limit else {}
    return {
        "metadata": {"name": f"gs-{server_id}-0", **({"deletionTimestamp": STARTED} if deleting else {})},
        "spec": {"containers": [{"name": "sidecar"}, {"name": "game", "resources": resources}]},
        "status": {"phase": phase, **status},
    }


# ---------------------------------------------------------------------------
# Server
# ---------------------------------------------------------------------------
class FakeKubernetes:
    def __init__(self):
        self.stateful_sets: dict[str, int] = {}  # name -> replicas
        self.pods: dict[str, dict] = {}
        self.metrics: dict[str, str] | None = {}  # pod name -> memory; None: no metrics-server
        self.error: tuple[int, str] | None = None  # answer everything with this status and message
        self.log_chunks: list[bytes] = []
        self.log_follow = False  # keep the log stream open until the client leaves
        self.log_client_left = threading.Event()
        self.requests: list[tuple[str, dict]] = []

        self.exec_requests: list[tuple[str, dict]] = []
        self.exec_received: list[bytes] = []
        self.exec_failure: str | None = None  # why the command can't be run
        self.exec_ended = threading.Event()

        self._http = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self._exec = serve(self._serve_exec, "127.0.0.1", 0)
        threading.Thread(target=self._http.serve_forever, args=(0.01,), daemon=True).start()
        threading.Thread(target=self._exec.serve_forever, daemon=True).start()

    def add_server(self, server_id, container=running(), replicas=1, pod=True, **pod_options):
        self.stateful_sets[f"gs-{server_id}"] = replicas
        if pod:
            self.pods[f"gs-{server_id}-0"] = make_pod(server_id, container, **pod_options)

    def paths(self):
        return [path for path, _ in self.requests]

    def configuration(self, use_for="http"):
        server = self._http.socket if use_for == "http" else self._exec.socket
        configuration = client.Configuration()
        configuration.host = "http://127.0.0.1:%d" % server.getsockname()[1]
        configuration.retries = False
        return configuration

    def close(self):
        self._http.shutdown()
        self._http.server_close()
        self._exec.shutdown()

    def _handler(fake):
        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def do_GET(self):
                url = urlparse(self.path)
                query = {key: values[0] for key, values in parse_qs(url.query).items()}
                fake.requests.append((url.path, query))
                core = f"/api/v1/namespaces/{NAMESPACE}/pods"
                if fake.error:
                    self.fail(*fake.error)
                elif url.path == f"/apis/apps/v1/namespaces/{NAMESPACE}/statefulsets":
                    self.reply({"items": [
                        {"metadata": {"name": name},
                         "spec": {"replicas": replicas, "selector": {}, "serviceName": name, "template": {}}}
                        for name, replicas in fake.stateful_sets.items()
                    ]})
                elif url.path == core:
                    self.reply({"items": list(fake.pods.values())})
                elif url.path == f"/apis/metrics.k8s.io/v1beta1/namespaces/{NAMESPACE}/pods" and fake.metrics is not None:
                    self.reply({"items": [
                        {"metadata": {"name": name}, "containers": [
                            {"name": "sidecar", "usage": {"cpu": "1m", "memory": "5Mi"}},
                            {"name": "game", "usage": {"cpu": "250m", "memory": memory}},
                        ]} for name, memory in fake.metrics.items()
                    ]})
                elif url.path.removeprefix(core + "/") in fake.pods:
                    self.reply(fake.pods[url.path.removeprefix(core + "/")])
                elif url.path.endswith("/log") and url.path.split("/")[-2] in fake.pods:
                    self.stream_logs()
                else:
                    self.fail(404, f'"{url.path}" not found')

            def reply(self, body, status=200):
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def fail(self, status, message):
                self.reply({"kind": "Status", "status": "Failure", "message": message, "code": status}, status)

            def stream_logs(self):
                self.send_response(200)
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                for chunk in fake.log_chunks:
                    self.wfile.write(b"%x\r\n%s\r\n" % (len(chunk), chunk))
                if fake.log_follow:
                    self.close_connection = True
                    self.connection.settimeout(10)
                    try:
                        self.connection.recv(1)  # returns when the client disconnects
                    except OSError:
                        pass
                    fake.log_client_left.set()
                    return
                self.wfile.write(b"0\r\n\r\n")

        return Handler

    def _serve_exec(self, ws):
        """A shell that echoes its input prefixed with "echo:" until it gets Ctrl-D or "exit"."""
        url = urlparse(ws.request.path)
        self.exec_requests.append((url.path, parse_qs(url.query)))
        try:
            if self.exec_failure:
                ws.send(b"\x03" + json.dumps({"status": "Failure", "message": self.exec_failure}).encode())
                return
            ws.send(b"\x01")  # the API server opens each channel with an empty message
            ws.send(b"\x01/ # ")
            for message in ws:
                assert message[:1] == b"\x00"
                self.exec_received.append(message[1:])
                if message.endswith((b"\x04", b"exit\n")):
                    ws.send(b"\x03" + json.dumps({"status": "Success"}).encode())
                    return
                ws.send(b"\x01echo:" + message[1:])
        except ConnectionClosed:
            pass
        finally:
            self.exec_ended.set()
