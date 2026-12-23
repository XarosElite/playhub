# enshrouded: the agent's final report

STATUS: READY TO TEST (game never started)
Files: /tmp/claude-1000/s/563019185463/scratchpad/wt/games/api/games/enshrouded.yaml and /tmp/claude-1000/s/563019185463/scratchpad/tests/enshrouded.json (2 runs)
Image: indifferentbroccoli/enshrouded-server-docker:latest (2 GB, last commit 2026-12-16). Runs the Windows server with Proton GE, no privileged mode or host network. Not removed, as it is under 5 GB.
Ports: one, 15637/udp, `port_env: QUERY_PORT`, status a2s. The game's readme and default config list no other port.
Settings: 54 (4 common, 50 own; 37 of them are the game's full difficulty list). More than the usual 10-40, easy to trim.
Download: about 6 GB (game 3.6 GB compressed, 8 GB on disk, plus the image). Resources: 6Gi request, 12Gi limit, 25Gi storage; the image's README says 8 GB RAM minimum, 16 recommended. The test runner caps it at 8Gi.
Verified: keys, limits, options and defaults come from enshrouded_server_readme.txt (v1.0.2.0), fetched from the Steam depot. The generated gameSettings equal its default JSON. Setup was run in the image: twice with identical output, awkward values, values emptied again, CRLF, a damaged file, bans kept. The image's own user group password check passed. Final dry run is fine.
Not verified: whether the game accepts the file, answers a2s on that port, runs under Proton with seccomp RuntimeDefault, saves on stop, and its real RAM use.
Design: the image only sets name, one password, port and slots, so GENERATE_SETTINGS=false and `setup` writes enshrouded_server.json. It replaces userGroups at every start; other keys such as bans stay. The game ignores gameSettings unless the preset is Custom, so "Default" is written as Custom; Relaxed, Hard and Survival ignore the detailed settings.
Doubts: (1) The readme contradicts itself on perkUpgradeRecyclingFactor (0.1 in the text, 0.5 in the default JSON); I used 0.5. (2) Players may place Flame Altars by default, unlike the game's Friend group, or nobody could without an admin password. (3) Guest and visitor passwords are dropped, with a log line, if there is no server password, as the server would refuse to start. Identical passwords only give a log warning. (4) Steam files are validated at every start, and the Proton prefix and a small Steamworks download are outside the volume, so restarts on NFS may be slow.
