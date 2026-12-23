"""
Game catalog loaded from games.yaml and games/<game type>.yaml.

games.yaml maps game types to their definitions, and holds the common fields.
Each file in games/ is the definition of the one game it is named after.

This module is the single place the YAML is read. It resolves each game's
common field references, checks the whole schema at import time (so a bad
games.yaml fails on startup instead of at request time), and validates
user-submitted environments against it.

Field schema keys (all optional except where noted):
    type         string | password | boolean | integer | number   (default: string)
    default      value used when the user leaves the field empty
    enum         list of allowed values (rendered as a dropdown)
    min / max    bounds for integer / number fields
    label        UI label (default: derived from the field name)
    description  help text shown under the input
    placeholder  input placeholder
    required     user must provide a value (default: false)
    env          container environment variable name (default: the field name)
    section      heading the field is shown under (default: "Game Specific Parameters")
    enum_labels  {value: text shown instead of it} for some or all enum values
    true_value / false_value
                 what a boolean's env var is set to (default: "true" and "false")

Game keys besides fields:
    image          Docker image (required)
    name           Display name (default: derived from the game type)
    category       Heading the game is listed under
    note           Something to know before creating a server, e.g. that the game
                   needs a Steam login or a large download
    internal_port  Port the game listens on inside the container (required)
    protocol       tcp | udp | both for the game port (default: tcp)
    port_env       Env var that sets the port the game listens on. It is given the
                   server's public port, which the game then also listens on: needed
                   by games that announce their own port, e.g. to a server list.
    ports          Further ports players need: a list of {name, port, protocol, env},
                   with env like port_env. They get the public ports after the
                   server's own, in this order. Leave out admin ports such as RCON:
                   every port listed here is open to the internet.
    data_path      Directory inside the container holding the world/save data.
                   Mounted from a named volume so it survives recreating the
                   container (e.g. when settings change).
    status_query   How to read live status such as player counts: minecraft | a2s
                   (Steam's server queries) | none
    status_port    Name of the port in `ports` that answers a2s (default: the game port)
    join_port      Name of the port in `ports` that players connect to, if that
                   isn't the game port: the one PlayHub shows (default: the game port)
    env            Env vars that are always set, e.g. {EULA: "TRUE"}
    setup          Shell script to run in the container before every start, for
                   games that are configured in files. Settings are in its env. See
                   games/lib/helpers.sh for its helpers. Needs `entrypoint`.
    entrypoint     The image's own ENTRYPOINT and CMD, as a list, run after `setup`
    linuxgsm       {config: "..."} for gameservermanagers/gameserver images. `config`
                   holds LinuxGSM's settings (bash, may use the env, e.g.
                   maxplayers="${MAX_PLAYERS}"); `setup` runs after the install.
                   Sets data_path and entrypoint.
    resources      What the game needs on Kubernetes, overriding the KUBE_CPU_* and
                   KUBE_MEMORY_* defaults: cpu_request, cpu_limit, memory_request
                   and memory_limit as Kubernetes quantities (e.g. 500m, 2Gi).
                   Also storage, the size of its volume, overriding KUBE_STORAGE_SIZE.

A game's ``common_fields`` is a list whose entries are either the name of a
top-level common field, or a mapping ``{field: NAME, ...overrides}`` where the
overrides (e.g. ``env``, ``default``, ``max``) are merged over the shared
definition for that game only.
"""
import math
import re
from decimal import Decimal
from pathlib import Path
from typing import Any

import yaml

GAMES_YAML_PATH = Path(__file__).resolve().parent.parent.parent / "games.yaml"
SETUP_LIB = GAMES_YAML_PATH.parent / "games" / "lib"
# Runs a game's setup script, then the image's entrypoint in its place. The script
# travels in an env var, as Kubernetes would expand $(...) in a command.
SETUP_COMMAND = ["/bin/sh", "-c", 'eval "$PLAYHUB_SETUP"\nunset PLAYHUB_SETUP\nexec "$@"', "playhub"]
LINUXGSM_ENTRYPOINT = ["/bin/bash", "/app/entrypoint.sh"]

