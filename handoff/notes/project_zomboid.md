# project_zomboid: the agent's final report

STATUS: READY TO TEST. The game was never started: my one try.py run only waited for RAM and I stopped it.
Files: /tmp/claude-1000/s/563019185463/scratchpad/wt/games/api/games/project_zomboid.yaml and /tmp/claude-1000/s/563019185463/scratchpad/tests/project_zomboid.json (2 runs, 2400 s timeouts).
Image: indifferentbroccoli/projectzomboid-server-docker (the named one, built 2026-12-07). Its scripts are slightly older than the GitHub repo, so I worked from the image's own.
Ports: 16261/udp (DEFAULT_PORT) and 16262/udp (UDP_PORT), both listening on the public port numbers. Status is a2s on the first; I have not confirmed that it answers.
Settings: 58, above the usual 10-40. Trim the loot or zombie ones if that is too many.
Size: about 2.1 GB game download plus a 0.25 GB image, 7.5 GB installed. RAM is not measured: 6 GB Java heap in an 8Gi limit is my estimate, so check the memory line in the test.
Verified: the dry run passes. Setting names, ranges and defaults come from the current public build's decompiled jar and its Lua and translation files. The setup script ran in the image 5 times (defaults, awkward values, then emptied again) and wrote the right ini. The sandbox file loads in plain Lua 5.1 with the right values, both new and on top of a full table.
From the code only, for the test to confirm: the game completes a partial sandbox file with the Apocalypse defaults, rewrites it, and applies it again at each start of an existing world.
Behaviour: the setup sets UPnP=false so the server won't open ports on the owner's router. It makes a random RCON password at each start because the image saves over RCON on stop; RCON (27015/tcp) is not published, but it does listen inside the container.
An empty admin password becomes a random one instead of the image's "admin". A set one is applied at every start, and is visible in the process arguments.
Limits: an emptied welcome message or seed keeps its old value. In-game changes to settings on the form are overwritten at the next start. Every start re-checks and updates the 7.5 GB of files, which may be slow on NFS.
Left out: AUTO_MOD_UPDATE, because it stops the server and needs a container restart policy (I saw none in the Docker backend); SERVER_BRANCH, because Steam lists only public and pre-release.
