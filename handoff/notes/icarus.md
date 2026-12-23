# icarus: handoff notes

Status: yaml written, NOT yet checked (no dry run, setup not tested). Test plan not written yet.

Done
- `api/games/icarus.yaml`, image indifferentbroccoli/icarus-server-docker (scripts in the image are identical to its GitHub main). Game runs in Wine 11.
- Work files: scratchpad/icarus (image source, official wiki, the server exe, `fake/fake.exe` = stand-in program that prints its args and stop signals, `sig.sh` runs the image's scripts with it).

Findings
- Download 7.1 GB, installed 10.5 GB (Steam depot 2089301, api.steamcmd.net), image 1.1 GB compressed.
- Image's MAX_PLAYERS passes `-MaxPlayers=`, which isn't a string in the server exe, so the ini is used. Password etc. are only in ServerSettings.ini.
- All 16 ini keys and their types are in the exe (class DedicatedServerSettings), including four the official wiki lacks: FiberFoliageRespawn, LargeStonesRespawn, GameSaveFrequency, SaveGameOnExit. Defaults read from its constructor (300, 300, 10, True, False, True, True, True).
- GameSaveFrequency is in minutes: the exe multiplies it by 60 and has the text "how many minutes between autosaves".
- World names come from D_ProspectList in the game's own data.pak (version 3.1.1). `Outpost004_Deset` is really spelled that way.
- Empty AdminPassword lets anyone become admin (official wiki), so setup writes a random one.
- SERVER_NAME goes through `su -c '...'` and then `eval "..."`: setup escapes for both.
- AsyncTaskTimeout=60 in Engine.ini comes from mornedhels/icarus-server and the AMP template.

Left
- Stopping: image runs `kill -SIGTERM "$(pidof wine-preloader)"`; suspected to fail with several Wine processes and not to save. Checking with sig.sh; the fix belongs in `setup` (SIGINT, as sons_of_the_forest.yaml).
- Dry run, setup test (twice, awkward values, emptied again), tests/icarus.json.

Doubts
- Max players above 8: official wiki says 8, hosts say the limit was lifted. Field allows 20.
- Save file assumed to be Prospects/<name>.json (official wiki, migrating page); needs a real run.
