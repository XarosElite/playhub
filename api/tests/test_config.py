"""games.yaml loading, schema checks and environment validation (app/internal/config.py)."""
import subprocess
import re
import os
import textwrap

import pytest
import yaml

from app.internal import config
from app.internal.config import (
    EnvironmentValidationError,
    GameConfigError,
    load_games,
    parse_quantity,
    public_game,
    validate_environment,
)


@pytest.fixture
def write_yaml(tmp_path):
    def write(content: str):
        path = tmp_path / "games.yaml"
        path.write_text(textwrap.dedent(content))
        return path
    return write


@pytest.fixture
def load(write_yaml):
    def load(content: str):
        return load_games(write_yaml(content))
    return load


MINIMAL = """
    game:
      image: example/image
      internal_port: 1234
"""


# ---------------------------------------------------------------------------
# The real games.yaml
# ---------------------------------------------------------------------------
class TestShippedCatalog:
    def test_loads_games_yaml_and_the_files_in_games(self):
        files = {path.stem for path in (config.GAMES_YAML_PATH.parent / "games").glob("*.yaml")}
        assert files and set(config.GAMES) == {"minecraft", "palworld"} | files

    @pytest.mark.parametrize("game_type", sorted(config.GAMES))
    def test_every_game(self, game_type):
        game = config.GAMES[game_type]
        assert re.fullmatch(r"[a-z0-9_]+", game_type)
        assert game["category"] in {"Survival & Sandbox", "Building & Simulation", "Shooters", "Racing & Vehicles",
                                    "Roleplay & Social", "Other"}
        assert game["data_path"], "its world would be lost with every change of settings"
        assert {"memory_request", "memory_limit"} <= set(game["resources"])
        required = {name: "x" for name, field in {**game["common_fields"], **game["fields"]}.items()
                    if field["required"] and field["default"] is None and not field.get("enum")}
        _, env = validate_environment(game, required)
        spec = config.server_spec(game, env, 10000)
        assert all(isinstance(value, str) for value in spec["env"].values())
        # Kubernetes keeps the settings in a Secret, whose keys can't be anything.
        assert all(re.fullmatch(r"[-._a-zA-Z0-9]+", name) for name in spec["env"])
        assert "rcon" not in {port["name"].lower() for port in game["ports"]}, "admin ports must not be public"

    @pytest.mark.parametrize("game_type", sorted(g for g, game in config.GAMES.items() if game["command"]))
    def test_every_setup_script_is_valid_shell(self, game_type):
        env = config.GAMES[game_type]["env"]
        # LinuxGSM reads its settings with bash.
        for shell, script in (("sh", env["PLAYHUB_SETUP"]), ("bash", env.get("PLAYHUB_LGSM_CONFIG", ""))):
            checked = subprocess.run([shell, "-n"], input=script, capture_output=True, text=True)
            assert checked.returncode == 0, checked.stderr

    def test_minecraft(self):
        mc = config.GAMES["minecraft"]
        assert mc["image"] == "itzg/minecraft-server"
        assert mc["internal_port"] == 25565
        assert mc["protocol"] == "tcp"
        assert mc["data_path"] == "/data"
        assert mc["status_query"] == "minecraft"
        assert mc["fields"]["EULA"]["required"] is True
        assert mc["fields"]["EULA"]["default"] is True
        assert mc["fields"]["MODE"]["enum"] == ["survival", "creative", "adventure", "spectator"]

    def test_palworld_uses_udp_and_maps_max_players_to_players(self):
        pal = config.GAMES["palworld"]
        assert (pal["internal_port"], pal["protocol"]) == (8211, "udp")
        assert pal["data_path"] == "/palworld"
        assert pal["status_query"] == "none"
        max_players = pal["common_fields"]["MAX_PLAYERS"]
        assert max_players["env"] == "PLAYERS"
        assert max_players["default"] == 32
        # The shared definition's bounds and label still apply.
        assert (max_players["min"], max_players["max"], max_players["label"]) == (1, 100, "Max Players")

    @pytest.mark.parametrize("game_type", ["minecraft", "palworld"])
    def test_games_state_what_memory_they_need(self, game_type):
        # Both, because a request above the default limit would be rejected by Kubernetes.
        assert {"memory_request", "memory_limit"} <= set(config.GAMES[game_type]["resources"])

    def test_minecraft_defaults_produce_valid_env(self):
        settings, env = validate_environment(config.GAMES["minecraft"], {})
        assert settings["EULA"] is True
        assert env["EULA"] == "true"
        assert env["MAX_PLAYERS"] == "20"
        assert env["MODE"] == "survival"
        assert "SEED" not in env  # no default: left to the image

    def test_palworld_defaults_produce_valid_env(self):
        settings, env = validate_environment(config.GAMES["palworld"], {})
        assert env["PLAYERS"] == "32"
        assert "MAX_PLAYERS" not in env
        assert env["EXP_RATE"] == "1.0"
        assert env["COMMUNITY"] == "false"
        assert settings["MAX_PLAYERS"] == 32


