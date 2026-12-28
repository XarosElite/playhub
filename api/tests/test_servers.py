"""The /servers REST API: listing, creating, actions, deleting, settings and activity."""
import datetime
import threading
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

import app.depenencies as deps
import app.internal.live as live
import app.routers.servers as servers_router
from app.internal.config import GAMES
from app.models.servers import Server, ServerEvent, ServerPort


def events(db, name=None):
    query = db.query(ServerEvent).order_by(ServerEvent.id)
    if name:
        query = query.join(Server, Server.id == ServerEvent.server_id).filter(Server.name == name)
    return [(e.action, e.actor_uid, e.detail) for e in query]


# ---------------------------------------------------------------------------
# Listing
# ---------------------------------------------------------------------------
class TestList:
    def test_empty(self, client, alice):
        assert client.get("/servers/", headers=alice.headers).json() == {"msg": []}

    def test_shows_the_port_players_join_on(self, client, alice, create_server, monkeypatch):
        monkeypatch.setitem(GAMES, "minecraft", {
            **GAMES["minecraft"], "join_port": "game",
            "ports": [{"name": "game", "port": 25566, "protocol": "udp", "env": None}]})
        client.get("/auth/me", headers=alice.headers)
        create_server(alice, "mc1")
        [server] = client.get("/servers/", headers=alice.headers).json()["msg"]
        assert (server["Ports"], server["Protocol"]) == ({"primary_port": 10001}, "udp")

    def test_shows_the_servers_own_port_if_it_has_no_join_port(self, client, alice, create_server, monkeypatch):
        create_server(alice, "mc1")
        monkeypatch.setitem(GAMES, "minecraft", {
            **GAMES["minecraft"], "join_port": "game",
            "ports": [{"name": "game", "port": 25566, "protocol": "udp", "env": None}]})
        [server] = client.get("/servers/", headers=alice.headers).json()["msg"]
        assert (server["Ports"], server["Protocol"]) == ({"primary_port": 10000}, "tcp")

    def test_serialisation(self, client, alice, create_server):
        client.get("/auth/me", headers=alice.headers)
        create_server(alice, "mc1")
        [server] = client.get("/servers/", headers=alice.headers).json()["msg"]
        created = server.pop("Created")
        assert datetime.datetime.fromisoformat(created)
        assert server == {
            "GameType": "minecraft",
            "GameName": "Minecraft: Java Edition",
            "ID": "mc1",  # no container yet: the name stands in
            "Image": "itzg/minecraft-server",
            "Name": "mc1",
            "State": "starting",
            "StatusMessage": None,
            "Ports": {"primary_port": 10000},
            "Protocol": "tcp",
            "SupportsPlayers": True,
            "Live": None,
            "IsOwner": True,
            "Owner": {"uid": alice.uid, "name": "Alice", "email": "alice@example.com", "picture": None},
            "SharedWith": [],
        }

    def test_id_becomes_the_container_id_once_it_exists(self, client, alice, running_server):
        [server] = client.get("/servers/", headers=alice.headers).json()["msg"]
        assert server["ID"] == "cid-mc1"

    def test_palworld_reports_udp_and_no_player_counts(self, client, alice, create_server):
        create_server(alice, "pal1", game_type="palworld")
        [server] = client.get("/servers/", headers=alice.headers).json()["msg"]
        assert (server["Protocol"], server["SupportsPlayers"]) == ("udp", False)

    def test_only_your_own_servers(self, client, alice, bob, create_server):
        create_server(alice, "alices")
        create_server(bob, "bobs")
        assert [s["Name"] for s in client.get("/servers/", headers=alice.headers).json()["msg"]] == ["alices"]
        assert [s["Name"] for s in client.get("/servers/", headers=bob.headers).json()["msg"]] == ["bobs"]

    def test_ordered_by_creation(self, client, alice, create_server):
        for name in ("zeta", "alpha", "mid"):
            create_server(alice, name)
        assert [s["Name"] for s in client.get("/servers/", headers=alice.headers).json()["msg"]] == ["zeta", "alpha", "mid"]

    def test_deleted_servers_are_hidden(self, client, alice, create_server):
        create_server(alice, "keep")
        create_server(alice, "gone")
        client.delete("/servers/gone", headers=alice.headers)
        assert [s["Name"] for s in client.get("/servers/", headers=alice.headers).json()["msg"]] == ["keep"]

    def test_owner_profile_unknown_until_they_sign_in(self, client, alice, bob, db, create_server):
        # A server whose owner isn't in the user directory (e.g. created before it existed).
        db.add(Server(name="legacy", game_type="minecraft", state="exited", port=10050, owner_id="uid-ghost"))
        db.commit()
        client.get("/auth/me", headers=bob.headers)
        from app.models.servers import ServerShare
        db.add(ServerShare(server_id=db.query(Server).filter_by(name="legacy").one().id, user_uid=bob.uid, granted_by="uid-ghost"))
        db.commit()
        [server] = client.get("/servers/", headers=bob.headers).json()["msg"]
        assert server["Owner"] == {"uid": "uid-ghost", "name": None, "email": None, "picture": None}
        assert server["IsOwner"] is False
        assert server["SharedWith"] is None

    def test_game_removed_from_catalog(self, client, alice, db):
        db.add(Server(name="old", game_type="no_such_game", state="exited", port=10070, owner_id=alice.uid))
        db.commit()
        [server] = client.get("/servers/", headers=alice.headers).json()["msg"]
        assert (server["Image"], server["Protocol"], server["SupportsPlayers"]) == ("unknown", "tcp", False)


    def test_live_stats_are_attached(self, client, alice, running_server, get_server_row):
        server_id = get_server_row("mc1").id
        with live._lock:
            live._live[server_id] = {"cpu_pct": 12.5, "players": {"online": 2, "max": 20, "version": "1.21"}}
            live._history[server_id] = [{"time": "t", "cpu_pct": 12.5, "mem_used_mb": 500}]
        [server] = client.get("/servers/", headers=alice.headers).json()["msg"]
        assert server["Live"] == {
            "cpu_pct": 12.5, "players": {"online": 2, "max": 20, "version": "1.21"},
            "history": [{"time": "t", "cpu_pct": 12.5, "mem_used_mb": 500}],
        }


