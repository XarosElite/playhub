# Unreal Tournament 2004 (`unreal_tournament_2004`)
Status: READY TO TEST. The game itself has not been started yet.
- Image ghcr.io/gameservermanagers/gameserver:ut2k4. LinuxGSM downloads one 1.7 GB archive from linuxgsm.download, no account.
- Option names, mode, mutator and map names are from the archive's .u files (scratchpad/utwork/t). The next map comes from `Maps=` in the section of the mode's map list.
- Web admin off. Query is game port + 1 (Unreal 2 protocol, which PlayHub can't read, so no status), the old GameSpy one on +10 is not published.
- Setup tested in the image. Check in the test: port + 1 listens, mutators and bots load.
- The first test failed as `xz` needs almost 2 GB to unpack the archive and the limit was 2 GB: the install was cut short ("Commandlet server not found"). The limit is 4 GB now.
- Second failure, same message: LinuxGSM's automatic install stops at the question for a CD key and never makes ut2k4server.ini, so only our lines were in it. Setup now starts from the game's Default.ini. With that file the server starts by hand in the same container, without a key.
- Epic's and GameSpy's list servers are gone. Setup puts in the three community ones from LinuxGSM's default file. Not checked: whether the server shows up there.
