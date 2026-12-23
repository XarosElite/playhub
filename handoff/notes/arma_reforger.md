# Arma Reforger (`arma_reforger`) handoff notes

STATUS: READY TO TEST. The game was never started. Test plan: scratchpad/tests/arma_reforger.json (2 runs, about 10.4 GB each; not listed in the server browser).

- Image ghcr.io/gameservermanagers/gameserver:armar (1.05 GB, kept), Steam app 1874900, anonymous. Download 9.3 GB, installed 12 GB (api.steamcmd.net).
- Ports, UDP: game 2001, query 17777 (a2s), both set to their public numbers. RCON is removed from the config.
- Config: /data/serverfiles/armarserver_config.json, written with jq (in the image). The game checks it strictly. Saves and mods: /data/serverfiles/profiles/server.
- The official wiki blocks automated reads. Keys, limits and scenario IDs come from github.com/nick100lay/arma-reforger-server-config-utils (checked by its author against server 1.8.0.13), github.com/acemod/docker-reforger (launch_config.py) and xgamingserver.com.
- serverMinGrassDistance 0 is rejected by the game, so the key is left out then.
- Tested in the image, without the game: setup with defaults, awkward values, twice, emptied, bad scenario, broken/empty/missing file, owner's own keys kept.

Check in the test's log:
- "JSON is Valid", and no `Param "..."` line. The persistence block (game.gameProperties.persistence) is the least certain: two sources agree on it, a third only found the key names in the server.
- After the restart, that the saved game is loaded. acemod's README says this needs the start option -loadSessionSave; if so, add it with `extraparams` in `linuxgsm: config`.
- No "not supported type" for missionHeader. Memory use (4Gi/8Gi is a guess; LinuxGSM asks for 3 GB).

Doubts: the server finds its public address by itself, so players in the same LAN need a router with NAT loopback. Crossplay and BattlEye off together are untested.
