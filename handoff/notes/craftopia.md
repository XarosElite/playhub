# Craftopia (`craftopia`) handoff
Brief: scratchpad/BRIEF.md. Owns only api/games/craftopia.yaml and scratchpad/tests/craftopia.json.

## Done
- Image ghcr.io/gameservermanagers/gameserver:ct pulled (~1 GB), entrypoint is `/bin/bash ./entrypoint.sh`.
- Small files of the Linux depot fetched to scratchpad/ct-dl/out (DepotDownloader, anonymous), manifest there too.

## Findings
- Steam app 1670340, anonymous, Linux depot 1670342: 6.65 GB download, 11.4 GB on disk, build of Aug 2026 (api.steamcmd.net).
- Config: /data/serverfiles/ServerSetting.ini, copied by LinuxGSM at install from Game-Server-Configs ct/ServerSetting.ini (documents all keys).
  Sections GameWorld, Host, Graphics, Save, CreativeModeSetting, CreativeModePlStatus. UDP port 6587 = [Host] port, in the ini, not a start parameter.
- serverPassword: digits only, up to 8. maxPlayerNumber 1-127. savePath relative to the ini, so saves are in the volume.
- LinuxGSM: querymode 1 (session only, so no a2s), stopmode 5 (sends "stop" to the console).
- The config code is in Craftopia_Data/Managed/AD__Overcraft.dll.

- Decompiled the current DLL (class Oc.OcAllSceneShareSingleton reads the ini; ct-dl/dec/src). Verified there:
  "stop" on the console saves and quits. A world is found by name + mode; names over 28 bytes, with <tags>, or empty would make a new
  world at every start (or crash), so setup must cap them. gameMode <=1 is normal, 2/3 creative build/play, 4 empty island, 5/6 creative empty island.
  Difficulty 0-4 (4 = Hell, in the game's own menu). enemyPoolSizeRate 1-10 is new. autoSavePerHour, grassBend are read but unused.
  ageLevel and islandLevel are 0-based in the ini (console command shows them +1). Creative player values are resent on every join.
  Ban list is in persistentDataPath (HOME=/data, so kept).
## Left
- yaml, dry run, setup tests, tests/craftopia.json, clean up ct-dl.