FIELD_TYPES = {"string", "password", "boolean", "integer", "number"}
PROTOCOLS = {"tcp", "udp", "both"}
STATUS_QUERIES = {"minecraft", "a2s", "none"}
FIELD_KEYS = {"type", "default", "enum", "min", "max", "label", "description",
              "placeholder", "required", "env", "section", "enum_labels", "true_value", "false_value"}
GAME_KEYS = {"image", "name", "category", "note", "internal_port", "default_port", "protocol", "port_env", "ports",
             "data_path", "status_query", "status_port", "join_port", "env", "setup", "entrypoint", "linuxgsm", "resources",
             "common_fields", "fields", "docker_override"}
PORT_KEYS = {"name", "port", "protocol", "env"}
RESOURCE_KEYS = {"cpu_request", "cpu_limit", "memory_request", "memory_limit", "storage"}
# Keys that are only meaningful to the backend and are not sent to clients.
PRIVATE_FIELD_KEYS = {"env", "true_value", "false_value"}

_TRUE_STRINGS = {"true", "1", "yes", "on"}
_FALSE_STRINGS = {"false", "0", "no", "off"}


class GameConfigError(Exception):
    """games.yaml is malformed."""


class EnvironmentValidationError(Exception):
    """A submitted environment does not match the game's schema."""

    def __init__(self, errors: dict[str, str]):
        super().__init__("Invalid server settings")
        self.errors = errors


# ---------------------------------------------------------------------------
# Value coercion
# ---------------------------------------------------------------------------
def _is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _coerce(field: dict, value: Any) -> Any:
    """Coerce a raw value to the field's type, or raise ValueError with a user-facing message."""
    ftype = field["type"]

    if ftype == "boolean":
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value.strip().lower() in _TRUE_STRINGS | _FALSE_STRINGS:
            return value.strip().lower() in _TRUE_STRINGS
        raise ValueError("Must be true or false")

    if ftype in ("integer", "number"):
        if isinstance(value, bool):
            raise ValueError("Must be a number")
        if isinstance(value, str):
            try:
                value = float(value.strip())
            except ValueError:
                raise ValueError("Must be a number") from None
        if not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("Must be a number")
        if ftype == "integer":
            if isinstance(value, float) and not value.is_integer():
                raise ValueError("Must be a whole number")
            value = int(value)
        else:
            value = float(value)
        if field.get("min") is not None and value < field["min"]:
            raise ValueError(f"Must be at least {field['min']}")
        if field.get("max") is not None and value > field["max"]:
            raise ValueError(f"Must be at most {field['max']}")
        return value

    # string / password
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError("Must be text")
    return str(value)


def _check_enum(field: dict, value: Any) -> Any:
    options = field.get("enum")
    if not options:
        return value
    for option in options:
        if str(option) == str(value):
            return option
    raise ValueError(f"Must be one of: {', '.join(str(o) for o in options)}")


def _to_env_string(value: Any, field: dict = {}) -> str:
    """Render a typed value the way container images expect it in an env var."""
    if isinstance(value, bool):
        return field.get("true_value", "true") if value else field.get("false_value", "false")
    if isinstance(value, float) and value.is_integer():
        return f"{value:.1f}"
    return str(value)


# ---------------------------------------------------------------------------
# Resources
# ---------------------------------------------------------------------------
_QUANTITY_FORMAT = re.compile(r"([0-9]+(?:\.[0-9]+)?|\.[0-9]+)(n|u|m|k|M|G|T|P|E|Ki|Mi|Gi|Ti|Pi|Ei|)")
_QUANTITY_UNITS = {
    "": Decimal(1), "n": Decimal("1e-9"), "u": Decimal("1e-6"), "m": Decimal("1e-3"),
    **{unit: Decimal(1000) ** power for power, unit in enumerate("kMGTPE", 1)},
    **{f"{unit}i": Decimal(1024) ** power for power, unit in enumerate("KMGTPE", 1)},
}


