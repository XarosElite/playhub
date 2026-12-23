# Wurm Unlimited (`wurm_unlimited`) handoff notes
Status: in progress. The real game was never started.
- Image ghcr.io/gameservermanagers/gameserver:wurm (1.43 GB, built 2026-12-19). Steam app 402370.
- LinuxGSM passes everything as start parameters (start=Creative adminpwd=.. queryport=.. ...). World settings live in sqlite (serverfiles/<world>/sqlite/wurmlogin.db, table SERVERS).
- Next: install (not start) into scratchpad/wurm/data, read server.jar, write yaml, test setup, write tests/wurm_unlimited.json.
## Findings (from decompiled server.jar in scratchpad/wurm/src, install in scratchpad/wurm/data)
- LinuxGSM's auto-install fails (exit 1) after downloading: it copies server.cfg to "/server.cfg" (servercfgdir unset). Fix: set servercfgdir/servercfgfullpath in linuxgsm config.
- Ctrl+C (LinuxGSM stop) only closes the databases. Only the line "shutdown" on stdin saves the world (CommandReader, Server.shutDown). Needs a wrapper like hurtworld's.
- Settings: table SERVERS, row LOCAL=1, in serverfiles/<Creative|Adventure>/sqlite/wurmlogin.db; plus key/value table SERVERPROPERTIES (NPCS, ENDGAMEITEMS, SPYPREVENTION, NEWBIEFRIENDLY, ENABLE_PNP_PORT_FORWARD). Image has python3 with sqlite3.
- The two worlds have different defaults (skill gain 10/3...), and admins change them in game: empty fields should leave them alone.
- Ports: TCP game (externalport), UDP query (queryport), both must be <= 32767 (Short.valueOf). 8766 and RMI 7220/7221 not published.
