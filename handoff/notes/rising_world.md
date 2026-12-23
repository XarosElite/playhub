# Rising World (`rising_world`) handoff notes

Status: researching, no yaml yet.

## Findings
- Image ghcr.io/gameservermanagers/gameserver:rw pulled (1.76 GB). Steam app 339010, anonymous, 0.7 GB download, 2.6 GB installed (api.steamcmd.net).
- LinuxGSM uses Steam branch `unity`, now labelled "Do not use"; same build as public today. Plan: branch="".
- Settings: /data/serverfiles/server.properties (Key=Value, True/False). Port 4255 TCP+UDP (Server_Port), web server/query on port-1 (LinuxGSM info_game).
- Example config: Game-Server-Configs/main/rw/server.properties is from game 0.6.7.2, current is 0.9.x, so keys must be checked in the installed game.

## Left
- Install the game without starting it (container playhub-itest-rising_world-dl, data in scratchpad/rw/data), read keys; yaml, setup test, dry run, test plan.
