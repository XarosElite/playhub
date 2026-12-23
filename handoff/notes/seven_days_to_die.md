# seven_days_to_die: the agent's final report

STATUS: READY TO TEST. The game has not been started. Files: /tmp/claude-1000/s/563019185463/scratchpad/wt/games/api/games/seven_days_to_die.yaml and /tmp/claude-1000/s/563019185463/scratchpad/tests/seven_days_to_die.json (2 runs).
Image: ghcr.io/gameservermanagers/gameserver:sdtd. Settings: 57. Size: 13.9 GB game download (17.1 GB on disk) plus a 1.0 GB image (unpacked), right at the 15 GB limit, and each run downloads the game again. Resources: 6Gi request, 12Gi limit, 40Gi storage; these are estimates, no RAM was measured, and try.py caps it at 8Gi.
Ports: game port TCP+UDP (GAME_PORT, also a2s), +1 UDP, +2 UDP (players connect here; the game always uses its port + 2).
CHECK BEFORE QUEUEING: I found nothing in the game's code that opens +1; it only announces it. It is listed because public ports are handed out in a row. If nothing listens there, try_game.py waits out its timeout (90 min, then 2 h) and fails although the game works. Let it ignore the port named `steam`, or watch the log.
Version 3 of the game dropped the difficulty, day length, loot and blood moon properties for one "SandboxCode". `setup` builds that code from the form; I took the format, preset codes and allowed values from the game's own files (decompiled Assembly-CSharp). A game update could change them. Players can also paste their own code.
The game quits on unknown properties, so `setup` rebuilds sdtdserver.xml from the game's current serverconfig.xml at each start and keeps values the owner changed.
Verified: final dry run OK. Setup ran against the real config inside the image: awkward values, emptied admin list, repeat run, and codes decoded back correctly. The six difficulty presets, invalid codes and strict repeat-run equality were checked only with the host's shell.
Telnet stays on because LinuxGSM needs it to stop the game cleanly. The password is forced empty, which per the game's code binds it to 127.0.0.1:8081. The web dashboard is forced off. Run 1 prints the listening addresses to confirm.
Not proven: a2s answer, clean stop, random world generation within 8Gi (run 2 uses one), and admins/saves in /data/.local/share/7DaysToDie. Crossplay needs at most 8 players (stated in the form).
Leftover: mcr.microsoft.com/dotnet/sdk:8.0, which I pulled, is still there because the_forest's container was using it; remove it at the end.
