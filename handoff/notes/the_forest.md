# the_forest: the agent's final report

STATUS: READY TO TEST (the game itself was never started).
Files: /tmp/claude-1000/s/563019185463/scratchpad/wt/games/api/games/the_forest.yaml and /tmp/claude-1000/s/563019185463/scratchpad/tests/the_forest.json (2 runs).
Image: `jammsen/the-forest-dedicated-server:latest` (Wine 11, updated July 2026, 135k pulls, by far the most used one I found). It starts as root, then drops to uid 1000 with gosu. 2.75 GB unpacked, kept.
Ports, all UDP and set to their public numbers: game 27015, query 27016 (a2s status), steam 8766. Data is in /theforest (game, config, worlds, ban list).
Settings: 18. Download: about 2.1 GB (image 0.93 + game 1.15; the game is 1.7 GB installed).
Verified in the game's code: I decompiled the server's own DLLs. Every config key, default and limit, the difficulty names (including the undocumented HardSurvival) and the save paths come from there.
Verified by running: `setup` in the image with defaults, awkward values, the same again, then emptied. Values matched under a Python copy of the game's config parser, and the image's own start checks passed. Dry run is OK.
Workaround: the image refuses to start without a Steam token, but the game's code logs on anonymously without one and saves worlds locally. So the token is optional and the image gets a dummy value. Upstream's README says a server without a token "can/will not save"; the code contradicts that, but no real save was tested.
Left out: "New" game mode (I expect it to start a new world at every restart; use an empty save slot instead) and enemies in creative mode (servers always start in standard mode).
Check in the test: "Connected to Steam" without a token; VAC under Wine (run 2); whether the steam port is really opened (`--unchecked steam`, but /proc/net/udp is printed); memory, as 3Gi/6Gi is a guess from upstream's "4 GB minimum, 8 GB recommended".
Doubts: I found no save on shutdown in the code, only at the interval (15 minutes or more) and when the last player leaves; the form says so. The image runs `chown -R` on /home/steam and the volume at each start: it took minutes on this busy disk, and would stop the container on NFS with root_squash. Each start also validates the game through Steam, so it needs internet.

Solved (12-23, reproduced and checked by hand on the real server): the queue run stopped with exit code 0 because the image starts the game right after the virtual screen. On a busy disk the screen isn't up yet: "Failed to create batch mode window". setup now starts the screen and waits for it. With a screen, the image's `winecfg` and a plain `wineboot` wait for a click, so setup makes the Wine folder itself without Mono. Fresh start: "Dedicated Server Running", "Game autosave started".
