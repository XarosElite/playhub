# sons_of_the_forest: the agent's final report

STATUS: READY TO TEST (the game itself has not been started)
Image: `jammsen/sons-of-the-forest-dedicated-server:latest`. It has 256 stars and 151k pulls, was last built 2026-07-04 (Wine 11), and needs no privileged mode or host networking.
Ports (udp): game 8766, query 27016 (a2s), blobsync 9700. All three listen on their public port.
Settings: 38. They cover name, password, players, owners, save slot, game mode, world, autosave, idle speed, frame rates and 26 Custom mode settings.
Download: about 4.5 GB per first start (1 GB image, 3.4 GB game). Files: `/tmp/claude-1000/s/563019185463/scratchpad/wt/games/api/games/sons_of_the_forest.yaml` and `/tmp/claude-1000/s/563019185463/scratchpad/tests/sons_of_the_forest.json`.
Verified: the dry run passes. `setup` ran in the real image on first and later starts, with awkward values and with values emptied. The JSON parses with exact values, repeat runs give the same file, and the image's script is still valid after my patch.
Sources: keys and values come from the developer's Steam guide. PvP values (Off/Reduced/Normal) and `ReducedAmmoInContainers` come from the RunOnFlux/sotf-server-flux source, which says it measured them on the real server.
`setup` changes the image in two ways: a `sed` on `/scripts/servermanager.sh` stops the game with SIGINT, because RunOnFlux measured that this saves; the image sends SIGTERM. SteamCMD's depotcache is linked into the volume, because RunOnFlux saw updates fail after a container was recreated. Neither is tested with the game; run 1 follows the log, so look for "Autosave complete" at the stop.
RAM: RunOnFlux measured 6.4-6.6 GiB idle and 7.6 GiB with a Custom world. Request is 6656Mi, limit 12Gi. Run 2 uses a Custom world and may run out of memory under this machine's 8Gi cap; that would not be a yaml fault.
Doubts: Custom settings and game mode only apply when a world is created (the form says so). The guide's example values are used as defaults for tree regrowth, building damage and single-use containers. I assume all three ports open at start; if blobsync does not, add `--on-demand udp`.
Left out on purpose: SaveMode "New" (wipes the world at every start) and LanOnly (hides the server from the internet list). `dedicatedserver.cfg` and `ownerswhitelist.txt` are rewritten at every start, so hand edits are lost. If Steam is down the image stops after 3 failed updates, even with the game installed.

12-23: run 1 was fine, run 2 stopped with exit code 0 right after the install. Same image author and script as The Forest, where this was reproduced: the game quits if the virtual screen isn't up yet. Same fix here (setup starts the screen, waits for it and makes the Wine folder).