# ---------------------------------------------------------------------------
# Schema loading
# ---------------------------------------------------------------------------
class TestLoadGames:
    def test_minimal_game_gets_defaults(self, load):
        game = load(MINIMAL)["game"]
        assert game == {
            "game_type": "game",
            "name": "Game",
            "category": None,
            "note": None,
            "image": "example/image",
            "internal_port": 1234,
            "protocol": "tcp",
            "port_env": None,
            "ports": [],
            "data_path": None,
            "status_query": "none",
            "status_port": None,
            "join_port": None,
            "env": {},
            "command": None,
            "common_fields": {},
            "fields": {},
            "resources": {},
            "docker_override": {},
        }

    def test_resources_are_kept_as_quantity_strings(self, load):
        game = load("game: {image: img, internal_port: 1, resources: {cpu_request: 1, memory_limit: 1.5Gi}}")["game"]
        assert game["resources"] == {"cpu_request": "1", "memory_limit": "1.5Gi"}

    @pytest.mark.parametrize("quantity, value", [
        ("500m", 0.5), ("2", 2), ("1.5", 1.5), ("250000000n", 0.25), ("1Ki", 1024), ("2Gi", 2 * 2**30), ("1G", 10**9),
    ])
    def test_quantities(self, quantity, value):
        assert float(parse_quantity(quantity)) == value

    def test_empty_file_has_no_games(self, load):
        assert load("") == {}

    def test_legacy_default_port_key(self, load):
        game = load("""
            game:
              image: img
              default_port: 4444
        """)["game"]
        assert game["internal_port"] == 4444

    def test_field_defaults_are_normalised(self, load):
        field = load("""
            game:
              image: img
              internal_port: 1
              fields:
                SERVER_MOTD:
        """)["game"]["fields"]["SERVER_MOTD"]
        assert field == {
            "type": "string", "label": "Server Motd", "required": False, "env": "SERVER_MOTD", "default": None,
        }

    def test_defaults_are_coerced_to_the_field_type(self, load):
        fields = load("""
            game:
              image: img
              internal_port: 1
              fields:
                A: {type: integer, default: "7"}
                B: {type: boolean, default: "yes"}
                C: {type: number, default: 2}
                D: {type: string, default: 5}
        """)["game"]["fields"]
        assert fields["A"]["default"] == 7
        assert fields["B"]["default"] is True
        assert fields["C"]["default"] == 2.0 and isinstance(fields["C"]["default"], float)
        assert fields["D"]["default"] == "5"

    def test_common_field_by_name_and_with_overrides(self, load):
        game = load("""
            common_fields:
              MAX_PLAYERS: {type: integer, default: 20, min: 1, max: 100, label: Max Players}
              PASSWORD: {type: password}
            game:
              image: img
              internal_port: 1
              common_fields:
                - PASSWORD
                - field: MAX_PLAYERS
                  env: PLAYERS
                  default: 8
        """)["game"]
        assert game["common_fields"]["PASSWORD"]["type"] == "password"
        assert game["common_fields"]["MAX_PLAYERS"]["env"] == "PLAYERS"
        assert game["common_fields"]["MAX_PLAYERS"]["default"] == 8
        assert game["common_fields"]["MAX_PLAYERS"]["label"] == "Max Players"

    def test_overrides_do_not_leak_into_other_games(self, load):
        games = load("""
            common_fields:
              MAX_PLAYERS: {type: integer, default: 20}
            a:
              image: img
              internal_port: 1
              common_fields: [{field: MAX_PLAYERS, default: 5}]
            b:
              image: img
              internal_port: 2
              common_fields: [MAX_PLAYERS]
        """)
        assert games["a"]["common_fields"]["MAX_PLAYERS"]["default"] == 5
        assert games["b"]["common_fields"]["MAX_PLAYERS"]["default"] == 20

    @pytest.mark.parametrize("content, message", [
        ("- not a mapping", "games.yaml must be a mapping"),
        ("common_fields: [A]", "top-level 'common_fields' must be a mapping"),
        ("game: 5", "game definition must be a mapping"),
        ("game: {internal_port: 1}", "'image' is required"),
        ("game: {image: img}", "'internal_port' must be an integer"),
        ("game: {image: img, internal_port: '25565'}", "'internal_port' must be an integer"),
        ("game: {image: img, internal_port: 1, protocol: sctp}", "'protocol' must be one of"),
        ("game: {image: img, internal_port: 1, data_path: data}", "'data_path' must be an absolute path"),
        ("game: {image: img, internal_port: 1, prots: []}", "unknown keys ['prots']"),
        ("game: {image: img, internal_port: 1, ports: {query: 1}}", "'ports' must be a list"),
        ("game: {image: img, internal_port: 1, ports: [{name: query}]}", "entries need 'name' and 'port'"),
        ("game: {image: img, internal_port: 1, ports: [{name: query, port: 70000}]}", "a number from 1 to 65535"),
        ("game: {image: img, internal_port: 1, ports: [{name: query, port: 2, protocol: x}]}", "must have a protocol in"),
        ("game: {image: img, internal_port: 1, ports: [{name: q, port: 2}, {name: q, port: 3}]}", "listed twice"),
        ("game: {image: img, internal_port: 1, status_query: a2s, status_port: q}", "'status_port' must be"),
        ("game: {image: img, internal_port: 1, join_port: q}", "'join_port' must be"),
        ("game: {image: img, internal_port: 1, env: {A: 1}}", "'env' must map names to text"),
        ("game: {image: img, internal_port: 1, setup: 'true'}", "'setup' needs 'entrypoint'"),
        ("game: {image: img, internal_port: 1, setup: 1, entrypoint: [a]}", "'setup' must be a script"),
        ("game: {image: img, internal_port: 1, entrypoint: [a]}", "only for games with a 'setup'"),
        ("game: {image: img, internal_port: 1, linuxgsm: q3server}", "'linuxgsm' must be a mapping"),
        ("game: {image: img, internal_port: 1, port_env: A, fields: {A: {}}}", "'port_env' and 'A' both set"),
        ("game: {image: img, internal_port: 1, env: {A: x}, ports: [{name: q, port: 2, env: A}]}", "'env' and 'q' both set"),
        ("game: {image: img, internal_port: 1, fields: {A: {enum: [on, off]}}}", "Quote words like"),
        ("game: {image: img, internal_port: 1, fields: {A: {enum: [1], enum_labels: {2: x}}}}", "enum_labels must map"),
        ("game: {image: img, internal_port: 1, fields: {A: {true_value: x}}}", "true_value must be text, on a boolean"),
        ("game: {image: img, internal_port: 1, status_query: steam}", "'status_query' must be one of"),
        ("game: {image: img, internal_port: 1, fields: [A]}", "'fields' must be a mapping"),
        ("game: {image: img, internal_port: 1, fields: {A: 5}}", "field 'A' must be a mapping"),
        ("game: {image: img, internal_port: 1, fields: {A: {colour: red}}}", "unknown keys ['colour']"),
        ("game: {image: img, internal_port: 1, fields: {A: {type: date}}}", "invalid type 'date'"),
        ("game: {image: img, internal_port: 1, fields: {A: {enum: []}}}", "enum must be a non-empty list"),
        ("game: {image: img, internal_port: 1, fields: {A: {enum: x}}}", "enum must be a non-empty list"),
        ("game: {image: img, internal_port: 1, fields: {A: {type: string, min: 1}}}", "uses min/max but is not numeric"),
        ("game: {image: img, internal_port: 1, fields: {A: {type: integer, default: abc}}}", "invalid default: Must be a number"),
        ("game: {image: img, internal_port: 1, fields: {A: {type: integer, max: 5, default: 9}}}", "invalid default: Must be at most 5"),
        ("game: {image: img, internal_port: 1, fields: {A: {enum: [x, y], default: z}}}", "invalid default: Must be one of: x, y"),
        ("game: {image: img, internal_port: 1, common_fields: [NOPE]}", "unknown common field 'NOPE'"),
        ("game: {image: img, internal_port: 1, common_fields: [5]}", "common_fields entries must be a name or a mapping"),
        ("game: {image: img, internal_port: 1, common_fields: [{env: X}]}", "common_fields entries must be a name or a mapping"),
        ("game: {image: img, internal_port: 1, resources: 2Gi}", "'resources' must be a mapping"),
        ("game: {image: img, internal_port: 1, resources: {memory: 2Gi}}", "'resources' has unknown keys ['memory']"),
        ("game: {image: img, internal_port: 1, resources: {memory_limit: 2GB}}", "'memory_limit': '2GB' is not a valid quantity"),
        ("game: {image: img, internal_port: 1, resources: {memory_limit: -1Gi}}", "'-1Gi' is not a valid quantity"),
        ("game: {image: img, internal_port: 1, resources: {memory_limit: }}", "'None' is not a valid quantity"),
        ("game: {image: img, internal_port: 1, resources: {memory_limit: 2}}", "'memory_limit': '2' is too small"),
        ("game: {image: img, internal_port: 1, resources: {memory_limit: 512m}}", "'memory_limit': '512m' is too small"),
        ("game: {image: img, internal_port: 1, resources: {cpu_limit: 0}}", "'cpu_limit': '0' is too small"),
        ("game: {image: img, internal_port: 1, resources: {memory_request: 2Gi, memory_limit: 2G}}",
         "'memory_request' is more than 'memory_limit'"),
        ("game: {image: img, internal_port: 1, resources: {cpu_request: 1.5, cpu_limit: 1}}",
         "'cpu_request' is more than 'cpu_limit'"),
    ])
    def test_invalid_schemas_are_rejected(self, load, content, message):
        with pytest.raises(GameConfigError) as error:
            load(content)
        assert message in str(error.value)

    def test_common_field_listed_twice(self, load):
        with pytest.raises(GameConfigError, match="listed twice"):
            load("""
                common_fields: {A: {}}
                game: {image: img, internal_port: 1, common_fields: [A, A]}
            """)

    def test_field_defined_as_common_and_specific(self, load):
        with pytest.raises(GameConfigError, match="both as common and game-specific"):
            load("""
                common_fields: {A: {}}
                game: {image: img, internal_port: 1, common_fields: [A], fields: {A: {}}}
            """)

    def test_two_fields_cannot_set_the_same_env_var(self, load):
        with pytest.raises(GameConfigError, match="both set env var 'PLAYERS'"):
            load("""
                common_fields: {MAX_PLAYERS: {type: integer}}
                game:
                  image: img
                  internal_port: 1
                  common_fields: [{field: MAX_PLAYERS, env: PLAYERS}]
                  fields: {PLAYERS: {type: integer}}
            """)

    def test_error_names_the_game(self, load):
        with pytest.raises(GameConfigError, match=r"games.yaml \[broken\]"):
            load("broken: {image: img}")


