# Counter-Strike: Source (`counter_strike_source`) handoff notes

Status: in progress. The game was not started, only its files downloaded.

- Image ghcr.io/gameservermanagers/gameserver:css (1.04 GB, built 2026-12-19). LinuxGSM name cssserver, Steam app 232330, anonymous. Download 1.1 GB, installed 2.3 GB (steamcmd app_info).
- LinuxGSM settings: port, clientport, sourcetvport, defaultmap, maxplayers, gslt. The game's file is /data/serverfiles/cstrike/cfg/cssserver.cfg, run at every map change.
- Files for checking cvars: container playhub-itest-counter_strike_source-dl, folder scratchpad/css-work/data.

Left: yaml, dry run, setup test, scratchpad/tests/counter_strike_source.json, remove container and scratchpad/css-work.
