# windrose: notes (in progress)
- Image indifferentbroccoli/windrose-server-docker:latest (4.7 GB unpacked, Wine 11, runs init.sh as root then su steam). Scripts in the image = GitHub main.
- Game: Steam app 4129620, anonymous, 0.9 GB download, 3 GB on disk. Data: /home/steam/server-files.
- Direct connection (USE_DIRECT_CONNECTION=true) needs SERVER_PORT on TCP and UDP. Invite codes are the only alternative, not both.
- World settings are in WorldDescription.json (docs: https://playwindrose.com/dedicated-server-guide/), applied by R5WorldDescriptionUpdater.exe. File only exists after the first run, so plan: `setup` extends /home/steam/server/functions.sh.
- Alternative: official native Linux image windroseserver/windroseserver (same build, uid 1000, 2.2 GB, game included, volume R5/Saved).
- Found by running it: R5WorldDescriptionUpdater.exe copies WorldDescription.json into RocksDB_v2_Backups/Worlds/<id>/<id>_<version>_Latest.zip, from which the server loads at start. Fails without that zip.
- Windrose+ (opt-in mod, supported by the image): XP can only go up, or its build stops the server; so `setup` keeps the highest value. Switching it off must remove dwmapi.dll and its .pak.
- Written: api/games/windrose.yaml, tests/windrose.json (3 runs, third with Windrose+). Dry run fine. Testing `setup` with a stand-in for the game and the real updater.

## Final report
STATUS: READY TO TEST. The game itself was never started.
Image: indifferentbroccoli/windrose-server-docker:latest (Wine, 4.7 GB unpacked, kept). No privileged mode or host network. Runs as root, then as uid 1000.
Ports: one, 7777 on TCP and UDP, `port_env: SERVER_PORT`. Players use Direct Connection with address and port; invite codes can't be combined with it. No status query (none documented).
Settings: 22 (3 common, 19 own): world name, difficulty, 10 custom rules, save recovery, and the opt-in mod Windrose+ with 5 rates.
Download: about 2.5 GB (image 1.6, game 0.9; 3 GB on disk). Resources: 6Gi request, 16Gi limit, 20Gi storage. The developers say 8 GB RAM for 2 players, 16 for 10; the test runner caps it at 8Gi.
Verified: keys, ranges and defaults against the developers' server guide and the image's scripts. `setup` ran in the image through its real start scripts and the game's real R5WorldDescriptionUpdater.exe, with a stand-in for the game: first start, unchanged restart, awkward values, emptied values. Windrose+ really installed with all rates at 1; turning it off removes its DLL and .pak files. Dry run fine.
Not verified: that the game takes the settings over, when it opens the ports, real RAM use, seccomp, and Windrose+ building a .pak with other rates (run 3 covers that).
How it works: world settings only exist once the server has made and saved a world, so `setup` adds a function to the image's functions.sh that runs the server until the first backup, stops it, and applies them. If no backup appears in 10 minutes, they are applied at the next start.
Doubts: (1) The image's chown of its 1.4 GB Wine folder is skipped, as steam already owns it and it took minutes on this disk. (2) The image gives the first run 120 s to write its config, or it exits; a very busy disk could exceed that. (3) Windrose+ is third-party and fetched from GitHub; its web dashboard listens on 8780 inside the container, unpublished, with remote control off. XP can't be lowered again, so `setup` keeps the highest value used.
Fallback if Wine fails: the developers' own native Linux image windroseserver/windroseserver:latest (2.2 GB, uid 1000, game included, last pushed 2026-08-25, one day after the current Steam build). It wasn't run. It only updates when the image does.
Files: /tmp/claude-1000/s/563019185463/scratchpad/wt/games/api/games/windrose.yaml, /tmp/claude-1000/s/563019185463/scratchpad/tests/windrose.json (3 runs), /tmp/claude-1000/s/563019185463/scratchpad/wt/games/handoff/notes/windrose.md

Left to do: the queued test runs. In the zip the world settings are at AdditionalRecordFiles/WorldDescription.json.