# ---------------------------------------------------------------------------
# public_game
# ---------------------------------------------------------------------------
class TestPublicGame:
    def test_strips_backend_only_keys(self):
        public = public_game(config.GAMES["palworld"])
        assert "env" not in public["common_fields"]["MAX_PLAYERS"]
        assert all("env" not in f for f in public["fields"].values())
        assert "data_path" not in public and "resources" not in public and "docker_override" not in public and "status_query" not in public

    def test_shape(self):
        public = public_game(config.GAMES["minecraft"])
        assert set(public) == {
            "game_type", "name", "category", "note", "image", "internal_port", "protocol", "supports_players", "common_fields", "fields",
        }
        assert public["supports_players"] is True
        assert public_game(config.GAMES["palworld"])["supports_players"] is False

    def test_does_not_modify_the_catalog(self):
        public_game(config.GAMES["palworld"])
        assert config.GAMES["palworld"]["common_fields"]["MAX_PLAYERS"]["env"] == "PLAYERS"


# ---------------------------------------------------------------------------
# validate_environment
# ---------------------------------------------------------------------------
@pytest.fixture
def game(load):
    return load("""
        common_fields:
          MAX_PLAYERS: {type: integer, default: 10, min: 1, max: 100}
        game:
          image: img
          internal_port: 1
          common_fields: [{field: MAX_PLAYERS, env: PLAYERS}]
          fields:
            NAME: {type: string}
            PASSWORD: {type: password}
            TOKEN: {type: string, required: true}
            ACCEPT: {type: boolean, required: true, default: true}
            PVP: {type: boolean, default: false}
            RATE: {type: number, min: 0.1, max: 5}
            MODE: {enum: [survival, creative], default: survival}
            LEVEL: {type: integer, enum: [1, 2, 3]}
    """)["game"]


