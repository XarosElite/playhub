# Wurm Unlimited (`wurm_unlimited`) handoff notes
STATUS: READY TO TEST. The real game was never started. Files: api/games/wurm_unlimited.yaml, scratchpad/tests/wurm_unlimited.json.
Image ghcr.io/gameservermanagers/gameserver:wurm (1.4 GB, built 2026-12-19). Steam app 402370, anonymous, about 0.2 GB. Ports: TCP game (3724), UDP query (27016). 38 settings.

## Findings (decompiled server.jar in scratchpad/wurm/src; LinuxGSM's scripts)
- LinuxGSM's auto-install exits 1 because servercfgdir is unset ("cp /server.cfg: Permission denied"). Set in `linuxgsm: config`; then it exits 0.
- Settings: table SERVERS (row LOCAL=1) and SERVERPROPERTIES in serverfiles/<Creative|Adventure>/sqlite/wurmlogin.db. setup edits them with the image's python3.
  Empty fields keep the world's value; <world>/playhub.json remembers originals, so an emptied field goes back. HOTADELAY and MAXDEED are not used by the game: left out.
- Ctrl+C only closes the databases. The world is saved on the line "shutdown" on stdin (CommandReader, Server.shutDown): /data/playhub-run.sh does that.
- Bundled Java 8u172 would take 1/4 of the machine as heap: _JAVA_OPTIONS=-Xmx (MEMORY_MB).
- Public ports must be below 32768 (Short.valueOf on both). The default range 10000-10250 and NodePorts are fine.
- Adventure ships with three characters that have power 5 (Ceyer, Brightberry, Zampooklidin). Left alone.

## Verified, with a stand-in script for the game
- auto-install, setup repeated, awkward values, emptied values (database back to the original), game masters set and taken back, both worlds.
- LinuxGSM start and docker stop: Ctrl+C becomes "shutdown", exit 0 in 12 s.

## Doubts, only the real test can show
- That the launcher honours _JAVA_OPTIONS; memory (2Gi/8Gi is a guess); saving within 100 s; SQLite on NFS needs working file locks.
- The ready text "connected to steam" is printed by the server when Steam answers.
- Shared code: cron starts before the game does, so playhub-restart's monitor can run at boot (seen once in the stand-in run). LinuxGSM's monitor restarts a game whose query port doesn't answer for about 4 minutes. Not seen to restart by itself with health checks off, not ruled out.
