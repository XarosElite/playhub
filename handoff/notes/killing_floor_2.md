# Killing Floor 2 (`killing_floor_2`)
Status: READY TO TEST. The game itself has not been started yet.
- Image ghcr.io/gameservermanagers/gameserver:kf2, Steam app 232130, anonymous. At least 8.8 GB to download.
- Option names, ranges, weekly numbers and map lists are from the game's KFGame.u, Engine.u, KFGame.int and DefaultGame.ini (scratchpad/kf2work).
- LinuxGSM starts with ConfigSubDir=kf2server; PlayHub doesn't, so the files are the ones in KFGame/Config that the start during the install makes. If they are missing, setup starts the game once itself. That part has not run yet.
- Setup tested in the image with LinuxGSM's sample files: defaults, odd values, emptied values. Emptying leaves an unused [map KFMapSummary] section, harmless.
- Check in the test: that the game keeps the ini values after its start, and memory use. Not tried: Workshop maps, UDP 20560 (Steam, fixed port).
- 12-23: the status always says 6 places: the game advertises MaxPlayersAllowed. MaxPlayers from the start option is what limits joining (Engine.u: Clamp(MaxPlayers, 0, MaxPlayersAllowed)).
- Password checked by hand: the first announcement says bRequiresPassword=False, all later ones True, and the status has the password flag.