class TestValidateEnvironment:
    def test_returns_typed_settings_and_string_env(self, game):
        settings, env = validate_environment(game, {
            "MAX_PLAYERS": "12", "NAME": "My server", "PASSWORD": "pw", "TOKEN": "t",
            "ACCEPT": "true", "PVP": True, "RATE": "1.5", "MODE": "creative", "LEVEL": "2",
        })
        assert settings == {
            "MAX_PLAYERS": 12, "NAME": "My server", "PASSWORD": "pw", "TOKEN": "t",
            "ACCEPT": True, "PVP": True, "RATE": 1.5, "MODE": "creative", "LEVEL": 2,
        }
        assert env == {
            "PLAYERS": "12", "NAME": "My server", "PASSWORD": "pw", "TOKEN": "t",
            "ACCEPT": "true", "PVP": "true", "RATE": "1.5", "MODE": "creative", "LEVEL": "2",
        }

    def test_empty_values_fall_back_to_defaults(self, game):
        settings, env = validate_environment(game, {"TOKEN": "t", "MAX_PLAYERS": "", "PVP": None, "MODE": "  "})
        assert settings["MAX_PLAYERS"] == 10 and env["PLAYERS"] == "10"
        assert settings["PVP"] is False and env["PVP"] == "false"
        assert settings["MODE"] == "survival"

    def test_empty_values_without_a_default_are_left_unset(self, game):
        settings, env = validate_environment(game, {"TOKEN": "t", "NAME": ""})
        assert "NAME" not in settings and "NAME" not in env
        assert "RATE" not in env

    def test_required_field_with_a_default_accepts_empty(self, game):
        settings, _ = validate_environment(game, {"TOKEN": "t", "ACCEPT": ""})
        assert settings["ACCEPT"] is True

    def test_required_field_without_a_default(self, game):
        with pytest.raises(EnvironmentValidationError) as error:
            validate_environment(game, {"TOKEN": "   "})
        assert error.value.errors == {"TOKEN": "Required"}
        assert str(error.value) == "Invalid server settings"

    def test_none_means_empty_environment(self, game):
        with pytest.raises(EnvironmentValidationError) as error:
            validate_environment(game, None)
        assert error.value.errors == {"TOKEN": "Required"}

    @pytest.mark.parametrize("values", [[], "MAX_PLAYERS=5", 5])
    def test_environment_must_be_an_object(self, game, values):
        with pytest.raises(EnvironmentValidationError) as error:
            validate_environment(game, values)
        assert error.value.errors == {"environment": "Must be an object"}

    def test_unknown_settings_are_rejected(self, game):
        with pytest.raises(EnvironmentValidationError) as error:
            validate_environment(game, {"TOKEN": "t", "LD_PRELOAD": "/evil.so"})
        assert error.value.errors == {"LD_PRELOAD": "Unknown setting"}

    def test_env_var_name_is_not_accepted_as_a_field_name(self, game):
        # PLAYERS is MAX_PLAYERS's env var, not a field users can set directly.
        with pytest.raises(EnvironmentValidationError) as error:
            validate_environment(game, {"TOKEN": "t", "PLAYERS": 5})
        assert error.value.errors == {"PLAYERS": "Unknown setting"}

    def test_reports_every_invalid_field_at_once(self, game):
        with pytest.raises(EnvironmentValidationError) as error:
            validate_environment(game, {"MAX_PLAYERS": 0, "RATE": 9, "MODE": "hardcore", "PVP": "maybe"})
        assert error.value.errors == {
            "TOKEN": "Required",
            "MAX_PLAYERS": "Must be at least 1",
            "RATE": "Must be at most 5",
            "MODE": "Must be one of: survival, creative",
            "PVP": "Must be true or false",
        }

    @pytest.mark.parametrize("value, expected", [
        (True, True), (False, False),
        ("true", True), ("TRUE", True), (" yes ", True), ("1", True), ("on", True),
        ("false", False), ("No", False), ("0", False), ("off", False),
    ])
    def test_boolean_coercion(self, game, value, expected):
        settings, env = validate_environment(game, {"TOKEN": "t", "PVP": value})
        assert settings["PVP"] is expected
        assert env["PVP"] == ("true" if expected else "false")

    @pytest.mark.parametrize("value", ["maybe", 1, 0, 2.5, [], {}])
    def test_boolean_rejects_non_booleans(self, game, value):
        with pytest.raises(EnvironmentValidationError) as error:
            validate_environment(game, {"TOKEN": "t", "PVP": value})
        assert error.value.errors["PVP"] == "Must be true or false"

    @pytest.mark.parametrize("value, expected", [(5, 5), ("5", 5), (" 7 ", 7), (5.0, 5), ("5.0", 5), (100, 100), (1, 1)])
    def test_integer_coercion(self, game, value, expected):
        settings, env = validate_environment(game, {"TOKEN": "t", "MAX_PLAYERS": value})
        assert settings["MAX_PLAYERS"] == expected and isinstance(settings["MAX_PLAYERS"], int)
        assert env["PLAYERS"] == str(expected)

    @pytest.mark.parametrize("value, message", [
        (5.5, "Must be a whole number"),
        ("5.5", "Must be a whole number"),
        ("five", "Must be a number"),
        (True, "Must be a number"),
        (float("nan"), "Must be a number"),
        (float("inf"), "Must be a number"),
        ("inf", "Must be a number"),
        ([5], "Must be a number"),
        (0, "Must be at least 1"),
        (101, "Must be at most 100"),
    ])
    def test_integer_rejections(self, game, value, message):
        with pytest.raises(EnvironmentValidationError) as error:
            validate_environment(game, {"TOKEN": "t", "MAX_PLAYERS": value})
        assert error.value.errors["MAX_PLAYERS"] == message

    @pytest.mark.parametrize("value, setting, env", [
        (1.5, 1.5, "1.5"), ("2", 2.0, "2.0"), (3, 3.0, "3.0"), (0.1, 0.1, "0.1"), (5, 5.0, "5.0"),
    ])
    def test_number_coercion(self, game, value, setting, env):
        settings, container_env = validate_environment(game, {"TOKEN": "t", "RATE": value})
        assert settings["RATE"] == setting and isinstance(settings["RATE"], float)
        assert container_env["RATE"] == env

    @pytest.mark.parametrize("value", [True, {"a": 1}, ["x"]])
    def test_strings_reject_non_scalars(self, game, value):
        with pytest.raises(EnvironmentValidationError) as error:
            validate_environment(game, {"TOKEN": value})
        assert error.value.errors["TOKEN"] == "Must be text"

    def test_strings_accept_numbers(self, game):
        settings, env = validate_environment(game, {"TOKEN": 1234})
        assert settings["TOKEN"] == "1234" and env["TOKEN"] == "1234"

    def test_strings_keep_surrounding_whitespace(self, game):
        settings, _ = validate_environment(game, {"TOKEN": "  spaced  "})
        assert settings["TOKEN"] == "  spaced  "

    def test_numeric_enum_matches_strings_and_returns_the_option(self, game):
        settings, env = validate_environment(game, {"TOKEN": "t", "LEVEL": 3})
        assert settings["LEVEL"] == 3 and env["LEVEL"] == "3"
        with pytest.raises(EnvironmentValidationError) as error:
            validate_environment(game, {"TOKEN": "t", "LEVEL": 4})
        assert error.value.errors["LEVEL"] == "Must be one of: 1, 2, 3"

    def test_enum_is_case_sensitive(self, game):
        with pytest.raises(EnvironmentValidationError):
            validate_environment(game, {"TOKEN": "t", "MODE": "Creative"})

    def test_does_not_mutate_the_input(self, game):
        values = {"TOKEN": "t", "MAX_PLAYERS": "12"}
        validate_environment(game, values)
        assert values == {"TOKEN": "t", "MAX_PLAYERS": "12"}


