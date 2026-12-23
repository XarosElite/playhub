# unturned (LinuxGSM `unt`)
Status: IN PROGRESS. `api/games/unturned.yaml` is written in full, not yet validated.

Done: read image scripts, LinuxGSM defaults, the game's current decompiled code and the official docs; wrote the yaml.

Findings
- Sources: github.com/Unturned-Datamining/Unturned-Datamining (Assembly-CSharp/SDG.Unturned/*.cs, UnturnedDat/), github.com/SmartlyDressedGames/Unturned-Docs (servers/), api.steamcmd.net/v1/info/1110390 (Linux: about 1.2 GB download, 1.9 GB installed). Copies in scratchpad/unt/src.
- Ports: query port = `-port`, game traffic = that + 1 (UDP).
- `+InternetServer/<id>` must be the last start parameter: the game takes the rest of the line as the id (CommandLine.cs).
- Config.json is the old format. The game now uses Config.txt; an empty value follows difficulty and map (Provider.LoadGameplayConfig).
- No autosave in the game: setup writes /etc/cron.d/playhub-autosave (`untserver send save`). Ctrl+C (LinuxGSM's stop) saves.
- Workshop update monitoring shuts the game down and PlayHub has no health check to restart it, so it is turned off.
- Day length in Commands.dat is overwritten on level load (LightingManager.cs), so setup writes it to Level/<map>/Lighting.dat. Admins and allowed players are also binary files (SteamAdminlist.cs, SteamWhitelist.cs).

Left: dry run, test setup in the image without the game (twice, awkward and emptied values), write tests/unturned.json, final report.

Doubts: memory numbers are estimates; real start, BattlEye in a container and autosave through cron are untested.
