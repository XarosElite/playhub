# openra: the agent's final report

STATUS: READY TO TEST.
Image ghcr.io/gameservermanagers/gameserver:orar (Ubuntu 24.04). Port 1234/tcp via GAME_PORT. 42 settings. About 0.5 GB of downloads (image, plus 44 to 55 MB per game).
Files: api/games/openra.yaml, scratchpad tests/openra.json (3 runs, one per game).

How it works
- LinuxGSM (update_openra.sh) only installs the Red Alert AppImage of the latest GitHub release, into serverfiles/openra. `setup` writes /data/playhub/openra.sh, which LinuxGSM runs as the server. For Tiberian Dawn and Dune 2000 it downloads the AppImage of the release in Red Alert's build.txt, also after an automatic update.
- Server settings are command line arguments (ServerSettings in OpenRA.Game/Settings.cs, release-20250330). The welcome message is support/motd.txt.
- OpenRA has no server settings for match options. Their defaults come from rules.yaml, added as last rules file in the mod's mod.yaml, on the server only. The server sends the options to the players (LobbyCommands.LoadMapSettings).
- Maps: names are looked up in the game's maps, numbers on resource.openra.net; both become hashes.

Verified (in the image, with the launch line replaced)
- `setup` and openra.sh, twice each, with defaults, awkward and emptied values, all three games, downloads included. OpenRA.Utility --resolved-rules shows the match options took effect.
- One earlier run started the real Tiberian Dawn server by mistake for a few minutes, with default settings. It loaded, and tried to register on OpenRA's public list, which refused because the port wasn't reachable. The container was removed.

For the test to show
- Red Alert and Dune 2000 starting, coming back after a restart, memory use (512Mi/1536Mi are estimates).
- With a real client: joining, and that match options from the server work without desync. Not tested; reasoned from the source.

Doubts
- A future release that renames a match option would stop the server from starting until rules.yaml is adapted. LinuxGSM installs new releases by itself, within the hour, and restarts the game for it.
- No player count (no a2s). The first player to join is the lobby's admin; there is no admin password.
