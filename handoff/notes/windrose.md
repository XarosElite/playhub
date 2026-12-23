# windrose: notes (in progress)
- Image indifferentbroccoli/windrose-server-docker:latest (4.7 GB unpacked, Wine 11, runs init.sh as root then su steam). Scripts in the image = GitHub main.
- Game: Steam app 4129620, anonymous, 0.9 GB download, 3 GB on disk. Data: /home/steam/server-files.
- Direct connection (USE_DIRECT_CONNECTION=true) needs SERVER_PORT on TCP and UDP. Invite codes are the only alternative, not both.
- World settings are in WorldDescription.json (docs: https://playwindrose.com/dedicated-server-guide/), applied by R5WorldDescriptionUpdater.exe. File only exists after the first run, so plan: `setup` extends /home/steam/server/functions.sh.
- Alternative: official native Linux image windroseserver/windroseserver (same build, uid 1000, 2.2 GB, game included, volume R5/Saved).
- Found by running it: R5WorldDescriptionUpdater.exe copies WorldDescription.json into RocksDB_v2_Backups/Worlds/<id>/<id>_<version>_Latest.zip, from which the server loads at start. Fails without that zip.
- Windrose+ (opt-in mod, supported by the image): XP can only go up, or its build stops the server; so `setup` keeps the highest value. Switching it off must remove dwmapi.dll and its .pak.
- Written: api/games/windrose.yaml, tests/windrose.json (3 runs, third with Windrose+). Dry run fine. Testing `setup` with a stand-in for the game and the real updater.
