# v_rising: the agent's final report

STATUS: READY TO TEST. The real game has never been started. Files: /tmp/claude-1000/s/563019185463/scratchpad/wt/games/api/games/v_rising.yaml and /tmp/claude-1000/s/563019185463/scratchpad/tests/v_rising.json (2 runs).
Image: indifferentbroccoli/vrising-server-docker:latest (built 2026-11-21, 2.8 GB, kept). Runs the Windows server under Wine 11 as uid 1000; no login needed.
Ports: game 9876/udp (GAME_PORT) and query 9877/udp (QUERY_PORT, a2s); the game listens on the public ones. RCON is always on in this image; it is not published, has a random password and is set to 127.0.0.1.
Settings: 58, more than the usual 10-40. Trim "Multipliers" and "Vampires and Enemies" first if that is too many.
Download: Steam's manifest says about 0.3 GB compressed, 2 GB installed. The 4 GB memory request is the image README's minimum, not measured.
Verified: dry run passes. Setting names were checked against the game's own default files, the developers' docs and names in the game's metadata. `setup` ran with the image's real scripts and a fake game process: defaults, awkward values, emptied again, and a broken JSON file. The defaults match the game's, except the raid time zone (UTC instead of Local) and difficulty written as 1 instead of "Normal", as the game's presets do.
Doubt 1, stopping: the image's 1 minute RCON countdown is longer than PlayHub's 30 s (Docker) or 60 s (Kubernetes). `setup` puts an rcon-cli wrapper in PATH that sends Ctrl+C instead. Only tested on the fake process; check in run 1 that the real game saves and exits. If not, up to one autosave interval (120 s) is lost.
Doubt 2, enum values: VeryLow (siege health) and Disabled (PvP protection) are from memory, as the metadata didn't confirm them for these settings. Run 2 uses both and prints the settings the game saved.
Doubt 3, Kubernetes: the image exits if uid 1000 can't write the volume, and kubernetes_backend.py sets no fsGroup. Works only if the storage class makes volumes writable for everyone; otherwise shared code needs fsGroup: 1000.
Difficulty: Relaxed and Brutal use the game's preset numbers (hardcoded), multiplied by the user's multipliers, because loading a preset might replace them.
Left out: mods (ENABLE_MODS only installs BepInEx; plugins would have to be added by hand). With "Show in Server List" off, the player count may not work (untested).

12-23: the queue run had stopped with exit code 1 right after the game's PhysX line. Not reproduced: by hand, with our setup, the image's own scripts and the real server, it started, saved a new world, and loaded it again on a second start. The diagnosis code is removed from the yaml and it is back in the queue. If it stops early again, look there first.
- 12-24: both real runs OK, "Final ServerGameSettings Values" in its log has the settings.
