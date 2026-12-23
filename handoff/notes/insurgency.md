# Insurgency (2014) (`insurgency`) handoff notes

Status: in progress. The game was never started.

- Image ghcr.io/gameservermanagers/gameserver:ins (1.04 GB, built 2026-12-19). LinuxGSM name insserver, Steam app 237410, anonymous.
- LinuxGSM settings: port, clientport, sourcetvport, defaultmap ("map mode"), maxplayers, tickrate, gslt. Game file: /data/serverfiles/insurgency/cfg/insserver.cfg.
- LinuxGSM's config has a "map" line in it that would run at every map start; the setup must remove it.

Left: yaml, dry run, setup test, scratchpad/tests/insurgency.json, remove scratchpad/inswork.
