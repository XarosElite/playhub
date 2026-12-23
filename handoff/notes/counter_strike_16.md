# Counter-Strike 1.6 (`counter_strike_16`) handoff notes

Status: in progress. Nothing was started yet, only installed.

- Image ghcr.io/gameservermanagers/gameserver:cs (1.04 GB, built 2026-12-19). LinuxGSM name csserver, Steam app 90 with mod cstrike, anonymous.
- LinuxGSM settings: port, clientport, defaultmap, maxplayers. The game's file is /data/serverfiles/cstrike/csserver.cfg, run at every map change.
- GoldSrc has no escape for a double quote in a config value, so quotes are removed.
- Installing the game files (container playhub-itest-counter_strike_16-dl, folder scratchpad/cs16/data) to check cvars in cs.so and the engine.

Left: yaml, dry run, setup test, scratchpad/tests/counter_strike_16.json, remove container and scratchpad/cs16/data.
