# Left 4 Dead 2 (`left_4_dead_2`) handoff notes

Status: READY TO TEST. The game was never started. Yaml and test plan (scratchpad/tests/left_4_dead_2.json) are written.

- Image ghcr.io/gameservermanagers/gameserver:l4d2 (1.04 GB, built 2026-12-19). LinuxGSM name l4d2server, Steam app 222860, anonymous. Download 4.7 GB, installed 9.8 GB (Steam app info).
- SteamCMD can answer "Invalid platform" for this app on Linux. LinuxGSM's core_dl.sh then downloads the Windows version first. Not tried here.
- UDP 27015 only, moved to the public port with port_env. RCON is TCP on the same number, not published, and its password is emptied.
- Cvar names, defaults, cheat flags and users were read from server_srv.so and engine_srv.so (disassembly).
- l4d2server.cfg runs at every map. It runs cfg/playhub.cfg, written at every start. The map command resets z_, sb_, survivor_ and director_ cvars, so the difficulty is given as an option of the map command: `+map <map> <mode> <difficulty>`. motdfile and mp_roundlimit are read before the cfg runs, so they are on the command line.
- The game fixes maxplayers at 18 and the number of people at 4 or 8 per mode (gamemodes.txt), so there is no Max Players field.
- Modes set cvars of their own. Settings that would undo those are only written when switched on or filled in.
- Modes, names and maps per mode are from scripts/gamemodes.txt, modes/*.txt and missions/*.txt in update/pak01.
- Most other gameplay cvars are cheats: refused without sv_cheats 1. They are in the section Cheats.
- Workshop: LinuxGSM's workshopmods, installed by its update at every start. Downloading item 3815658696 without an account worked in the image.
- sv_allow_lobby_connect_only is 0 (the game's default is 1), or nobody could join by address.

Tested in the image without the game: LinuxGSM config and setup with defaults, awkward values twice, values emptied. 770 combinations of mode, campaign and chapter give a map that exists and is listed for that mode.
Left: the real test. Check that the start options and cvars are taken over.
Doubts: memory (768Mi to 3Gi) is an estimate. Loading a Workshop campaign through CUSTOM_MAP was not tried. A lobby brings its own map, mode and difficulty.

Final report: 54 settings, about 5.8 GB to download (image 1.04 GB, game 4.7 GB), volume 25 GB.

Real run 1 (12-23): installed, then stopped with exit code 0. `set --` in the setup replaced the arguments of the entrypoint (only Eco does that on purpose). Fixed, runs again in the queue. Never use `set --` outside a function or ( ) in a setup script.

Real runs (12-23), then checked by hand with our setup on a real server:
- The console refuses most match settings as "Unknown command" (hidden by the game, cheats on or not), and `script` in a cfg is a cheat. They are now set by scripts/vscripts/playhub.nut, which mapspawn_addon.nut runs at every map. 45 of 45 values read back right in Versus, cheats off. So the old section Cheats is gone: those settings don't need cheats.
- Convars.SetValue(name, 0) with a number does nothing if the value is 0.3, so values are given as text.
- `+map <map> <mode> <difficulty>` on the command line loses mode and difficulty. `+exec playhub_start.cfg` with the same map command keeps them (8 places in Versus).
- With a password or sv_cheats 1 the game answers no status query at all. So PlayHub shows no players then; the field descriptions say so.

- srcds_run adds `+map <first map>` if it sees no +map, which replaced our start file's map and mode in the real run. `-nodefaultmap` stops that (12-23). My hand test had started srcds_linux directly and missed it.
- 12-24: with -nodefaultmap both real runs are right: Versus on the chosen map, Hard, 8 places.