class TestGet:
    def test_by_name_container_id_or_database_id(self, client, alice, running_server, get_server_row):
        db_id = get_server_row("mc1").id
        for key in ("mc1", "cid-mc1", str(db_id)):
            response = client.get(f"/servers/{key}", headers=alice.headers)
            assert response.status_code == 200, key
            assert response.json()["msg"]["Name"] == "mc1"

    def test_container_id_wins_over_a_lookalike_name(self, client, alice, db):
        for name, container_id, port in (("gs-7", None, 10001), ("mine", "gs-7", 10002)):
            db.add(Server(name=name, container_id=container_id, port=port, game_type="minecraft",
                          state="running", owner_id=alice.uid))
        db.commit()
        assert client.get("/servers/gs-7", headers=alice.headers).json()["msg"]["Name"] == "mine"

    def test_someone_elses_server_is_not_found(self, client, alice, bob, running_server):
        response = client.get("/servers/mc1", headers=bob.headers)
        assert response.status_code == 404
        assert response.json()["detail"] == "Server mc1 not found"

    def test_deleted_server_is_not_found(self, client, alice, create_server):
        create_server(alice, "mc1")
        client.delete("/servers/mc1", headers=alice.headers)
        assert client.get("/servers/mc1", headers=alice.headers).status_code == 404

    def test_unknown(self, client, alice):
        assert client.get("/servers/nope", headers=alice.headers).status_code == 404


class TestGames:
    def test_lists_the_public_catalog(self, client, alice):
        games = client.get("/servers/games", headers=alice.headers).json()["msg"]
        assert [g["game_type"] for g in games] == list(GAMES)
        pal = next(g for g in games if g["game_type"] == "palworld")
        assert pal["protocol"] == "udp"
        assert pal["common_fields"]["MAX_PLAYERS"]["default"] == 32
        assert "env" not in pal["common_fields"]["MAX_PLAYERS"]


