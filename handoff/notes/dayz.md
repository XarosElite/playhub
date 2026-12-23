# DayZ (`dayz`) handoff notes
Status: written. Setup tested in the image with the real mission files (defaults, odd values, emptied values, second map, broken json). The game itself can't run here (needs a Steam login).

## Findings
- App 223350 has a Linux depot (223352). Sizes from api.steamcmd.net: 2.3 GB download, 5.9 GB installed.
- LinuxGSM: config is serverfiles/cfg/dayzserver.server.cfg, `workshopmods` is handled at UPDATE_ON_START (Workshop app 221100 needs an account that owns DayZ).
- Official mission files and cfggameplay.json: github.com/BohemiaInteractive/DayZ-Central-Economy
