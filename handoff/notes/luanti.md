# Luanti (`luanti`) handoff

Status: yaml, setup and test plan written. The game itself was never started.

Image choice: `ghcr.io/luanti-org/luanti:5` (the project's own, 67 MB, Alpine, uid 30000, has curl/unzip/awk; tag 5 = 5.18.1 today). The LinuxGSM image (tag `luanti` exists, about 1 GB) downloads a third party's server build (github.com/rollerozxa/luantiserver) and only Minetest Game 5.8.0.

How it works (from the engine source 5.18.1 and the games' settingtypes.txt):
- The image has no game. `setup` downloads one, and mods, from ContentDB: content.luanti.org/packages/AUTHOR/NAME/download/?engine_version=X redirects to .../releases/ID/download/, so no JSON is needed. `.playhub` in each folder holds the installed release; folders without it are the owner's and are left alone.
- Worlds are in worlds/GAME/WORLD, as a world only works with its own game. Mods in WORLD/worldmods load without enabling them.
- minetest.conf is kept, as /set in the game writes to it. Only PlayHub's keys are replaced, and removed when emptied. Empty means the game's own value (its own minetest.conf counts below ours).
- `name` makes a player admin, but whoever first joins with it picks its password. So a small mod, worldmods/playhub_admin, sets the password at each start, and there is no admin without one.
- With default_password set, the client only accepts Login, not Register (clientpackethandler.cpp).

Tested in the image without the game: see the end. Test plan: tests/luanti.json.
Doubts: volume must be writable by uid 30000 on Kubernetes (no fsGroup in shared code). Mods' dependencies are not downloaded, the form says to list them. Memory (512Mi/2Gi) is an estimate.

Final report: READY TO TEST. 47 settings, port 30000/udp (listens on the public one), about 0.2 GB to download for both runs.
Verified in the image without starting the game: setup on first and later starts, awkward values, emptied values, odd blocks in minetest.conf, mods added and removed, an own mod folder kept, and all ten games download and are found by `luantiserver --gameid list`.
Not verified: a real start, the admin password mod, and joining with a client.
After the pause: reread BRIEF.md, nothing had to change. Dry runs of both test plan runs pass. No containers, volumes or processes left.