# ---------------------------------------------------------------------------
# Creating
# ---------------------------------------------------------------------------
class TestCreate:
    def test_saves_the_server_then_queues_the_container(self, client, alice, queue, db, create_server, get_server_row):
        response = create_server(alice, "mc1", environment={"MAX_PLAYERS": 10, "MODE": "creative", "SEED": "42"})
        assert response.status_code == 201
        job = queue.last
        assert response.json() == {"msg": {"job_id": job.id}}
        assert job.func == "tasks.gamejobs.create_server"
        server_id, name, spec = job.args
        assert (server_id, name) == (get_server_row("mc1").id, "mc1")
        env = spec.pop("env")
        assert env.items() >= {
            "MAX_PLAYERS": "10", "EULA": "true", "MODE": "creative", "PVP": "true", "HARDCORE": "false",
            "ENABLE_COMMAND_BLOCK": "false", "SEED": "42", "PLAYHUB_SETUP": GAMES["minecraft"]["env"]["PLAYHUB_SETUP"],
        }.items()
        assert spec == {
            "game_type": "minecraft", "image": "itzg/minecraft-server", "port": 10000, "internal_port": 25565,
            "protocol": "tcp", "data_path": "/data", "ports": [], "command": GAMES["minecraft"]["command"],
            "resources": GAMES["minecraft"]["resources"],
        }
        assert job.meta == {"owner_id": alice.uid}
        assert job.job_timeout == 900

        server = db.query(Server).filter_by(name="mc1").one()
        assert (server.state, server.owner_id, server.port, server.container_id) == ("starting", alice.uid, 10000, "")
        assert server.config["MAX_PLAYERS"] == 10 and server.config["MODE"] == "creative"
        assert events(db) == [("created", alice.uid, None)]

    def test_palworld_maps_its_udp_port_and_env_names(self, client, alice, queue, create_server):
        create_server(alice, "pal1", game_type="palworld", environment={"MAX_PLAYERS": 16, "SERVER_NAME": "Pals"})
        spec = queue.last.args[2]
        env = spec["env"]
        assert (spec["internal_port"], spec["protocol"], spec["port"]) == (10000, "udp", 10000)
        assert env["PLAYERS"] == "16" and "MAX_PLAYERS" not in env
        assert env["SERVER_NAME"] == "Pals"
        assert (spec["image"], spec["data_path"]) == ("thijsvanloef/palworld-server-docker:latest", "/palworld")

    def test_ports_are_allocated_in_order(self, client, alice, bob, queue, create_server):
        create_server(alice, "aaa")
        create_server(bob, "bbb")
        create_server(alice, "ccc")
        assert [job.args[2]["port"] for job in queue.jobs.values()] == [10000, 10001, 10002]

    @pytest.fixture
    def three_ports(self, monkeypatch):
        """Palworld, if it also had a query and a beacon port."""
        monkeypatch.setitem(GAMES, "palworld", {**GAMES["palworld"], "ports": [
            {"name": "query", "port": 27015, "protocol": "udp", "env": "QUERY_PORT"},
            {"name": "beacon", "port": 15000, "protocol": "both", "env": None},
        ]})

    def test_a_game_with_several_ports_gets_them_in_a_row(self, client, alice, queue, create_server, db, three_ports):
        for name, game_type in (("aaa", "minecraft"), ("pal1", "palworld"), ("bbb", "minecraft")):
            create_server(alice, name, game_type=game_type)
        first, pal, last = [job.args[2] for job in queue.jobs.values()]
        assert (first["port"], pal["port"], last["port"]) == (10000, 10001, 10004)
        assert pal["ports"] == [
            {"name": "query", "port": 10002, "internal_port": 10002, "protocol": "udp"},
            {"name": "beacon", "port": 10003, "internal_port": 15000, "protocol": "both"},
        ]
        assert pal["env"]["QUERY_PORT"] == "10002"
        assert [p.port for p in db.query(ServerPort).order_by(ServerPort.port)] == [10000, 10001, 10002, 10003, 10004]

        client.delete("/servers/pal1", headers=alice.headers)
        assert [p.port for p in db.query(ServerPort).order_by(ServerPort.port)] == [10000, 10004]

    def test_a_gap_that_is_too_small_is_skipped(self, client, alice, queue, create_server, db, three_ports):
        db.add(Server(name="old", game_type="minecraft", state="running", port=10002, owner_id="u"))  # without ServerPorts
        db.commit()
        create_server(alice, "pal1", game_type="palworld")
        assert queue.last.args[2]["port"] == 10003

    def test_a_further_port_taken_by_a_simultaneous_request(self, client, alice, queue, create_server, db, monkeypatch, three_ports):
        real = servers_router.get_next_available_port

        def race(requested_port, db, count=1):
            port = real(requested_port=requested_port, db=db, count=count)
            if port == 10000:
                db.add(Server(name="rival", game_type="minecraft", state="starting", port=10002, owner_id="u",
                              ports=[ServerPort(port=10002)]))
                db.commit()
            return port

        monkeypatch.setattr(servers_router, "get_next_available_port", race)
        create_server(alice, "pal1", game_type="palworld")
        assert queue.last.args[2]["port"] == 10003

    def test_new_settings_keep_the_ports_a_server_has(self, client, alice, queue, create_server, set_state, monkeypatch, three_ports):
        def ports_after_a_change(players):
            set_state("pal1", "running")
            response = client.put("/servers/pal1/settings", headers=alice.headers, json={"environment": {"MAX_PLAYERS": players}})
            assert response.status_code == 200
            return [p["name"] for p in queue.last.args[2]["ports"]]

        create_server(alice, "pal1", game_type="palworld")
        assert ports_after_a_change(5) == ["query", "beacon"]
        # The game gets another port later, which this server never reserved.
        game = GAMES["palworld"]
        monkeypatch.setitem(GAMES, "palworld", {**game, "ports": [*game["ports"], {"name": "new", "port": 1, "protocol": "udp", "env": "NEW"}]})
        assert ports_after_a_change(6) == ["query", "beacon"]
        assert "NEW" not in queue.last.args[2]["env"]

    def test_ports_in_use_on_the_host_are_skipped(self, client, alice, queue, create_server, monkeypatch):
        monkeypatch.setattr(deps, "is_port_available_on_host", lambda port: port not in (10000, 10001))
        create_server(alice, "aaa")
        assert queue.last.args[2]["port"] == 10002

    def test_no_ports_left(self, client, alice, queue, create_server, monkeypatch, db):
        monkeypatch.setattr(deps, "is_port_available_on_host", lambda port: False)
        response = create_server(alice, "aaa", expect=507)
        assert response.json()["detail"] == "No available server ports in the range 10000-10250"
        assert queue.jobs == {}
        assert db.query(Server).count() == 0

    def test_port_taken_by_a_simultaneous_request(self, client, alice, queue, create_server, db, monkeypatch):
        """Another API replica commits a server with the same port just before this one does."""
        real = servers_router.get_next_available_port

        def race(requested_port, db, count=1):
            port = real(requested_port=requested_port, db=db)
            if port == 10000:
                db.add(Server(name="rival", game_type="minecraft", state="starting", port=port, owner_id="uid-rival"))
                db.commit()
            return port

        monkeypatch.setattr(servers_router, "get_next_available_port", race)
        create_server(alice, "mc1")
        assert queue.last.args[2]["port"] == 10001
        assert {(s.name, s.port) for s in db.query(Server)} == {("rival", 10000), ("mc1", 10001)}
        assert events(db, "mc1") == [("created", alice.uid, None)]

    def test_name_taken_by_a_simultaneous_request(self, client, alice, queue, create_server, db, monkeypatch):
        real = servers_router.get_next_available_port

        def race(requested_port, db, count=1):
            db.add(Server(name="mc1", game_type="minecraft", state="starting", port=10050, owner_id="uid-rival"))
            db.commit()
            return real(requested_port=requested_port, db=db)

        monkeypatch.setattr(servers_router, "get_next_available_port", race)
        response = create_server(alice, "mc1", expect=409)
        assert response.json()["detail"] == "The name 'mc1' is already taken"
        assert queue.jobs == {}

    def test_gives_up_if_every_port_is_snatched(self, client, alice, queue, create_server, db, monkeypatch):
        db.add(Server(name="rival", game_type="minecraft", state="running", port=10000, owner_id="uid-rival"))
        db.commit()
        monkeypatch.setattr(servers_router, "get_next_available_port", lambda requested_port, db, count=1: 10000)
        create_server(alice, "mc1", expect=503)
        assert queue.jobs == {}

    def test_simultaneous_requests_get_different_ports(self, is_postgres, SessionLocal, monkeypatch):
        if not is_postgres:
            pytest.skip("needs concurrent transactions")
        real = servers_router.get_next_available_port
        together = threading.Barrier(4)
        waited = threading.local()

        def pick_together(requested_port, db, count=1):
            port = real(requested_port=requested_port, db=db)
            if not getattr(waited, "done", False):
                waited.done = True
                together.wait(5)
            return port

        def add(number):
            payload = deps.CreateServerPayload(name=f"mc{number}", game_type="minecraft", settings={}, container_env={})
            with SessionLocal() as session:
                port = servers_router._add_server(session, SimpleNamespace(uid="u"), payload).port
                session.commit()
                return port

        monkeypatch.setattr(deps, "is_port_available_on_host", lambda port: True)
        monkeypatch.setattr(servers_router, "get_next_available_port", pick_together)
        with ThreadPoolExecutor(4) as pool:
            assert sorted(pool.map(add, range(4))) == [10000, 10001, 10002, 10003]

    @pytest.mark.parametrize("runtime, status", [("kubernetes", 422), ("docker", 201)])
    def test_names_like_kubernetes_ids_are_reserved(self, client, alice, create_server, monkeypatch, runtime, status):
        monkeypatch.setenv("GAME_RUNTIME", runtime)
        create_server(alice, "gs-1", expect=status)

    def test_name_is_trimmed(self, client, alice, queue, create_server):
        create_server(alice, "  spaced  ")
        assert queue.last.args[1] == "spaced"

    def test_duplicate_name(self, client, alice, bob, queue, create_server):
        create_server(alice, "mc1")
        response = create_server(bob, "mc1", expect=409)
        assert response.json()["detail"] == "The name 'mc1' is already taken"
        assert len(queue.jobs) == 1

    def test_name_of_a_deleted_server_can_be_reused(self, client, alice, queue, create_server, db):
        create_server(alice, "mc1")
        client.delete("/servers/mc1", headers=alice.headers)
        create_server(alice, "mc1")
        assert [s["Name"] for s in client.get("/servers/", headers=alice.headers).json()["msg"]] == ["mc1"]

    def test_port_of_a_deleted_server_can_be_reused(self, client, alice, queue, create_server):
        create_server(alice, "first")
        client.delete("/servers/first", headers=alice.headers)
        create_server(alice, "second")
        [server] = client.get("/servers/", headers=alice.headers).json()["msg"]
        assert server["Name"] == "second"
        assert server["Ports"]["primary_port"] == 10000

    def test_deleted_server_keeps_its_history(self, client, alice, create_server, db):
        create_server(alice, "mc1")
        client.delete("/servers/mc1", headers=alice.headers)
        create_server(alice, "mc1")
        deleted = db.query(Server).filter(Server.state == "deleted").one()
        assert [e.action for e in db.query(ServerEvent).filter_by(server_id=deleted.id)] == ["created", "deleted"]

    @pytest.mark.parametrize("name, message", [
        ("", "Server 'name' is required"),
        ("   ", "Server 'name' is required"),
        ("ab", "Must be between 3 and 36 characters"),
        ("a" * 37, "Must be between 3 and 36 characters"),
        ("-mc", "Cannot start or end with"),
        ("mc.", "Cannot start or end with"),
        ("my..server", "Cannot contain sequential symbols"),
        ("my server", "Can only contain letters, numbers"),
        ("../../etc", "Cannot start or end with"),
        ("mc/1", "Can only contain letters, numbers"),
        ("mc1;rm", "Can only contain letters, numbers"),
        ("sérver", "Can only contain letters, numbers"),
    ])
    def test_invalid_names(self, client, alice, queue, name, message):
        response = client.post("/servers/create", headers=alice.headers,
                               json={"name": name, "game_type": "minecraft", "environment": {}})
        assert response.status_code == 422
        assert message in response.json()["detail"]
        assert queue.jobs == {}

    @pytest.mark.parametrize("name", ["mc1", "My-Server_2.0", "a" * 36, "abc"])
    def test_valid_names(self, client, alice, create_server, name):
        create_server(alice, name)

    def test_name_must_be_a_string(self, client, alice):
        response = client.post("/servers/create", headers=alice.headers,
                               json={"name": 123, "game_type": "minecraft", "environment": {}})
        assert response.status_code == 422

    @pytest.mark.parametrize("game_type", [None, "no_such_game", 5, ""])
    def test_unsupported_game(self, client, alice, queue, game_type):
        response = client.post("/servers/create", headers=alice.headers,
                               json={"name": "mc1", "game_type": game_type, "environment": {}})
        assert response.status_code == 400
        assert "Unsupported or missing game_type" in response.json()["detail"]
        assert queue.jobs == {}

    def test_body_must_be_json(self, client, alice):
        response = client.post("/servers/create", headers={**alice.headers, "Content-Type": "application/json"},
                               content=b"not json")
        assert response.status_code == 400
        assert response.json()["detail"] == "Request body must be JSON"

    def test_body_must_be_an_object(self, client, alice):
        response = client.post("/servers/create", headers=alice.headers, json=["minecraft"])
        assert response.status_code == 400
        assert response.json()["detail"] == "Request body must be an object"

    def test_invalid_settings_are_reported_per_field(self, client, alice, queue, db):
        response = client.post("/servers/create", headers=alice.headers, json={
            "name": "mc1", "game_type": "minecraft",
            "environment": {"MAX_PLAYERS": 500, "MODE": "god", "NOT_A_FIELD": 1},
        })
        assert response.status_code == 422
        assert response.json()["detail"] == {"msg": "Invalid server settings", "fields": {
            "MAX_PLAYERS": "Must be at most 100",
            "MODE": "Must be one of: survival, creative, adventure, spectator",
            "NOT_A_FIELD": "Unknown setting",
        }}
        assert queue.jobs == {}
        assert db.query(Server).count() == 0

    def test_environment_may_be_omitted(self, client, alice, queue):
        response = client.post("/servers/create", headers=alice.headers, json={"name": "mc1", "game_type": "minecraft"})
        assert response.status_code == 201
        assert queue.last.args[2]["env"]["EULA"] == "true"