def parse_quantity(value: Any) -> Decimal:
    """The number a Kubernetes quantity such as "500m" or "2Gi" stands for (cores or bytes)."""
    match = _QUANTITY_FORMAT.fullmatch(str(value))
    if match is None:
        raise ValueError(f"'{value}' is not a valid quantity")
    return Decimal(match[1]) * _QUANTITY_UNITS[match[2]]


def _resolve_resources(raw: Any, where: str) -> dict[str, str]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise GameConfigError(f"{where}: 'resources' must be a mapping")
    unknown = set(raw) - RESOURCE_KEYS
    if unknown:
        raise GameConfigError(f"{where}: 'resources' has unknown keys {sorted(unknown, key=str)}")

    amounts = {}
    for key, value in raw.items():
        try:
            amounts[key] = parse_quantity(value)
        except ValueError as e:
            raise GameConfigError(f"{where}: resources '{key}': {e}") from None
        # A bare "2" or "512m" for memory is a forgotten or mistaken unit, not 2 bytes.
        smallest = 2**20 if key.startswith(("memory", "storage")) else Decimal("0.001")
        if amounts[key] < smallest:
            raise GameConfigError(f"{where}: resources '{key}': '{value}' is too small")
    for kind in ("cpu", "memory"):
        request, limit = amounts.get(f"{kind}_request"), amounts.get(f"{kind}_limit")
        if request is not None and limit is not None and request > limit:
            raise GameConfigError(f"{where}: resources '{kind}_request' is more than '{kind}_limit'")
    return {key: str(value) for key, value in raw.items()}


# ---------------------------------------------------------------------------
# Schema loading
# ---------------------------------------------------------------------------
def _default_label(name: str) -> str:
    return " ".join(word.capitalize() for word in name.split("_"))


def _normalise_field(name: str, raw: Any, where: str) -> dict:
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise GameConfigError(f"{where}: field '{name}' must be a mapping")

    unknown = set(raw) - FIELD_KEYS
    if unknown:
        raise GameConfigError(f"{where}: field '{name}' has unknown keys {sorted(unknown)}")

    field = dict(raw)
    field.setdefault("type", "string")
    if field["type"] not in FIELD_TYPES:
        raise GameConfigError(f"{where}: field '{name}' has invalid type '{field['type']}'")
    field["label"] = field.get("label") or _default_label(name)
    field["required"] = bool(field.get("required", False))
    field["env"] = field.get("env") or name
    field.setdefault("default", None)

    if field.get("enum") is not None and not (isinstance(field["enum"], list) and field["enum"]):
        raise GameConfigError(f"{where}: field '{name}' enum must be a non-empty list")
    if any(isinstance(option, bool) for option in field.get("enum") or []):
        raise GameConfigError(f"{where}: field '{name}' has true/false in its enum. Quote words like \"on\" and \"yes\"")
    if field.get("enum_labels") is not None:
        labels = field["enum_labels"]
        if not isinstance(labels, dict) or not {str(k) for k in labels} <= {str(o) for o in field.get("enum") or []}:
            raise GameConfigError(f"{where}: field '{name}' enum_labels must map values of its enum to text")
        field["enum_labels"] = {str(value): str(label) for value, label in labels.items()}
    for key in ("true_value", "false_value"):
        if key in field and (field["type"] != "boolean" or not isinstance(field[key], str)):
            raise GameConfigError(f"{where}: field '{name}' {key} must be text, on a boolean field")
    if field["type"] not in ("integer", "number") and (field.get("min") is not None or field.get("max") is not None):
        raise GameConfigError(f"{where}: field '{name}' uses min/max but is not numeric")

    if not _is_empty(field["default"]):
        try:
            field["default"] = _check_enum(field, _coerce(field, field["default"]))
        except ValueError as e:
            raise GameConfigError(f"{where}: field '{name}' has an invalid default: {e}") from None
    return field


