# Left 4 Dead 2 (`left_4_dead_2`) handoff notes

Status: in progress, game not started.

- Image ghcr.io/gameservermanagers/gameserver:l4d2 (1.04 GB, built 2026-12-19). LinuxGSM name l4d2server, Steam app 222860, anonymous. Download 4.7 GB, installed 9.8 GB (steamcmd app info).
- Steam's Linux "Invalid platform" bug hits this app; LinuxGSM's core_dl.sh works around it (Windows download first, then Linux).
- LinuxGSM settings: port, clientport, defaultmap, maxplayers, workshopmods. Game settings: /data/serverfiles/left4dead2/cfg/l4d2server.cfg.
- Cvars are checked against server_srv.so/engine_srv.so, fetched with DepotDownloader into scratchpad/l4d2work/dl.

Left: yaml, dry run, setup test, scratchpad/tests/left_4_dead_2.json, remove scratchpad/l4d2work.
