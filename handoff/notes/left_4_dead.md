# Left 4 Dead (`left_4_dead`) handoff notes

Status: READY TO TEST. The game was never started. Yaml and test plan (scratchpad/tests/left_4_dead.json) are written.

- Image ghcr.io/gameservermanagers/gameserver:l4d (LinuxGSM name l4dserver, Steam app 222840, anonymous; steamcmd starts the 8.76 GB download without problems).
- UDP 27015 only, moved to the public port with port_env. RCON is TCP on the same number, not published, and its password is emptied.
- Cvar names, defaults and cheat flags were read from the server's own server.so and engine.so (constructor calls in the disassembly).
- The game fixes maxplayers at 18 and the number of people at 4 (8 in Versus), so there is no Max Players field.
- server.cfg runs at every map. It runs cfg/playhub.cfg, written at every start. Map, mode, difficulty and motdfile are on the command line, so votes last.
- Most gameplay cvars are cheats: the game refuses them without sv_cheats 1. They are in the section Cheats.
- Map names per mode come from left4dead/missions/*.txt; all 105 combinations of mode, campaign and chapter give a map that exists and is listed for that mode.
- sv_allow_lobby_connect_only is 0 (the game's default is 1), or nobody could join by address.

Tested in the image without the game: LinuxGSM config, setup with defaults, awkward values twice, values emptied.
Left: the real test. Check there that the start options and cvars are taken over.
Doubts: region numbers are from Valve's general documentation, not from the server files. A lobby brings its own map, mode and difficulty.

Final report: 47 settings, about 9.8 GB to download (image 1.04 GB, game 8.76 GB), volume 20 GB, memory 512 MB to 2 GB (an estimate, not measured).

Correction (12-23, checked by hand on a real server): the first queue run was marked OK too early. 22 settings were refused as "Unknown command" (hidden by the game: survivor_limit, sv_allow_votes, ammo_* and so on, also as a start option), and Versus ran as Campaign, as the game drops the mode from +map on the command line. Those settings are gone (this game has no script language, unlike Left 4 Dead 2), and `+exec playhub_start.cfg` starts the map. Read back right: mode, difficulty, 8 places in Versus, name and all settings that need cheats.

- srcds_run adds `+map <first map>` if it sees no +map, which replaced our start file's map and mode in the real run. `-nodefaultmap` stops that (12-23). My hand test had started srcds_linux directly and missed it.
- 12-24: with -nodefaultmap both real runs are right: Versus on the chosen map, Hard, 8 places.
