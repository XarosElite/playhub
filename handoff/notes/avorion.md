# Avorion (`avorion`) handoff
Status: ports corrected after the first real run; second try running (`python3 scratchpad/av/both.py`, logs `scratchpad/av/run1.txt`, `run2.txt`). On HOLD in the shared queue.

## Done
- Image ghcr.io/gameservermanagers/gameserver:av (LinuxGSM). Steam app 565060, anonymous download, 186 MB on disk.
- Option names and descriptions come from the texts in the AvorionServer binary. `setup` tested in the image without the game (`scratchpad/av/t/gen.py`, `run.sh`).

## Networking (first real run, disassembly of the server's start, patch notes)
- With Steam networking (the game's default) players connect by the server's Steam ID through Steam. The server opens only the query port (own protocol, "Join via IP" and LAN) and the Steam query port (a2s, Steam's server list). Game port and Steam master port are never opened, so they are not in the yaml.
- Without Steam it listens on the game port (tcp+udp) and the query port. The binary calls that "deprecated and potentially UNSAFE ... HIGHLY discouraged": Steam IDs aren't verified (so admin and whitelist can be faked, my conclusion), no server list. Not used.
- If Steam can't be reached the game would fall back to that; forceSteam=true makes it stop instead.
- With a query port other than 27003 the binary warns: found in the server browser, not in "Join via IP". Patch notes 2.1 say custom ports were fixed there. Only a real client can tell. So the query port is the server's main port and listing is on.
- Networking.port is still announced through Steam; it gets the query port's number, so that it isn't another server's.

## Other findings
- server.ini is a boost ini: no quotes, a repeated key is an error, comments only with `;` at the start of a line.
- LinuxGSM evaluates every `startparameters=` line of common.cfg together a second time: with two such lines the admins were lost ("line 554 ... No such file or directory" in the first run). Now one line.
- LinuxGSM's fix_av runs the game with --init-folders-only when server.ini is missing.
- Hourly backups in /data/.avorion/backups; the coordinator's cron job in `setup` prunes them.

## Left / doubts
- Results of the two runs. Joining with a real client.
