# core_keeper (Core Keeper), LinuxGSM image `ck`
Rules: scratchpad/BRIEF.md. Owned files: api/games/core_keeper.yaml, scratchpad/tests/core_keeper.json, this note.

## Status: in progress, no yaml yet
Done: read brief, README, config.py, lib scripts; pulled image; read LinuxGSM's ck config and modules.
Running: container playhub-itest-core_keeper-dl installs the server files (not the game start) into docker volume
playhub-itest-core_keeper, to read the official README. Remove both at the end.

## Findings
- LinuxGSM startparameters (config-default/config-lgsm/ckserver/_default.cfg): `-batchmode -ip -port -datapath ${servercfgdir} -logfile`, runs `xvfb-run -a ./CoreKeeperServer`. Default port is 1234.
- servercfgdir = /data/serverfiles/gamedata/ckserver, file ServerConfig.json (Game-Server-Configs/ck): gameId, world, worldName, worldSeed, maxNumberPlayers, maxNumberPacketsSentPerFrame.
- With -port: direct connect, needs the UDP port. Without: Steam relay by Game ID, no port. (README of escapingnetwork/core-keeper-dedicated)
- More arguments, from that image's compile-parameters.sh: -world -worldname -worldseed -hashedworldseed -worldmode (0 normal,1 hard,2 creative,4 casual) -gameid -maxplayers -season (0-7) -password (max 28 chars, random one if left out) -activatecontent -activateallcontent -allowonlyplatform (1 Steam,2 Epic,3 Microsoft,4 GOG; only with -port).
- Password, port and ip only work as arguments, not in ServerConfig.json (search results, not yet checked).

## Left
Check the arguments in the official README in serverfiles; write yaml; test setup (twice, awkward and emptied values); dry run; tests json; clean up.

## Doubts
- Empty password gives a random one, so an "open" server may not be possible with direct connect.
- LinuxGSM guesses queryport = port+1; unclear if the game answers a2s.
## Update 2 (official ARGUMENTS.txt/README.txt in serverfiles + decompiled Pug.Other.dll, sources in scratchpad/ck/*.cs)
- ServerConfig.json (class ServerPrefsData): gameId, password, world, worldName, worldSeed (string), hashedWorldSeed, maxNumberPlayers, maxNumberPacketsSentPerFrame, networkSendRate, worldMode (int 0,1,2,4), guestMode, seasonOverride (-1 = by date). Contrary to the web, password and season do work there. So: fill it with jq, only -port and -ip as arguments.
- Not in the JSON: -activatecontent, -activateallcontent, -allowonlyplatform.
- The first player to join becomes owner while the admin list file is empty; offer admin Steam IDs.
- Server is 0.6 GB.

## Update 3: yaml written (api/games/core_keeper.yaml). Left: test setup in the image, tests json, clean-up (volume, containers, image sdk:8.0). Query port = game port + 1 (SteamPlatform.cs InitializeServer).

## Final: READY TO TEST (game never started yet)
setup tested in the image: twice, awkward values, emptied values, admin removed, damaged files. tests/core_keeper.json written. Clean-up done.
Check in the test log: does `-logfile -` show the game's log; does the A2S status answer on the query port; does Ctrl+C (LinuxGSM stopmode 2) save the world; memory use (2Gi/6Gi is an estimate); ServerConfig.json still has our values.
Left out: mods (need a mod.io API key), world generation parameters (only as a file copied from the game: worldgenparams), hashed seed.
