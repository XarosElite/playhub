# ARK: Survival Ascended (`ark_survival_ascended`)

**Done:** both real runs OK on 12-24 (The Island, 8 GB cap). Empty server: 5.5 GB memory, 17 GB disk, stops in 33 to 57 s (PlayHub allows 120), changed settings survive the game's own rewrite of the ini files. After that only memory_request went from 10Gi to 7Gi. Open: players, mods, other maps.

**Image:** `mschnitzer/asa-linux-server` (about 435 MB unpacked). Its `/usr/bin/start_server` downloads steamcmd, GE-Proton 10-17 and app 2430930, and reads only `ASA_START_PARAMS`. Not chosen: `acekorneya/asa_server` (updated more often, but its compose file uses seccomp=unconfined, and its launcher splits server names at spaces), `sknnr` and `azixus` (not updated since 2025 and 2024).

**Findings**
- Game: 11.4 GB download, 14.7 GB installed (api.steamcmd.net, app 2430930). Memory about 13 GB per the image's README.
- Setting names come from https://ark.wiki.gg/wiki/Server_configuration (raw wikitext). A few are marked "Unknown" there for ASA.
- No Steam query, so `status_query: none`. One UDP port, set with `-port`.
- `setup` runs as root, writes the ini files, then the game runs as uid 25000. `/tmp/playhub-run` is the wrapper: on TERM it sends SaveWorld and DoExit over RCON on 127.0.0.1. RCON is not published.

**Checked with a fake start_server (no game):** ini files with awkward values, twice, then emptied again; start options; uid; both RCON commands arrive.

**Left / doubts**
- Stop time: the fake server and wrapper ended 2 s after the signal; the 10 to 30 s seen around it was Docker on a loaded machine. How long the real game takes to save is unknown. Docker's limit is 30 s, Kubernetes' is 60 s.
- Real runs are capped at 8 GB here, so The Island may run out of memory.
- Unproven until a real run: the game reads SessionName and passwords from the ini, and its RCON answers the wrapper.
- `vm.max_map_count` is 1048576 on this machine. Nodes with a low value may crash the game (not verified).

**Report:** READY TO TEST. 55 settings, UDP 7777, about 12 GB download. Next step: run the test plan from the queue, then check that the ini values survive the game's own rewrite of the files.
