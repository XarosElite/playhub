# Counter-Strike: Source (`counter_strike_source`) handoff notes

Status: READY TO TEST. The game was never started.

- Image ghcr.io/gameservermanagers/gameserver:css (1.04 GB, built 2026-12-19). LinuxGSM name cssserver, Steam app 232330, anonymous. Game download 1.1 GB, installed 2.2 GB. Port: one UDP (public port = GAME_PORT). 47 settings.
- LinuxGSM settings used: port, defaultmap, maxplayers, gslt. The game's file is cstrike/cfg/cssserver.cfg, run at every map change.
- Setting names, defaults and limits were read from the ConVar constructors in the current server_srv.so and engine_srv.so (disassembled, not run), as are "0 is off" for hostage and early team kills. Map list and default rotation are from the installed files.
- LinuxGSM's server.cfg differs from the game's defaults (round 2 min, no spectators, map change when empty every 15 min). The yaml sets the game's own; the empty map change is 0.
- mapcyclefile and motdfile are looked up in cfg/ first (ValveSoftware/source-sdk-2013).
- RCON is off: it needs TCP, which isn't open. The game has no votes either (no vote issues in server_srv.so), and tickrate is fixed at 66, so neither is offered.
- setup was run twice in the image with quotes, $, &, / and then emptied: no duplicates, all values back.
- Doubts: with an empty login token the command line has "+sv_setsteamaccount" without a value (LinuxGSM's default); the game should then log in anonymously. Memory (512Mi/2Gi) is an estimate. A " in a value is removed.

Left: the test in scratchpad/tests/counter_strike_source.json.