# ---------------------------------------------------------------------------
# Actions
# ---------------------------------------------------------------------------
class TestActions:
    @pytest.mark.parametrize("action, job, state, event", [
        (1, "tasks.gamejobs.start_server", "starting", "started"),
        (2, "tasks.gamejobs.stop_server", "stopping", "stopped"),
        (3, "tasks.gamejobs.restart_server", "restarting", "restarted"),
    ])
    def test_action_queues_a_job_and_shows_progress(self, client, alice, running_server, queue, db,
                                                     get_server_row, set_state, action, job, state, event):
        set_state("mc1", "running", status_message="Stopped unexpectedly (exit code 1)")
        response = client.post(f"/servers/{running_server}", headers=alice.headers, json={"Action": action})
        assert response.status_code == 200
        assert response.json() == {"msg": {"job_id": queue.last.id}}
        assert queue.last.func == job
        assert queue.last.args == (get_server_row("mc1").id, "mc1")
        assert queue.last.job_timeout == 900
        assert queue.last.meta == {"owner_id": alice.uid}
        row = get_server_row("mc1")
        assert (row.state, row.status_message) == (state, None)
        assert events(db)[-1] == (event, alice.uid, None)

    @pytest.mark.parametrize("busy", ["starting", "stopping", "restarting", "updating"])
    def test_busy_servers_reject_actions(self, client, alice, running_server, queue, set_state, busy):
        set_state("mc1", busy)
        jobs_before = len(queue.jobs)
        response = client.post("/servers/mc1", headers=alice.headers, json={"Action": 1})
        assert response.status_code == 409
        assert response.json()["detail"] == f"mc1 is busy ({busy}). Try again in a moment."
        assert len(queue.jobs) == jobs_before

    @pytest.mark.parametrize("settled", ["running", "exited", "failed"])
    def test_settled_servers_accept_actions(self, client, alice, running_server, set_state, settled):
        set_state("mc1", settled)
        assert client.post("/servers/mc1", headers=alice.headers, json={"Action": 1}).status_code == 200

    @pytest.mark.parametrize("body", [{"Action": 7}, {"Action": "start"}, {}, {"action": 1}])
    def test_invalid_action(self, client, alice, running_server, body):
        response = client.post("/servers/mc1", headers=alice.headers, json=body)
        assert response.status_code == 400
        assert response.json()["detail"].startswith("Invalid Action")

    def test_body_is_required(self, client, alice, running_server):
        assert client.post("/servers/mc1", headers=alice.headers).status_code == 422

    def test_stranger_cannot_act(self, client, bob, running_server, queue):
        jobs_before = len(queue.jobs)
        assert client.post("/servers/mc1", headers=bob.headers, json={"Action": 2}).status_code == 404
        assert len(queue.jobs) == jobs_before

    def test_shared_user_can_start_stop_and_restart(self, client, alice, bob, running_server, queue, set_state, db):
        client.get("/auth/me", headers=bob.headers)
        client.put("/servers/mc1/shares", headers=alice.headers, json={"user_ids": [bob.uid]})
        response = client.post("/servers/mc1", headers=bob.headers, json={"Action": 2})
        assert response.status_code == 200
        assert queue.last.meta == {"owner_id": bob.uid}  # bob polls his own job
        assert events(db)[-1] == ("stopped", bob.uid, None)

    def test_delete_action_is_owner_only(self, client, alice, bob, running_server, queue, get_server_row):
        client.get("/auth/me", headers=bob.headers)
        client.put("/servers/mc1/shares", headers=alice.headers, json={"user_ids": [bob.uid]})
        response = client.post("/servers/mc1", headers=bob.headers, json={"Action": 100})
        assert response.status_code == 403
        assert response.json()["detail"] == "Only the server's owner can delete it"
        assert get_server_row("mc1").state == "running"

        response = client.post("/servers/mc1", headers=alice.headers, json={"Action": 100})
        assert response.status_code == 200
        assert queue.last.func == "tasks.gamejobs.delete_server"


