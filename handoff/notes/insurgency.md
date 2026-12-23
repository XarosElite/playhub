# Insurgency (2014) (`insurgency`) handoff notes

Status: READY TO TEST. The game was never started.

- Image ghcr.io/gameservermanagers/gameserver:ins (1.04 GB, built 2026-12-19). LinuxGSM name insserver, Steam app 237410, anonymous. Download 4.9 GB, installed 9.4 GB (Steam manifest). One port: 27015/udp. 53 settings.
- Settings, defaults and limits were read from the game's own server_srv.so and engine_srv.so, and its cfg, mapcycle and playlist files (fetched with DepotDownloader, only those files).
- Order, from the disassembly: insserver.cfg runs at every map. At game start server_<mode>.cfg runs INSTEAD of default_server_<mode>.cfg, so ours first runs the default file.
- mp_theater_override is read before insserver.cfg on the first map, so it is on the command line too.
- Coop: enemies = min(wanted, maxplayers - mp_coop_lobbysize). So maxplayers = players + bots, at least 32, at most 49 (the game's limit).
- LinuxGSM's config has a "map" line (would reload at every map) and sv_playlist "nwi/coop" (needs 24 slots, forces gear and supply). Both are removed; the default playlist is "custom", which forces nothing.
- Setup tested in the image, without the game: twice, with quotes, $, &, /, emptied again, and all 14 modes by day and night (every map in the rotation exists).

Doubts:
- Whether the mode's file runs before a player joins; the test plan runs it by hand.
- Workshop items are untested. sv_workshop_enabled is only set in the cfg.
- The official playlists force sv_battleye 1, and the Linux server ships no BattlEye files.
- The players' list shows the slots with bots (34 by default), not Max Players.

## Final report
READY TO TEST. Left: the two runs in scratchpad/tests/insurgency.json. Check in the log that the values in playhub.cfg and server_<mode>.cfg are taken over, that no "Unknown command" follows them, and the memory use (1Gi request and 3Gi limit are estimates).
