# dont_starve_together: the agent's final report

STATUS: tested for real in offline mode on 12-24, both runs OK. Open: with a real Klei token (listing, joining over the internet).
IMAGE: ghcr.io/gameservermanagers/gameserver:dst (1.1 GB). File: /tmp/claude-1000/s/563019185463/scratchpad/wt/games/api/games/dont_starve_together.yaml
PORTS: 10999/udp (above ground) and 10998/udp (caves). Both listen on their public port. No admin ports, no status query.
SETTINGS: 55, including the required password field CLUSTER_TOKEN. The field and the note say where to get it: accounts.klei.com, Add New Server.
DOWNLOAD: about 3.1 GB for the game (4.6 GB installed) plus the image. Memory 2Gi request / 4Gi limit is my estimate, not measured.
VERIFIED: World setting names were checked against the game's own Lua files (fetched anonymously from Steam). Most cluster.ini keys were found in the server binary, the rest come from LinuxGSM's template. The dry run passes. `setup` ran twice in the image with awkward values, then with them emptied again. Start and Ctrl+C stop of both worlds worked in tmux with a fake game binary, with and without caves.
TEST PLAN: tests/dont_starve_together.json has "runs": []. Instead run `python3 /tmp/claude-1000/s/563019185463/scratchpad/dst/try_offline.py` when the queue is free. It does two runs through try.py on ports 10998/10999, using the same yaml plus `offline_cluster=true`. Only its --dry-run was tried; that offline mode needs no token comes from guides, and its --ready log pattern is a guess.
DOUBTS: (1) LinuxGSM runs only one process, so `setup` writes bin/playhub-start.sh, which also runs the caves; this is the part most in need of a real run. (2) Still untested even after the offline run: Klei login, server list, joining from outside, moving between worlds through the public ports.
(3) Mods run with default options only. No whitelist field: a wiki reports that only its last ID works. "New World" settings only affect a newly created world; the "World" number starts another and keeps the old.
SHARED CODE, from reading the scripts, not reproduced: the image's hourly update runs from cron, which normally lacks the container's env. After an update, LinuxGSM games using `${GAME_PORT}` and the like in `linuxgsm: config` (quake3, ark_survival_evolved) could restart with empty values. This yaml avoids it by using no env there.

12-24, offline runs: both worlds start and connect, ports 10998 and 10999, 1.8 GB memory, stop in 46 s, start again. Second run: play style, hounds, winter, event, world type, save slot 2 and the Workshop mod are in the game's log as set. World size is not logged.