# ---------------------------------------------------------------------------
# Deleting
# ---------------------------------------------------------------------------
class TestDelete:
    def test_marks_deleted_and_queues_removal(self, client, alice, running_server, queue, db):
        response = client.delete(f"/servers/{running_server}", headers=alice.headers)
        assert response.status_code == 200
        assert response.json() == {"msg": {"job_id": queue.last.id}}
        assert queue.last.func == "tasks.gamejobs.delete_server"
        server = db.query(Server).filter(Server.state == "deleted").one()
        assert queue.last.args == (server.id, "mc1")  # the worker finds the container by its original name
        assert server.status_message is None
        assert events(db)[-1][:2] == ("deleted", alice.uid)

    def test_releases_the_name_and_port(self, client, alice, running_server, db):
        client.delete("/servers/mc1", headers=alice.headers)
        server = db.query(Server).filter(Server.state == "deleted").one()
        assert server.name != "mc1"
        assert server.port is None

    def test_can_delete_a_busy_server(self, client, alice, create_server, queue):
        # e.g. one stuck starting
        create_server(alice, "mc1")
        assert client.delete("/servers/mc1", headers=alice.headers).status_code == 200

    def test_shared_user_cannot_delete(self, client, alice, bob, running_server, get_server_row):
        client.get("/auth/me", headers=bob.headers)
        client.put("/servers/mc1/shares", headers=alice.headers, json={"user_ids": [bob.uid]})
        response = client.delete("/servers/mc1", headers=bob.headers)
        assert response.status_code == 403
        assert response.json()["detail"] == "Only the server's owner can delete it"
        assert get_server_row("mc1").state == "running"

    def test_stranger_cannot_delete(self, client, bob, running_server):
        assert client.delete("/servers/mc1", headers=bob.headers).status_code == 404

    def test_twice(self, client, alice, running_server):
        assert client.delete("/servers/mc1", headers=alice.headers).status_code == 200
        assert client.delete("/servers/mc1", headers=alice.headers).status_code == 404
        assert client.delete("/servers/cid-mc1", headers=alice.headers).status_code == 404

    def test_deleted_server_disappears_for_shared_users(self, client, alice, bob, running_server):
        client.get("/auth/me", headers=bob.headers)
        client.put("/servers/mc1/shares", headers=alice.headers, json={"user_ids": [bob.uid]})
        client.delete("/servers/mc1", headers=alice.headers)
        assert client.get("/servers/", headers=bob.headers).json()["msg"] == []


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
class TestSettings:
    def current(self, client, person, server="mc1"):
        return client.get(f"/servers/{server}/settings", headers=person.headers).json()["msg"]["environment"]

    def test_get(self, client, alice, running_server):
        response = client.get("/servers/mc1/settings", headers=alice.headers)
        assert response.status_code == 200
        body = response.json()["msg"]
        assert body["game_type"] == "minecraft"
        assert body["environment"]["MAX_PLAYERS"] == 20
        assert body["environment"]["EULA"] is True

    def test_get_for_a_server_without_saved_settings(self, client, alice, db):
        db.add(Server(name="legacy", game_type="minecraft", state="running", port=10010, owner_id=alice.uid, config=None))
        db.commit()
        assert self.current(client, alice, "legacy") == {}

    def test_change_recreates_the_container(self, client, alice, running_server, queue, db, get_server_row):
        env = {**self.current(client, alice), "MAX_PLAYERS": 40, "MODE": "creative"}
        response = client.put("/servers/mc1/settings", headers=alice.headers, json={"environment": env})
        assert response.status_code == 200
        assert response.json() == {"msg": {"job_id": queue.last.id, "changed": ["Game Mode", "Max Players"]}}

        job = queue.last
        assert job.func == "tasks.gamejobs.recreate_server"
        server_id, name, spec = job.args
        assert (server_id, name) == (get_server_row("mc1").id, "mc1")
        container_env = spec["env"]
        assert container_env["MAX_PLAYERS"] == "40" and container_env["MODE"] == "creative"
        assert (spec["port"], spec["internal_port"]) == (10000, 25565)  # keeps its port
        assert (spec["image"], spec["data_path"]) == ("itzg/minecraft-server", "/data")

        row = get_server_row("mc1")
        assert row.state == "updating"
        assert row.config["MAX_PLAYERS"] == 40
        assert events(db)[-1] == ("settings_updated", alice.uid, "Game Mode, Max Players")

    def test_unchanged_settings_can_be_saved_again_after_a_failure(self, client, alice, running_server, queue, set_state,
                                                                   get_server_row):
        set_state("mc1", "running", status_message="Failed to apply settings: boom")
        environment = client.get("/servers/mc1/settings", headers=alice.headers).json()["msg"]["environment"]
        response = client.put("/servers/mc1/settings", headers=alice.headers, json={"environment": environment})
        assert response.json() == {"msg": {"job_id": queue.last.id, "changed": []}}
        assert (get_server_row("mc1").state, get_server_row("mc1").status_message) == ("updating", None)

    def test_unchanged_settings_do_nothing(self, client, alice, running_server, queue, get_server_row):
        jobs_before = len(queue.jobs)
        response = client.put("/servers/mc1/settings", headers=alice.headers,
                              json={"environment": self.current(client, alice)})
        assert response.json() == {"msg": {"job_id": None, "changed": []}}
        assert len(queue.jobs) == jobs_before
        assert get_server_row("mc1").state == "running"

    def test_equivalent_values_are_not_changes(self, client, alice, running_server, queue):
        # "20" and 20, "true" and True normalise to the saved values.
        env = {**self.current(client, alice), "MAX_PLAYERS": "20", "PVP": "true"}
        response = client.put("/servers/mc1/settings", headers=alice.headers, json={"environment": env})
        assert response.json()["msg"]["changed"] == []

    def test_clearing_a_setting_is_a_change(self, client, alice, running_server, create_server, set_state, queue):
        create_server(alice, "seeded", environment={"SEED": "12345"})
        set_state("seeded", "running")
        env = {**self.current(client, alice, "seeded"), "SEED": ""}
        response = client.put("/servers/seeded/settings", headers=alice.headers, json={"environment": env})
        assert response.json()["msg"]["changed"] == ["World Seed"]
        assert "SEED" not in queue.last.args[2]["env"]

    def test_invalid_settings(self, client, alice, running_server, queue, get_server_row):
        jobs_before = len(queue.jobs)
        response = client.put("/servers/mc1/settings", headers=alice.headers,
                              json={"environment": {"MAX_PLAYERS": 0}})
        assert response.status_code == 422
        assert response.json()["detail"] == {"msg": "Invalid server settings", "fields": {"MAX_PLAYERS": "Must be at least 1"}}
        assert len(queue.jobs) == jobs_before
        assert get_server_row("mc1").config["MAX_PLAYERS"] == 20

    @pytest.mark.parametrize("body", [{}, {"environment": "x"}, {"environment": [1]}, {"env": {}}])
    def test_malformed_body(self, client, alice, running_server, body):
        assert client.put("/servers/mc1/settings", headers=alice.headers, json=body).status_code == 422

    def test_busy(self, client, alice, running_server, set_state):
        set_state("mc1", "updating")
        response = client.put("/servers/mc1/settings", headers=alice.headers, json={"environment": {"MAX_PLAYERS": 5}})
        assert response.status_code == 409

    def test_game_no_longer_in_catalog(self, client, alice, db):
        db.add(Server(name="old", game_type="no_such_game", state="running", port=10070, owner_id=alice.uid, config={}))
        db.commit()
        response = client.put("/servers/old/settings", headers=alice.headers, json={"environment": {}})
        assert response.status_code == 400
        assert response.json()["detail"] == "Unsupported game_type: no_such_game"

    def test_shared_user_can_view_and_change(self, client, alice, bob, running_server, queue, db):
        client.get("/auth/me", headers=bob.headers)
        client.put("/servers/mc1/shares", headers=alice.headers, json={"user_ids": [bob.uid]})
        env = {**self.current(client, bob), "PVP": False}
        response = client.put("/servers/mc1/settings", headers=bob.headers, json={"environment": env})
        assert response.status_code == 200
        assert response.json()["msg"]["changed"] == ["PvP"]
        assert events(db)[-1] == ("settings_updated", bob.uid, "PvP")

    def test_stranger(self, client, bob, running_server):
        assert client.get("/servers/mc1/settings", headers=bob.headers).status_code == 404
        assert client.put("/servers/mc1/settings", headers=bob.headers, json={"environment": {}}).status_code == 404

    def test_palworld_settings_keep_the_udp_port_and_env_mapping(self, client, alice, create_server, set_state, queue):
        create_server(alice, "pal1", game_type="palworld")
        set_state("pal1", "running")
        env = {**self.current(client, alice, "pal1"), "MAX_PLAYERS": 8}
        client.put("/servers/pal1/settings", headers=alice.headers, json={"environment": env})
        spec = queue.last.args[2]
        assert (spec["internal_port"], spec["protocol"], spec["port"]) == (10000, "udp", 10000)
        assert spec["env"]["PLAYERS"] == "8"


