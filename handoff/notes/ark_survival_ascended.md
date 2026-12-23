# ARK: Survival Ascended (`ark_survival_ascended`)

**Done:** `api/games/ark_survival_ascended.yaml` (written, dry-run passes) and the test plan `scratchpad/tests/ark_survival_ascended.json`. The real game has never been started.

**Image:** `mschnitzer/asa-linux-server` (about 435 MB unpacked). Its `/usr/bin/start_server` downloads steamcmd, GE-Proton 10-17 and app 2430930, and reads only `ASA_START_PARAMS`. Not chosen: `acekorneya/asa_server` (updated more often, but its compose file uses seccomp=unconfined, and its launcher splits server names at spaces), `sknnr` and `azixus` (not updated since 2025 and 2024).

**Findings**
- Game: 11.4 GB download, 14.7 GB installed (api.steamcmd.net, app 2430930). Memory about 13 GB per the image's README.
- Setting names come from https://ark.wiki.gg/wiki/Server_configuration (raw wikitext). A few are marked "Unknown" there for ASA.
- No Steam query, so `status_query: none`. One UDP port, set with `-port`.
- `setup` runs as root, writes the ini files, then the game runs as uid 25000. `/tmp/playhub-run` is the wrapper: on TERM it sends SaveWorld and DoExit over RCON on 127.0.0.1. RCON is not published.

**Checked with a fake start_server (no game):** ini files with awkward values, twice, then emptied again; start options; uid; both RCON commands arrive.

**Left / doubts**
- The stub's stop took 10 to 30 s with the machine at load 18 to 25, though DoExit arrived within 1 to 2 s. Being checked. Docker's limit is 30 s, Kubernetes' is 60 s.
- Real runs are capped at 8 GB here, so The Island may run out of memory.
- Unproven until a real run: the game reads SessionName and passwords from the ini, and its RCON answers the wrapper.
- `vm.max_map_count` is 1048576 on this machine. Nodes with a low value may crash the game (not verified).
