# Left 4 Dead (`left_4_dead`) handoff notes

Status: in progress, game not started.

- Image ghcr.io/gameservermanagers/gameserver:l4d (LinuxGSM name l4dserver, Steam app 222840, anonymous).
- LinuxGSM settings: port, clientport, defaultmap, maxplayers. Game settings: /data/serverfiles/left4dead/cfg/server.cfg.
- Cvars are checked against server.so/engine.so, fetched with DepotDownloader into scratchpad/l4dwork/dl.

Left: yaml, dry run, setup test, scratchpad/tests/left_4_dead.json, remove scratchpad/l4dwork.
