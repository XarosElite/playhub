# vintage_story

Status: READY TO TEST. Yaml, dry run, setup test and tests/vintage_story.json are done; the real game was never started.

## Image
- The named `indifferentbroccoli/vintagestory-server-docker` does not exist. Same publisher has `indifferentbroccoli/vintage-story-server-docker` (215 MB, .NET 10, game 1.22+). Entrypoint `/home/vintagestory/scripts/init.sh`, runs as root then gosu PUID/PGID 1000. Has jq, curl, wget.
- `start.sh` writes only SERVER_NAME, SERVER_PASSWORD, DEFAULT_PORT, MAX_PLAYERS, save file and mod paths into `server-data/serverconfig.json`. Everything else needs `setup` (jq).
- Game (51 MB download, 322 MB installed) goes to `/home/vintagestory/server-files`, outside the data volume `/home/vintagestory/server-data`.

## Findings (from decompiled 1.22.8 server, VintagestoryLib.dll and VSSurvivalMod.dll)
- One port, TCP and UDP, 42420. Announced to the master server, so `port_env: DEFAULT_PORT`. No a2s.
- CleanInstallCheck: the server refuses to start if files of an older version remain. The image unpacks updates over the old game, so if the game is kept in the volume (symlink server-files), `setup` must empty it before a version change.
- The image's example config has a fixed ServerIdentifier and an http master server URL. Give each server its own id, use https.
- WhitelistMode: 0 = on for dedicated servers, 1 = off, 2 = on.
- WorldConfig.WorldConfiguration only applies to a new world. Existing worlds: `/worldconfig key value` through StartupCommands (newline separated); the game says some need another restart.
- World options and allowed values: `WorldConfig` in VSSurvivalMod's AssemblyInfo. Values can all be strings.
- Admins: `/op NAME` in StartupCommands, names are resolved online. Undo: `/player NAME role suplayer`. Whitelist: `/whitelist add|remove NAME`.
- WelcomeMessage must not be null. SIGTERM saves and stops cleanly.
- Mods: https://mods.vintagestory.at/api/mod/ID gives releases with `mainfile`, `modversion`, `tags` (game versions).

## Verified
Setup and the image's own scripts were run in the image with a stub in place of dotnet: defaults, awkward values, emptied values, change of game version both ways, a version that doesn't exist, mods added and removed.

## Left
Run the test plan. 65 settings. Check in its log that StartupCommands work (/worldconfig, /op) and that the mod loads.

## Doubts
- `latest` follows new game versions; a future one may need a newer .NET image.
- Players taken off the admin list are set to the default role at every start, even if made admin again in the game.
- World rules changed on an existing world: the game says to restart once more for all to apply.
- Memory (2 to 6 GB) is from the image's README, not measured.