class TestGameFiles:
    def test_a_file_is_the_game_it_is_named_after(self, load, tmp_path):
        (tmp_path / "games").mkdir()
        (tmp_path / "games" / "other.yaml").write_text("{name: Other Game, image: img, internal_port: 5, common_fields: [A]}")
        games = load("{common_fields: {A: {default: x}}, game: {image: img, internal_port: 1}}")
        assert list(games) == ["game", "other"]
        assert games["other"]["name"] == "Other Game" and games["other"]["common_fields"]["A"]["default"] == "x"

    def test_mistakes_name_the_file(self, load, tmp_path):
        (tmp_path / "games").mkdir()
        (tmp_path / "games" / "game.yaml").write_text("image: img")
        with pytest.raises(GameConfigError, match="games/game.yaml: 'game' is also in games.yaml"):
            load(MINIMAL)
        with pytest.raises(GameConfigError, match=r"games/game.yaml \[game\]: 'internal_port'"):
            load("{}")


class TestServerSpec:
    def test_ports_the_game_must_know(self, load):
        game = load("""
            game: {image: img, internal_port: 1, port_env: PORT, env: {ALWAYS: "1"},
                   ports: [{name: a, port: 2, env: A}, {name: b, port: 3, protocol: tcp}]}
        """)["game"]
        spec = config.server_spec(game, {"X": "y"}, 10000)
        assert spec["env"] == {"ALWAYS": "1", "X": "y", "PORT": "10000", "A": "10001"}
        assert (spec["port"], spec["internal_port"]) == (10000, 10000)
        assert spec["ports"] == [{"name": "a", "port": 10001, "internal_port": 10001, "protocol": "udp"},
                                 {"name": "b", "port": 10002, "internal_port": 3, "protocol": "tcp"}]

    def test_status_port(self, load):
        game = load("game: {image: img, internal_port: 1, status_query: a2s, status_port: b, ports: [{name: a, port: 2}, {name: b, port: 3}]}")["game"]
        assert config.status_port_offset(game) == 2
        assert config.status_port_offset(config.GAMES["minecraft"]) == 0

    def test_join_port(self, load):
        game = load("game: {image: img, internal_port: 1, join_port: b, ports: [{name: a, port: 2}, {name: b, port: 3}]}")["game"]
        assert config.join_port_offset(game) == 2
        assert config.join_port_offset(config.GAMES["minecraft"]) == 0

    def test_boolean_words_and_enum_labels(self, load):
        game = load("""
            game: {image: img, internal_port: 1, fields: {
                A: {type: boolean, true_value: "1", false_value: "0"}, B: {type: integer, enum: [0, 1], enum_labels: {0: Easy}}}}
        """)["game"]
        assert validate_environment(game, {"A": True, "B": 0})[1] == {"A": "1", "B": "0"}
        assert validate_environment(game, {"A": False})[1] == {"A": "0"}
        fields = public_game(game)["fields"]
        assert fields["B"]["enum_labels"] == {"0": "Easy"} and "true_value" not in fields["A"]


