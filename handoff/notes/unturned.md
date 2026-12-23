# unturned (LinuxGSM `unt`)
Status: READY TO TEST. `api/games/unturned.yaml` (53 settings) passes the dry run.

Done: read image scripts, LinuxGSM defaults, the game's current decompiled code and the official docs; wrote the yaml.

Findings
- Sources: github.com/Unturned-Datamining/Unturned-Datamining (Assembly-CSharp/SDG.Unturned/*.cs, UnturnedDat/), github.com/SmartlyDressedGames/Unturned-Docs (servers/), api.steamcmd.net/v1/info/1110390 (Linux: about 1.2 GB download, 1.9 GB installed). Copies in scratchpad/unt/src.
- Ports: query port = `-port`, game traffic = that + 1 (UDP).
- `+InternetServer/<id>` must be the last start parameter: the game takes the rest of the line as the id (CommandLine.cs).
- Config.json is the old format. The game now uses Config.txt; an empty value follows difficulty and map (Provider.LoadGameplayConfig).
- No autosave in the game: setup writes /etc/cron.d/playhub-autosave (`untserver send save`). Ctrl+C (LinuxGSM's stop) saves.
- Workshop update monitoring shuts the game down and PlayHub has no health check to restart it, so it is turned off.
- Day length in Commands.dat is overwritten on level load (LightingManager.cs), so setup writes it to Level/<map>/Lighting.dat. Admins and allowed players are also binary files (SteamAdminlist.cs, SteamWhitelist.cs).

Checked in the image without the game: setup run twice gives identical files; awkward values, an imitation of the game's own Config.txt, emptied values, removed admins; cron runs a job from /etc/cron.d as linuxgsm. Scripts: scratchpad/unt/t.

Left: the real test from the queue (tests/unturned.json), then fix what its log shows.

Doubts: memory numbers are estimates; real start, BattlEye in a container and autosave through cron are untested.

## Final report
READY TO TEST. UDP game port (queries) plus the next one (traffic); 53 settings; about 1.6 GB with the image. Not started for real yet.
A free Steam login token (app 304930) is needed for the internet server list only. If the game stops itself or crashes, nothing restarts it (health checks are off for all LinuxGSM games).