# ---------------------------------------------------------------------------
# Without a runtime
# ---------------------------------------------------------------------------
class TestNoRuntime:
    @pytest.fixture(autouse=True)
    def _no_runtime(self, running_server, monkeypatch):
        monkeypatch.setenv("GAME_RUNTIME", "none")

    @pytest.mark.parametrize("method, path, body", [
        ("POST", "/servers/create", {"name": "mc2", "game_type": "minecraft"}),
        ("POST", "/servers/mc1", {"Action": 2}),
        ("PUT", "/servers/mc1/settings", {"environment": {"MAX_PLAYERS": 5}}),
        ("DELETE", "/servers/mc1", None),
    ])
    def test_servers_cannot_be_changed(self, client, alice, queue, get_server_row, method, path, body):
        jobs_before = len(queue.jobs)
        response = client.request(method, path, headers=alice.headers, json=body)
        assert response.status_code == 503
        assert response.json()["detail"] == "No game runtime is configured (set GAME_RUNTIME)"
        assert len(queue.jobs) == jobs_before
        assert get_server_row("mc1").state == "running"
        assert client.request(method, path, json=body).status_code == 401  # signing in comes first

    @pytest.mark.parametrize("path", ["", "games", "mc1", "mc1/settings", "mc1/activity", "mc1/shares"])
    def test_everything_else_works(self, client, alice, path):
        assert client.get(f"/servers/{path}", headers=alice.headers).status_code == 200


