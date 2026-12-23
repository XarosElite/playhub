# Team Fortress 2 (`team_fortress_2`) handoff notes

Status: READY TO TEST. The game was never started or downloaded.

- Image ghcr.io/gameservermanagers/gameserver:tf2 (1 GB, built 2026-12-19). LinuxGSM name tf2server, Steam app 232250, anonymous login. Download 10.8 GB, installed 14.5 GB (Steam depot sizes).
- LinuxGSM settings: port, defaultmap, maxplayers, gslt. Its cfg is /data/serverfiles/tf/cfg/tf2server.cfg, run at every map start.
- Settings checked in Valve's source: github.com/ValveSoftware/source-sdk-2013 (src/game/shared, src/game/server).
- tf_medieval only counts at the next map, so it goes on the command line, like the MOTD and map list file names.
- On Mannpower maps the map itself turns tf_powerup_mode on, so only write that setting when it is ticked.
- Mann vs. Machine quits unless maxplayers is 32.
- RCON is TCP on the game port, which is not published, so it is turned off.
- Setup writes tf/cfg/playhub.cfg and adds one `exec playhub.cfg` line to tf2server.cfg.
- Checked: dry run (default and 29 changed settings), setup run twice in the image with awkward and with emptied values, the resulting launch line. Engine settings (hostname, sv_*) were only checked by name in Counter-Strike: Source's engine file.
- Test plan: scratchpad/tests/team_fortress_2.json. Run 2 also changes to an mvm map and to a normal one.

To look at in the test logs: is tf_medieval 1 and the MOTD file set on the first map (given at launch); do the mvm map and Mannpower mode work; which maps have .nav files (bots); real memory use (limits are a guess: 1Gi/3Gi); Workshop maps were not tried.
Not the game's defaults: 30 minutes per map (game: no limit), voting for a map change on, Mann vs. Machine starts with 1 player (game: 3).
- mp_waitingforplayers_time was refused as an unknown command (hidden by the game), so that setting is gone.