def _is_port(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 0 < value < 65536


def _resolve_ports(raw: Any, where: str) -> list[dict]:
    if not isinstance(raw or [], list):
        raise GameConfigError(f"{where}: 'ports' must be a list")
    ports = []
    for entry in raw or []:
        if not isinstance(entry, dict) or set(entry) - PORT_KEYS or not {"name", "port"} <= set(entry):
            raise GameConfigError(f"{where}: 'ports' entries need 'name' and 'port', and may have 'protocol' and 'env'")
        port = {"name": str(entry["name"]), "port": entry["port"], "protocol": entry.get("protocol", "udp"),
                "env": entry.get("env")}
        if not _is_port(port["port"]):
            raise GameConfigError(f"{where}: port '{port['name']}' must have a number from 1 to 65535")
        if port["protocol"] not in PROTOCOLS:
            raise GameConfigError(f"{where}: port '{port['name']}' must have a protocol in {sorted(PROTOCOLS)}")
        if port["name"] in {p["name"] for p in ports}:
            raise GameConfigError(f"{where}: port '{port['name']}' is listed twice")
        ports.append(port)
    return ports


def _resolve_startup(raw: dict, where: str) -> tuple[dict[str, str], list[str] | None]:
    """The env vars that are always set, and the command to run instead of the image's own, if any."""
    env = raw.get("env") or {}
    if not isinstance(env, dict) or not all(isinstance(v, str) for v in env.values()):
        raise GameConfigError(f"{where}: 'env' must map names to text (quote numbers and true/false)")
    env = dict(env)
    setup, entrypoint, linuxgsm = raw.get("setup"), raw.get("entrypoint"), raw.get("linuxgsm")
    if setup is not None and not isinstance(setup, str):
        raise GameConfigError(f"{where}: 'setup' must be a script")
    if linuxgsm is not None:
        if not isinstance(linuxgsm, dict) or set(linuxgsm) - {"config"}:
            raise GameConfigError(f"{where}: 'linuxgsm' must be a mapping with only 'config'")
        entrypoint = entrypoint or LINUXGSM_ENTRYPOINT
        env["PLAYHUB_LGSM_CONFIG"] = linuxgsm.get("config") or ""
        setup = (SETUP_LIB / "linuxgsm.sh").read_text() + (setup or "")
    if setup is None:
        if entrypoint is not None:
            raise GameConfigError(f"{where}: 'entrypoint' is only for games with a 'setup'")
        return env, None
    if not (isinstance(entrypoint, list) and entrypoint and all(isinstance(part, str) for part in entrypoint)):
        raise GameConfigError(f"{where}: 'setup' needs 'entrypoint', the image's own as a list")
    env["PLAYHUB_SETUP"] = (SETUP_LIB / "helpers.sh").read_text() + setup
    return env, [*SETUP_COMMAND, *entrypoint]


def _resolve_game(game_type: str, raw: Any, common_defs: dict[str, Any], source: str = "games.yaml") -> dict:
    where = f"{source} [{game_type}]"
    if not isinstance(raw, dict):
        raise GameConfigError(f"{where}: game definition must be a mapping")
    unknown = set(raw) - GAME_KEYS
    if unknown:
        raise GameConfigError(f"{where}: unknown keys {sorted(unknown, key=str)}")
    if not raw.get("image"):
        raise GameConfigError(f"{where}: 'image' is required")
    internal_port = raw.get("internal_port") or raw.get("default_port")
    if not isinstance(internal_port, int):
        raise GameConfigError(f"{where}: 'internal_port' must be an integer")
    protocol = raw.get("protocol", "tcp")
    if protocol not in PROTOCOLS:
        raise GameConfigError(f"{where}: 'protocol' must be one of {sorted(PROTOCOLS)}")
    data_path = raw.get("data_path") or ("/data" if raw.get("linuxgsm") is not None else None)
    if data_path is not None and not (isinstance(data_path, str) and data_path.startswith("/")):
        raise GameConfigError(f"{where}: 'data_path' must be an absolute path")
    status_query = raw.get("status_query", "none")
    if status_query not in STATUS_QUERIES:
        raise GameConfigError(f"{where}: 'status_query' must be one of {sorted(STATUS_QUERIES)}")

    ports = _resolve_ports(raw.get("ports"), where)
    status_port = raw.get("status_port")
    if status_port is not None and (status_query != "a2s" or status_port not in {p["name"] for p in ports}):
        raise GameConfigError(f"{where}: 'status_port' must be the name of one of 'ports', for status_query a2s")
    join_port = raw.get("join_port")
    if join_port is not None and join_port not in {p["name"] for p in ports}:
        raise GameConfigError(f"{where}: 'join_port' must be the name of one of 'ports'")
    env, command = _resolve_startup(raw, where)

    common_fields: dict[str, dict] = {}
    for entry in raw.get("common_fields") or []:
        if isinstance(entry, str):
            name, overrides = entry, {}
        elif isinstance(entry, dict) and isinstance(entry.get("field"), str):
            overrides = {k: v for k, v in entry.items() if k != "field"}
            name = entry["field"]
        else:
            raise GameConfigError(f"{where}: common_fields entries must be a name or a mapping with 'field'")
        if name not in common_defs:
            raise GameConfigError(f"{where}: unknown common field '{name}'")
        if name in common_fields:
            raise GameConfigError(f"{where}: common field '{name}' listed twice")
        merged = {**(common_defs[name] or {}), **overrides}
        common_fields[name] = _normalise_field(name, merged, where)

    raw_fields = raw.get("fields") or {}
    if not isinstance(raw_fields, dict):
        raise GameConfigError(f"{where}: 'fields' must be a mapping")
    fields: dict[str, dict] = {}
    for name, field_raw in raw_fields.items():
        if name in common_fields:
            raise GameConfigError(f"{where}: field '{name}' is defined both as common and game-specific")
        fields[name] = _normalise_field(name, field_raw, where)

    env_owner: dict[str, str] = {name: "env" for name in env}
    port_envs = [("port_env", raw.get("port_env")), *((p["name"], p["env"]) for p in ports)]
    for owner, variable in port_envs:
        if variable is not None and variable in env_owner:
            raise GameConfigError(f"{where}: '{env_owner[variable]}' and '{owner}' both set env var '{variable}'")
        if variable is not None:
            env_owner[variable] = owner
    for name, field in {**common_fields, **fields}.items():
        if field["env"] in env_owner:
            raise GameConfigError(
                f"{where}: fields '{env_owner[field['env']]}' and '{name}' both set env var '{field['env']}'"
            )
        env_owner[field["env"]] = name

    return {
        "game_type": game_type,
        "name": str(raw.get("name") or _default_label(game_type)),
        "category": raw.get("category"),
        "note": raw.get("note"),
        "image": raw["image"],
        "internal_port": internal_port,
        "protocol": protocol,
        "port_env": raw.get("port_env"),
        "ports": ports,
        "data_path": data_path,
        "status_query": status_query,
        "status_port": status_port,
        "join_port": join_port,
        "env": env,
        "command": command,
        "common_fields": common_fields,
        "fields": fields,
        "resources": _resolve_resources(raw.get("resources"), where),
        "docker_override": raw.get("docker_override") or {},
    }


def load_games(path: Path = GAMES_YAML_PATH) -> dict[str, dict]:
    with open(path) as f:
        raw = yaml.safe_load(f) or {}
    if not isinstance(raw, dict):
        raise GameConfigError("games.yaml must be a mapping")
    common_defs = raw.get("common_fields") or {}
    if not isinstance(common_defs, dict):
        raise GameConfigError("games.yaml: top-level 'common_fields' must be a mapping")
    games = {
        game_type: _resolve_game(game_type, game_def, common_defs)
        for game_type, game_def in raw.items()
        if game_type != "common_fields"
    }
    for game_path in sorted((path.parent / "games").glob("*.yaml")):
        source = f"games/{game_path.name}"
        if game_path.stem in games:
            raise GameConfigError(f"{source}: '{game_path.stem}' is also in games.yaml")
        with open(game_path) as f:
            games[game_path.stem] = _resolve_game(game_path.stem, yaml.safe_load(f), common_defs, source)
    return games


GAMES: dict[str, dict] = load_games()


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------
def public_game(game: dict) -> dict:
    """The catalog entry sent to clients (backend-only keys removed)."""
    def strip(fields: dict[str, dict]) -> dict[str, dict]:
        return {
            name: {k: v for k, v in field.items() if k not in PRIVATE_FIELD_KEYS}
            for name, field in fields.items()
        }

    return {
        "game_type": game["game_type"],
        "name": game["name"],
        "category": game["category"],
        "note": game["note"],
        "image": game["image"],
        "internal_port": game["internal_port"],
        "protocol": game["protocol"],
        "supports_players": game["status_query"] != "none",
        "common_fields": strip(game["common_fields"]),
        "fields": strip(game["fields"]),
    }


def validate_environment(game: dict, values: Any) -> tuple[dict[str, Any], dict[str, str]]:
    """
    Validate user-submitted settings against a game's schema.

    Empty values fall back to the field's default; if there is no default the
    variable is left unset so the image's own default applies (or, for a
    required field, it is an error).

    Returns ``(settings, container_env)``: the typed values keyed by field name
    (for storage) and the string env vars keyed by env var name (for Docker).
    Raises EnvironmentValidationError with per-field messages.
    """
    if values is None:
        values = {}
    if not isinstance(values, dict):
        raise EnvironmentValidationError({"environment": "Must be an object"})

    schema = {**game["common_fields"], **game["fields"]}
    errors: dict[str, str] = {
        key: "Unknown setting" for key in values if key not in schema
    }
    settings: dict[str, Any] = {}
    container_env: dict[str, str] = {}

    for name, field in schema.items():
        value = values.get(name)
        if _is_empty(value):
            value = field["default"]
        if _is_empty(value):
            if field["required"]:
                errors[name] = "Required"
            continue
        try:
            value = _check_enum(field, _coerce(field, value))
        except ValueError as e:
            errors[name] = str(e)
            continue
        settings[name] = value
        container_env[field["env"]] = _to_env_string(value, field)

    if errors:
        raise EnvironmentValidationError(errors)
    return settings, container_env


def server_spec(game: dict, container_env: dict[str, str], port: int, port_count: int | None = None) -> dict:
    """
    Everything the worker needs to run a server, whichever runtime it uses. The
    server has ``port_count`` public ports, starting at ``port`` (default: all the
    game needs). One made before its game got more ports has fewer: the rest is
    left out.
    """
    extra = game["ports"][:None if port_count is None else max(port_count - 1, 0)]
    port_envs = {game["port_env"]: str(port)} if game["port_env"] else {}
    ports = []
    for public, entry in enumerate(extra, port + 1):
        if entry["env"]:
            port_envs[entry["env"]] = str(public)
        ports.append({"name": entry["name"], "port": public, "protocol": entry["protocol"],
                      "internal_port": public if entry["env"] else entry["port"]})
    return {
        "game_type": game["game_type"],
        "image": game["image"],
        "command": game["command"],
        "env": {**game["env"], **container_env, **port_envs},
        "port": port,
        "internal_port": port if game["port_env"] else game["internal_port"],
        "protocol": game["protocol"],
        "ports": ports,
        "data_path": game["data_path"],
        "resources": game["resources"],
    }


def status_port_offset(game: dict) -> int:
    """Where the port that answers status queries is, counted from the server's own."""
    return _port_offset(game, game["status_port"])


def join_port_offset(game: dict) -> int:
    """Where the port that players connect to is, counted from the server's own."""
    return _port_offset(game, game["join_port"])


def _port_offset(game: dict, name: str | None) -> int:
    return [p["name"] for p in game["ports"]].index(name) + 1 if name else 0
