# Bellwright (`bellwright`) handoff notes

Status: image sources read, yaml not written yet.

## Findings (source: github.com/indifferentbroccoli/bellwright-server-docker, scripts/ and README)
- Image `indifferentbroccoli/bellwright-server-docker`: exists on GitHub, Windows server under Wine, user 1000, entrypoint `/home/steam/server/init.sh`. Pull from Docker Hub was still running when this was written.
- Data: `/data/server-files` (game, saves in `Bellwright/Saved/SaveGames`, mods in `Mods`, backups in `backup`). Game is Steam app 4664430, downloaded with DepotDownloader without a login.
- UDP ports: GAME_PORT 7777, QUERY_PORT 27015, PING_PORT 27265 (server browser). README: the server advertises its own ports, so public port = container port (use port_env / env).
- Env that start.sh really uses: SERVER_NAME, SERVER_PASSWORD, MAX_PLAYERS, SAVE_FILE, PLATFORM (default Crossplay), FPS_CAP (60), PAUSE_EMPTY ("false" adds -NoPauseWhenEmpty), MOD_IDS, BACKUPS_TO_KEEP, STEAM_BRANCH, UPDATE_ON_START. README and Dockerfile say WORLD_NAME, but the scripts read SAVE_FILE.
- World rules: `Bellwright/Saved/Config/WindowsServer/world-settings.json`, about 23 keys (table in the README). init.sh `sync_settings` merges it over the server's defaults and applies it through the admin port once the world is ready. So `setup` must write this JSON before the start.
- Admin port 27266 (MIST_ADMIN_PORT) is needed inside the container for that; never list it in `ports`. bw-admin.sh reads MIST_ADMIN_SECRET or /tmp/.mist_admin_secret.
- README asks for 8 GB RAM (16 recommended), 15 to 20 GB disk.

## Left to do
1. Compare the scripts in the published image with GitHub.
2. Find out who sets the admin secret if MIST_ADMIN_SECRET is unset (probably a random one from `setup`).
3. Write api/games/bellwright.yaml, dry run, test `setup` twice with awkward values.
4. Write scratchpad tests/bellwright.json. `docker rmi` the image only if over 5 GB.

## Doubts
- README's 8 GB minimum against this machine's 8 GB cap for tests.
- Is a2s answered on QUERY_PORT with Crossplay? Unknown.
