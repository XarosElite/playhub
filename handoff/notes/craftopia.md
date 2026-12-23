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

## Left
- Decompile that DLL (ilspycmd in dotnet/sdk container playhub-itest-craftopia-dec, output in ct-dl/dec) to check the keys the
  current build reads, their ranges, and whether "stop" on the console works.
- Write the yaml (ph_ini for every key), dry run, test setup twice with awkward and emptied values, write tests/craftopia.json.
- Remove scratchpad/ct-dl and any playhub-itest-craftopia-* containers.

## Doubts
- GSC's ini may be older than the current build. Real memory use unknown.
