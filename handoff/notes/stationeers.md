# Stationeers (`stationeers`) handoff notes

Status: in progress. Image ghcr.io/gameservermanagers/gameserver:st works for auto-install.
- LinuxGSM: app 600760, startparameters "-LOAD save world", settings in serverfiles/setting.xml. Game port 27016 udp.
- Guide: https://github.com/rocket2guns/StationeersDedicatedServerGuide (may be outdated; command list is from an old version).
- Installing the game (not starting it) into scratchpad/st/data, container playhub-itest-stationeers-dl, to read the assemblies.

## Update 1
- Installed (4.7 GB on disk, 4.6 GB download) and decompiled: scratchpad/st/src (Settings.cs, Util.Commands/FileCommand.cs, RocketSystemConsole.cs, SaveHelper.cs).
- `-LOAD` ignores autosaves; `-file start <station> <world> <difficulty> <condition> <location>` loads the newest save or starts a new one. Ids are from StreamingAssets/Worlds/*/*.xml.
- AdminPassword and UpdatePort are never read. ServerMaxPlayers is only shown, not enforced. One udp port, no A2S.
- quit and Ctrl+C don't save. The yaml's wrapper types save and quit in the game's console through tmux.
- LocalIpAddress 0.0.0.0, UPnP off. Mods: LinuxGSM workshop-update puts them in serverfiles/mods, the game enables what is there.
- yaml written. Left: test setup and wrapper in the image, tests/stationeers.json, delete scratchpad/st/data.
