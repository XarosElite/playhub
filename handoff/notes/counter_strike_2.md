# counter_strike_2: the agent's final report

STATUS: in the test queue since 12-24 (60 GB download).
Image: joedwards32/cs2:latest (updated 2026-12-20, 3.5 GB on disk, kept). User 1000, data in /home/steam/cs2-dedicated. Its entry.sh equals steamrt4/etc/entry.sh in github.com/joedwards32/CS2.
Port: game UDP only, the game listens on the public number. RCON uses the same number over TCP, is not published and gets a random password at every start.
Settings: 48. Download about 58-60 GB, installed about 72 GB (depot manifests of 2026-12-17).
Sources: setting names, defaults, mode configs, mode numbers, map groups and shipped maps are from github.com/SteamDatabase/GameTracking-CS2.
Verified: dry run; setup plus the image's own entry.sh, with stand-ins for SteamCMD and the game and the real mode configs, three starts on one volume (defaults, awkward values, emptied again); stopping took 5 seconds.
How it works: entry.sh passes env values unescaped through sed and eval, so names, passwords and rules go in playhub_server.cfg and playhub_match.cfg. They are run from server.cfg and gamemode_*_server.cfg. For Retakes and Rush the line is added to the game's own mode config, by the image's pre.sh hook.
Left / doubts, for a test on a machine with 100 GB free:
- whether the game takes the cfg values over, also sv_password from a cfg file, Retakes, Rush and the map vote
- whether internet players really are refused without a login token (from guides and a log line quoted from Valve's wiki)
- memory: request 2Gi is the image's stated minimum, limit 6Gi is a guess
- the image runs as user 1000 and Kubernetes sets no fsGroup, so the volume must be writable for that user
- CSTV is left out, because it would need a second public port that is unused by default

12-24, real run (67 GB on disk, 0.8 GB memory when empty): installs in 20 minutes, stops in 2 s, starts again. Printed from gamemode_casual_server.cfg, the game has every value of the test plan (23 settings), map and player limit are right. Not seen: joining, Workshop maps, the other modes.
