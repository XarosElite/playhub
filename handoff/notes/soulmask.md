# soulmask: the agent's final report

STATUS: READY TO TEST. The real game has not been started.
Files: /tmp/claude-1000/s/563019185463/scratchpad/wt/games/api/games/soulmask.yaml and /tmp/claude-1000/s/563019185463/scratchpad/tests/soulmask.json
Image: indifferentbroccoli/soulmask-server-docker:latest (repo's last commit 2026-12-12, 0.35 GB, kept). It starts as root, then runs the game as uid 1000.
Ports: game 8777/udp (GAME_PORT) and query 27015/udp (QUERY_PORT, a2s), both on the public numbers. The game also listens on an echo/telnet port, 18888/tcp, that the image can't turn off. It is not published, but other pods could reach it.
Settings: 57 (9 server and launch options, 48 rates and rules). Download: about 2.3 GB (Steam manifest: 1.9 GB compressed, 2.2 GB on disk).
How it works: `setup` installs and updates the game itself (UPDATE_ON_START=false), because it needs the game's templates before the start. It then writes rates into WS/Saved/GameplaySettings/GameXishu.json. Empty rates are left alone, so changes from the in-game admin menu stay. A rate set and later emptied gets the game's default back. Switching PvE/PvP resets the file to that mode's template.
Verified: keys, limits and defaults come from the current server depot's own config files. The dry run passes. `setup` plus the image's real init.sh and start.sh ran with a stubbed downloader and game: repeated starts, awkward names and passwords, emptied values, mode switch, empty or minimal JSON, and a failed update check with the game already installed. This caught and fixed a bug where rates were never written.
Doubt, game behaviour: not confirmed that the game accepts a GameXishu.json written before its first start, or reads names and passwords in literal quotes. Test run 2 prints the JSON, process and log; also check that the a2s name has no stray quotes.
Doubt, text and mods: double quotes in names and passwords become single quotes (the form says so for passwords only). Mod downloads are untested.
Doubt, memory: 8Gi request and 16Gi limit are guesses, as sources say 6 to 16 GB. The 8 GB test cap may be tight, so an out-of-memory kill there would not prove the YAML wrong.
Doubt, labels: some labels and hints are my reading of the Chinese descriptions and a hosting guide, notably "Higher is harder" for Enemy AI Level and "UTC" for the PvP hours. The PvP hours set all three regions, workdays and weekends alike.

12-24: with a 10 GB cap it uses 8.5 GB when empty, saves, closes its database and stops in 19 s. The 132 s seen before came from the 8 GB test cap.
