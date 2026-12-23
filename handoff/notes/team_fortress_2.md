# Team Fortress 2 (`team_fortress_2`) handoff notes

Status: in progress. The game was never started.

- Image ghcr.io/gameservermanagers/gameserver:tf2 (1 GB, built 2026-12-19). LinuxGSM name tf2server, Steam app 232250, anonymous login. Download 10.8 GB, installed 14.5 GB (Steam depot sizes).
- LinuxGSM settings: port, defaultmap, maxplayers, gslt. Its cfg is /data/serverfiles/tf/cfg/tf2server.cfg, run at every map start.
- Settings checked in Valve's source: github.com/ValveSoftware/source-sdk-2013 (src/game/shared, src/game/server).
- tf_medieval only counts at the next map, so it goes on the command line, like the MOTD and map list file names.
- On Mannpower maps the map itself turns tf_powerup_mode on, so only write that setting when it is ticked.
- Mann vs. Machine quits unless maxplayers is 32.
- RCON is TCP on the game port, which is not published, so it is turned off.