class TestSetup:
    """The scripts themselves, run by a real shell."""

    def run(self, load, tmp_path, setup, env=None):
        game = load(yaml.safe_dump({"game": {"image": "img", "internal_port": 1, "setup": setup, "entrypoint": ["echo", "started"]}}))["game"]
        return subprocess.run(game["command"], cwd=tmp_path, capture_output=True, text=True,
                              env={"PATH": os.environ["PATH"], **game["env"], **(env or {})})

    def test_runs_before_the_entrypoint_which_does_not_see_it(self, load, tmp_path):
        game = load(yaml.safe_dump({"game": {"image": "i", "internal_port": 1, "setup": "echo first", "entrypoint": ["env"]}}))["game"]
        result = subprocess.run(game["command"], capture_output=True, text=True, env={"PATH": os.environ["PATH"], **game["env"]})
        assert result.stdout.startswith("first\n") and "PLAYHUB_SETUP" not in result.stdout

    def test_can_stop_the_start(self, load, tmp_path):
        result = self.run(load, tmp_path, "exit 3")
        assert (result.returncode, result.stdout) == (3, "")

    def test_ph_line(self, load, tmp_path):
        (tmp_path / "a.cfg").write_text('hostname "old"\n// hostname x\nhostname_x 1\n  hostname again\nport=1\n')
        value = 'My $(id) "server" & co \\ /'
        result = self.run(load, tmp_path, 'ph_line a.cfg hostname "hostname \\"$NAME\\""\nph_line a.cfg port "port=2"\nph_line sub/new.cfg x "x 1"', {"NAME": value})
        assert result.stdout == "started\n", result.stderr
        assert (tmp_path / "a.cfg").read_text() == f'hostname "{value}"\n// hostname x\nhostname_x 1\nport=2\n'
        assert (tmp_path / "sub" / "new.cfg").read_text() == "x 1\n"

    def test_ph_ini(self, load, tmp_path):
        (tmp_path / "a.ini").write_text("[One]\r\nA=1\n\n[Two]\nA = 1\nB=1\n[Three]\n")
        self.run(load, tmp_path, 'ph_ini a.ini Two A 2\nph_ini a.ini One C "x y"\nph_ini a.ini Four D 4\nph_ini a.ini Three E 5')
        assert (tmp_path / "a.ini").read_text().replace("\r", "") == \
            "[One]\nA=1\n\nC=x y\n[Two]\nA=2\nB=1\n[Three]\nE=5\n[Four]\nD=4\n"

    def test_escaping(self, load, tmp_path):
        result = self.run(load, tmp_path, 'ph_escape_xml "$X"; echo; ph_escape_quotes "$X"; echo', {"X": '<a & "b\\">'})
        assert result.stdout.splitlines()[:2] == ['&lt;a &amp; &quot;b\\&quot;&gt;', '<a & \\"b\\\\\\">']
