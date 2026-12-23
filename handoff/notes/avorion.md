# Avorion (`avorion`) handoff
Status: READY TO TEST

## Done
- Image ghcr.io/gameservermanagers/gameserver:av (LinuxGSM). Steam app 565060, anonymous download, 186 MB on disk.
- Game files read without starting it (strings and disassembly of AvorionServer: names and descriptions of all options). Copies and docker volume are removed again.
- Dry run OK. `setup` tested in the image: no server.ini, example server.ini, twice, awkward values, emptied again.
- `av/t/gen.py` + `av/t/run.sh`: test of `setup` in the image, without the game.

## Findings
- All settings are in <galaxy>/server.ini, a boost ini: no quotes, a repeated key is an error, only `;` at the start of a line is a comment. Example (2.3.1): GameServerManagers/Game-Server-Configs av/server.ini. Descriptions, limits: strings of the binary.
- LinuxGSM copies no config for Avorion; its fix_av starts the game with --init-folders-only when server.ini is missing. New galaxies made by `setup` get a random seed there.
- `--admin` is a list of strings (disassembly: as<vector<string>>), so it can be repeated; the ids end up in admin.xml as <admin name="" id=""/> (format from hosting guides). No longer listed ids are removed there by `setup`.
- Ports: game 27000 tcp+udp, query 27003, Steam query 27020, Steam 27021 (all udp). The binary warns that with another query port the server isn't found with "Join via IP", only in the server list. So listing is on by default, unlike the game's own default.
- Backups go to ~/.avorion/backups = /data/.avorion/backups, hourly.

## Left / doubts
- The test queue. Format of whitelist.txt (one SteamID64 per line, from hosting guides); whether the game listens on all four ports with Steam networking (else --unchecked); whether --query-port etc. are accepted as numbers this way.

## Final report
READY TO TEST. Ports 27000 tcp+udp, 27020, 27021, 27003 udp, all on the public numbers. 51 settings, about 1.3 GB download (image 1.04 GB). The game was never started. Seed and scenario only apply to a new galaxy.
- backups: pruned after 7 days by a cron job in setup (coordinator)
