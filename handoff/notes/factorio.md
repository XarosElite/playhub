# factorio: the agent's final report

STATUS: READY TO TEST. The game itself was never started.
Image: factoriotools/factorio:stable (2.1.28, updated 2026-12-21, 30M pulls, scripts at github.com/factoriotools/factorio-docker). 133 MB download, 402 MB on disk, game included. didstopia/factorio-server exists but was not looked into.
Ports: 34197/udp (PORT, listens on the public port). Settings: 46. RCON listens on 27015/tcp in the container with a random password (the image always does this); not published. No status query, so no player count.
Files: api/games/factorio.yaml, scratchpad tests/factorio.json (3 runs).
Verified: dry runs; `setup` plus the image's docker-dlc.sh ran in the image with defaults, awkward values twice, emptied values, every preset and a broken settings file. JSON was right each time. Setting names come from the image's example files, preset values from its map-gen-presets.lua.

How it works
- /factorio/saves is a link to /factorio/worlds/<world name>. The game loads the newest save there, autosaves included.
- World settings only count when a world is created. The presets are copied into `setup` instead of using the image's PRESET, because it is unclear how that combines with other settings. A later game version may change them.
- Admins and whitelist: names added in the game stay, names removed from the form go. With an empty list the whitelist file is removed.
- UPDATE_IGNORE=recycler, because the image's mod updater doesn't know that built-in mod.

For the test to show
- That the game loads and saves through the link, and comes back with the same world after a restart.
- That a missing whitelist file means nobody is blocked (the image always passes --use-server-whitelist).
- That the map values (printed over RCON) match the form, e.g. run 2: height 128, width 2000, richness 3, seed 12345. The /config option names in the test are partly guesses; an error there is not a fault of the game.
- Memory: request 1Gi and limit 4Gi are estimates.

Not testable here: mods and the public list (need a Factorio account). Required mods of a mod are not found automatically.
- Space Age now off by default (coordinator's choice); test run with DLC_SPACE_AGE=true covers it on

Update 12-23: allow_commands must be text in server-settings.json ("true"/"false"), a plain true/false made the server quit. Fixed, all three choices start; the full test run repeats in the queue.