# ---------------------------------------------------------------------------
# Activity
# ---------------------------------------------------------------------------
class TestActivity:
    def test_newest_first_with_actors(self, client, alice, bob, running_server):
        client.get("/auth/me", headers=alice.headers)
        client.get("/auth/me", headers=bob.headers)
        client.put("/servers/mc1/shares", headers=alice.headers, json={"user_ids": [bob.uid]})
        client.post("/servers/mc1", headers=bob.headers, json={"Action": 2})
        response = client.get("/servers/mc1/activity", headers=bob.headers)
        assert response.status_code == 200
        entries = response.json()["msg"]
        assert [(e["action"], e["actor"]["uid"], e["detail"]) for e in entries] == [
            ("stopped", bob.uid, None),
            ("shared", alice.uid, "Bob"),
            ("created", alice.uid, None),
        ]
        assert entries[0]["actor"] == {"uid": bob.uid, "name": "Bob", "email": "bob@example.com", "picture": None}
        assert all(datetime.datetime.fromisoformat(e["created"]) for e in entries)
        assert entries[0]["id"] > entries[1]["id"]

    def test_system_events_have_no_actor(self, client, alice, running_server, db, get_server_row):
        db.add(ServerEvent(server_id=get_server_row("mc1").id, actor_uid=None, action="crashed",
                           detail="Stopped unexpectedly (exit code 137)"))
        db.commit()
        latest = client.get("/servers/mc1/activity", headers=alice.headers).json()["msg"][0]
        assert latest["actor"] is None
        assert latest["detail"] == "Stopped unexpectedly (exit code 137)"

    def test_actor_not_in_directory(self, client, alice, running_server, db, get_server_row):
        db.add(ServerEvent(server_id=get_server_row("mc1").id, actor_uid="uid-gone", action="started"))
        db.commit()
        latest = client.get("/servers/mc1/activity", headers=alice.headers).json()["msg"][0]
        assert latest["actor"] == {"uid": "uid-gone", "name": None, "email": None, "picture": None}

    def test_limit(self, client, alice, running_server, db, get_server_row):
        server_id = get_server_row("mc1").id
        db.add_all([ServerEvent(server_id=server_id, action="started") for _ in range(250)])
        db.commit()
        get = lambda q="": client.get(f"/servers/mc1/activity{q}", headers=alice.headers).json()["msg"]
        assert len(get()) == 50
        assert len(get("?limit=5")) == 5
        assert len(get("?limit=1000")) == 200
        assert len(get("?limit=0")) == 1
        assert len(get("?limit=-3")) == 1

    def test_only_this_servers_events(self, client, alice, running_server, create_server):
        create_server(alice, "other")
        client.post("/servers/mc1", headers=alice.headers, json={"Action": 2})
        assert [e["action"] for e in client.get("/servers/other/activity", headers=alice.headers).json()["msg"]] == ["created"]

    def test_stranger(self, client, bob, running_server):
        assert client.get("/servers/mc1/activity", headers=bob.headers).status_code == 404


# ---------------------------------------------------------------------------
# Jobs
# ---------------------------------------------------------------------------
class TestJobs:
    @pytest.mark.parametrize("status, code", [("queued", 1), ("started", 2), ("finished", 3), ("failed", 4)])
    def test_owner_can_poll(self, client, alice, create_server, queue, status, code):
        job_id = create_server(alice, "mc1").json()["msg"]["job_id"]
        queue.jobs[job_id].status = status
        response = client.get(f"/job/{job_id}", headers=alice.headers)
        assert response.status_code == 200
        assert response.json() == {"msg": {"status": code}}

    def test_other_users_jobs_are_hidden(self, client, alice, bob, create_server):
        job_id = create_server(alice, "mc1").json()["msg"]["job_id"]
        response = client.get(f"/job/{job_id}", headers=bob.headers)
        assert response.status_code == 404
        assert response.json()["detail"] == f"No job with id {job_id} on host"

    def test_unknown_job(self, client, alice):
        assert client.get("/job/nope", headers=alice.headers).status_code == 404

    def test_job_without_owner(self, client, alice, queue):
        job = queue.enqueue("tasks.jobs.goob")
        assert client.get(f"/job/{job.id}", headers=alice.headers).status_code == 404
