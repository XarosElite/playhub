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
- Setup tested in the image against the Game-Server-Configs ini, twice per case, with awkward values, a cut multi-byte name, emptied values and no ini.
## Left
- Run the tests from the queue (tests/craftopia.json). The game itself was never started. Look at: memory (guessed 4Gi/8Gi), one single
  WorldSave after the restart, ageLevel in DefaultServerSetting.ini (the last age, field max is 11), `creative current` output.
- scratchpad/ct-dl (decompiled source, for fixing a failed test) can be deleted afterwards.
## Final report
READY TO TEST: 6587/udp, 25 settings, about 7.7 GB download, no server list and no a2s status.
