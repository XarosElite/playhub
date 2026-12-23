# Unreal Tournament (`unreal_tournament_99`)
Status: READY TO TEST. The game itself has not been started yet.
- Image ghcr.io/gameservermanagers/gameserver:ut99. LinuxGSM downloads a 100 MB archive (patch 469b) from linuxgsm.download, no account.
- Option names, modes, mutators and the map list format (`Maps[0]=X.unr`, at most 32) are from the archive's .u files (scratchpad/utwork/t).
- Web admin off. Query is game port + 1 (GameSpy protocol, which PlayHub can't read, so no status).
- From memory: Deathmatch and Last Man Standing use Botpack.TDMmaplist. Check in the test that the rotation follows it.
