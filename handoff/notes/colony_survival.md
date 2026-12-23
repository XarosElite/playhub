# Colony Survival (`colony_survival`) handoff notes

Status: READY TO TEST. api/games/colony_survival.yaml and scratchpad/tests/colony_survival.json are written. The game was never started.

## Findings (from the installed game 0.18, decompiled source in scratchpad/col/src, and gamedata/help/hosting.txt)
- Steam app 748090, anonymous, native Linux, 234 MB installed. LinuxGSM image :col, 1 GB.
- gamedata/settings/colserver.json: NewOptions (world, loaded if it exists) and ServerSettings. Unity reads it through `+server.config`.
- One port: ServerGamePort, TCP, for joining by address (NetworkSteam.cs). Joins from the server browser go over Steam relay and need no port. ServerSteamPort is gone since 0.17. No Steam query port, so status_query is none.
- RCON uses the game port. An empty RCONPassword turns it off, so PlayHub empties the random one LinuxGSM sets.
- Rules are in settings/server.json and serverperclient.json, which belong to the Steam download. An update can overwrite them, so /data/playhub/run.sh (LinuxGSM `preexecutable`) puts the values in before every start.
- Saves: serverfiles/gamedata/savegames/<world>/world.sqlite3, admins in permissionusers.json there; whitelist.txt and blacklist.txt in savegames.
- Left out: "difficulty locked" (the game saves difficultyIsLocked but reads difficultyIslocked, so it is lost on restart), Workshop mods (need a Steam account that owns the game), RCON, terrain details.

## Verified
- Dry run. Setup and run.sh in the image without the game: defaults, awkward values twice, then emptied; ids added in the game stay.

## Doubts, for the real test
- Whether Ctrl+C (LinuxGSM's stop) saves: look for "OnQuit complete" in gamedata/logs/server. Autosave limits a loss to about 5 minutes.
- Memory (1Gi/4Gi is a guess), SQLite on NFS, joining with a real client.

## Final report
READY TO TEST. Image :col, one port (27005 TCP, public port used inside too), 33 settings, about 1.2 GB (image 1 GB, game under 0.2 GB).
Every setting was found in the game's config files and its use checked in the decompiled server. Nothing was tested with a running game.
