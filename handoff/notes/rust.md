# rust: the agent's final report

STATUS: READY TO TEST. The real game has not been started; my queued run was stopped before any container existed.
Image: indifferentbroccoli/rust-server-docker:latest (pushed 2026-11-30, 315 MB on disk, kept). File: /tmp/claude-1000/s/563019185463/scratchpad/wt/games/api/games/rust.yaml
Ports: game UDP, query UDP (a2s), Rust+ app TCP; the game listens on the public numbers. The published image uses one number for query (UDP) and RCON (TCP), so the query port's env is RCON_PORT. RCON is set to 127.0.0.1 with a random password per start, and its TCP port is not published.
Settings: 43. Download: about 1.5 GB of game plus the image, 5-6 GB installed. RAM not measured: request 6Gi, limit 16Gi (Facepunch says 12 GB); the tests use maps of 1000-1500 to fit the 8Gi cap.
Verified without the game: dry run OK. Setting names, most defaults, config order and argument quoting were read from the current server DLLs. Setup script run repeatedly in the image with awkward and emptied values. The image's start and stop scripts were run with a stand-in game and, for stopping, a fake RCON client. Oxide download unpacks completely.
Workaround to review: setup patches one line of the image's start.sh. Unpatched, the container kept running after the stand-in game exited, so a crash would never restart it. If a new image changes that line, the patch silently does nothing.
The image's MAX_TEAM_SIZE does nothing in the current game, so team size and most other settings go into server.cfg. Owners can add lines below PlayHub's block, but start arguments (name, decay, tags etc.) win.
Limits: I found no server password setting in the game, and the name field says anyone can join. Changing map size or seed starts a new map; the monthly update does too (from general knowledge, not checked).
Doubts for the real run: whether the game takes over the server.cfg values, whether Oxide matches the current game build, and whether save plus quit fits the 30 s stop limit on big maps. Every start revalidates the whole install, which may be slow on NFS, and the image's chown fails on NFS with root squash.
Test plan: /tmp/claude-1000/s/563019185463/scratchpad/tests/rust.json (2 runs). I did not add rust to tests/READY, since the brief doesn't mention that file.
