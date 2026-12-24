"""
Starts one game for real, the way PlayHub would, and checks that players could
reach it. Run it with ./try-game.sh, which has the options.

Uses the API's own catalog and validation and the worker's Docker backend, so
what works here works in PlayHub. Everything it makes is named playhub-try-*
and removed afterwards.
"""
import argparse
import re
import sys
import time

import docker

sys.path[:0] = ["/repo/api", "/repo/docker-executer"]
from app.internal import a2s, mcping  # noqa: E402
from app.internal.config import GAMES, parse_quantity, server_spec, status_port_offset, validate_environment  # noqa: E402
from tasks.docker_backend import DockerBackend, volume_name  # noqa: E402
from tasks.runtime import protocols  # noqa: E402


def listening(container) -> set[tuple[str, int]]:
    """The (protocol, port) pairs something in the container listens on."""
    found = set()
    for protocol in ("tcp", "udp"):
        for suffix in ("", "6"):
            _, output = container.exec_run(["cat", f"/proc/net/{protocol}{suffix}"], user="root")
            for line in output.decode(errors="replace").splitlines()[1:]:
                columns = line.split()
                # State 0A: listening (tcp). 07: unconnected, which is how udp servers look.
                if len(columns) > 3 and columns[3] in ("0A", "07"):
                    found.add((protocol, int(columns[1].rsplit(":", 1)[1], 16)))
    return found


def status(game, spec, host):
    if game["status_query"] == "none":
        return "no status query"
    query = mcping.ping if game["status_query"] == "minecraft" else a2s.query
    try:
        return query(host, spec["port"] + status_port_offset(game))
    except Exception as e:
        return e


def wait_until_ready(container, game, spec, args) -> bool:
    wanted = {(protocol, entry["internal_port"]) for entry in [spec, *spec["ports"]] for protocol in protocols(entry)
              if (entry.get("name") or "game") not in args.unchecked}
    wanted = {(protocol, port) for protocol, port in wanted if protocol not in args.on_demand}
    started = time.monotonic()
    seen, missing, answer = 0, wanted, None
    while time.monotonic() - started < args.timeout:
        container.reload()
        log = container.logs().decode(errors="replace")
        if args.follow and len(log) > seen:
            print(log[seen:], end="", flush=True)
            seen = len(log)
        if container.status != "running":
            print(f"\n--- FAILED: it stopped (exit code {container.attrs['State']['ExitCode']}, "
                  f"out of memory: {container.attrs['State']['OOMKilled']})")
            return False
        try:
            missing = wanted - listening(container)
        except docker.errors.APIError:
            continue  # it stopped just now, which the next round reports
        answer = "status not checked" if args.no_status else status(game, spec, args.host)
        if not missing and not isinstance(answer, Exception) and (not args.ready or re.search(args.ready, log)):
            print(f"\n--- READY after {time.monotonic() - started:.0f}s. Listens on {sorted(wanted)}. Status: {answer}")
            return True
        time.sleep(3)
    print(f"\n--- FAILED: not ready in {args.timeout}s. Not listening on: {sorted(missing) or 'nothing missing'}. "
          f"It does listen on: {sorted(listening(container))}. Status: {answer!r}")
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("game")
    parser.add_argument("--set", action="append", default=[], metavar="FIELD=VALUE", help="a setting, as in the form")
    parser.add_argument("--port", type=int, default=21000, help="first public port")
    parser.add_argument("--timeout", type=int, default=900, help="seconds until it must be ready")
    parser.add_argument("--ready", help="regex its log must also match")
    parser.add_argument("--on-demand", action="append", default=[], choices=["tcp", "udp"],
                        help="don't check these ports: the game only opens them when a player joins")
    parser.add_argument("--unchecked", action="append", default=[], metavar="PORT",
                        help="don't check this one of `ports`: the game reserves it without using it")
    parser.add_argument("--no-status", action="store_true",
                        help="don't wait for an answer to the status query: it's expected to be silent with these settings")
    parser.add_argument("--exec", action="append", default=[], help="command to run in it once ready, e.g. to show its config")
    parser.add_argument("--restart", action="store_true", help="also check that it comes back after stopping it")
    parser.add_argument("--follow", action="store_true", help="print the whole log")
    parser.add_argument("--dry-run", action="store_true", help="only print what would be run")
    parser.add_argument("--memory", help="memory limit, instead of the game's own")
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()

    game = GAMES[args.game]
    settings, container_env = validate_environment(game, dict(s.split("=", 1) for s in args.set))
    spec = server_spec(game, container_env, args.port)
    shown = {k: v for k, v in spec["env"].items() if not k.startswith("PLAYHUB_")}
    print(f"image {spec['image']}\nenv {shown}\nport {spec['port']} -> {spec['internal_port']}/{spec['protocol']}\n"
          f"further ports {spec['ports']}\ndata {spec['data_path']}\nresources {spec['resources']}")
    if args.dry_run:
        return 0

    name = f"playhub-try-{args.game}"
    client = docker.from_env(timeout=600)
    backend = DockerBackend(client)
    limit = int(parse_quantity(args.memory or game["resources"].get("memory_limit", "4Gi")))
    # Give it the memory it would have on Kubernetes, and let it be the first to go if this machine runs out. (`client.containers` is a new object each time.)
    collection = client.containers
    run = collection.run
    collection.run = lambda **kwargs: run(mem_limit=limit, memswap_limit=limit, oom_score_adj=1000, **kwargs)
    type(client).containers = property(lambda self: collection)
    ok = False
    container = None
    try:
        backend.delete(0, name)
        backend.create(0, name, spec)
        container = collection.get(name)
        ok = wait_until_ready(container, game, spec, args)
        for command in args.exec if ok else []:
            _, output = container.exec_run(["/bin/sh", "-c", command], user="root")
            print(f"\n$ {command}\n{output.decode(errors='replace')}")
        if ok:
            memory = container.stats(stream=False)["memory_stats"]
            used = memory.get("usage", 0) - memory.get("stats", {}).get("inactive_file", 0)  # without the file cache
            own = memory.get("stats", {}).get("anon", 0)  # what the processes themselves hold; files in use are extra
            _, size = container.exec_run(["du", "-sh", spec["data_path"] or "/tmp"], user="root")
            print(f"--- Memory now {used / 2**20:.0f} MB of {limit / 2**20:.0f} MB (the game itself {own / 2**20:.0f} MB). Data: {size.decode(errors='replace').split()[0]}")
        if ok and args.restart:
            started = time.monotonic()
            backend.stop(0, name)
            print(f"--- Stopped in {time.monotonic() - started:.0f}s")
            backend.start(0, name)
            time.sleep(5)
            ok = wait_until_ready(container, game, spec, args)
    finally:
        if container is not None and not ok and not args.follow:
            print("--- Last lines of its log:\n" + container.logs(tail=60).decode(errors="replace"))
        backend.delete(0, name)
        print(f"--- Removed {name} and {volume_name(name)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
