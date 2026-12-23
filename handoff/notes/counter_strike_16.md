# Counter-Strike 1.6 (`counter_strike_16`) handoff notes

Status: READY TO TEST. api/games/counter_strike_16.yaml and scratchpad/tests/counter_strike_16.json are written. The game was never started.

## Findings
- Image ghcr.io/gameservermanagers/gameserver:cs (1.04 GB, built 2026-12-19). LinuxGSM name csserver, Steam app 90 with mod cstrike, anonymous login. Installed without starting: works, 931 MB.
- LinuxGSM settings (config-lgsm/csserver/_default.cfg): port, defaultmap, maxplayers. The game's file is /data/serverfiles/cstrike/csserver.cfg.
- Every cvar in `setup` is present in the installed engine_i486.so or cstrike/dlls/cs.so. The defaults, limits and meanings come from the open rebuilds of
  the game (ReGameDLL_CS game.cpp, multiplay_gamerules.cpp, observer.cpp; ReHLDS sv_main.cpp), not from the original binaries. mp_timelimit 20 is LinuxGSM's and Valve's server.cfg.
- First Map is a list of the 25 cstrike maps in the install. Unknown maps in the rotation are skipped by the game.
- Message and rotation go to motd_playhub.txt and mapcycle_playhub.txt, chosen with motdfile and mapcyclefile; emptied means the game's own files.
- A `"` can't be written inside a value, so it is removed, also from passwords.
- `setup` tested in the image: twice gives the same file, awkward values, then emptied; the owner's own lines stay.

## Doubts, for the real test
- That the 32-bit server starts in this Ubuntu 26.04 image, that the status query answers, and memory (384Mi/1Gi is a guess).
- RCON shares the game's UDP port and can't be split off. It is off unless a password is set.
- No bots, no Metamod or AMX Mod X.

## Final report
READY TO TEST. Port 27015/udp (follows the public port), 39 settings, about 2 GB with the image. Rechecked against the newer brief: nothing here works
around shared code. No containers or processes left. Next: the real test from the queue.
