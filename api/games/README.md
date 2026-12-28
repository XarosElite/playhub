# Adding a game

Each `<game type>.yaml` here is one game. PlayHub picks it up when the API starts; the form, the ports, Docker and Kubernetes all follow from the file. Every key is explained in [`config.py`](../app/internal/config.py). The [main README](../../README.md#how-a-game-file-is-used) has a chart of how a file is used. [`quake3.yaml`](quake3.yaml) is an example of a game configured through files, `../games.yaml` has two configured through env vars.

1. **Read the image, not just its README.** `docker inspect` shows the entrypoint, user and volumes; its scripts show which env vars really do something and in what form (`true`, `True` or `1`).
2. **Settings.** Offer what players want to change: name, passwords, player count, world, difficulty, rates, rules, mods. Group them with `section`. Give each a `label`, and `description`, `min`/`max` or `enum` where that helps. Use the shared `common_fields` where they fit. Leave out what PlayHub decides (ports, paths, user ids, update schedules) and anything that opens an admin port. Defaults are the game's own.
3. **Ports.** Only list what players need, never RCON, web admin or telnet. The public ports are assigned in a row from PlayHub's range, so they differ from the game's usual ones. If the game tells others its port (a server list, Steam), it must listen on the public one: use `port_env`, and `env` for further ports.
4. **Data.** `data_path` is the one volume. World, settings made in the game and, if possible, the downloaded game must be in it, or they are lost whenever settings change.
5. **Files.** If the image has no env vars for a setting, `setup` writes it to the game's config before each start. It must work on the first start and every later one, for any value (quotes, spaces, `$`, `&`, `/`), and when a setting is emptied again.
6. **Resources.** What the game really uses, with some room; both `memory_request` and `memory_limit`. `storage` if the installed game and its worlds need more than about 5 GB.
7. **Try it for real:** `./try-game.sh <game type> --restart`, then again with `--set` for a few settings, and look with `--exec` or the log whether the game took them over.
8. **Icon (optional).** A square PNG of about 96 pixels, or an SVG, at `frontend/src/assets/games/<game type>.png`. Use the game's own, from Steam or its website. Icons belong to the games' owners.

Games that can't be downloaded without an account that owns them get fields for the Steam login and a `note` that says so.
