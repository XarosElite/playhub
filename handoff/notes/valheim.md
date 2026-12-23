# valheim: the agent's final report

STATUS: READY TO TEST (Valheim). My queued run was stopped before its container started, so no real run has shown anything yet.
Image: indifferentbroccoli/valheim-server-docker:latest (the one named, 412 MB, kept). About 2.5 GB in all with the game (2.1 GB on disk). The RAM limit of 6Gi (request 2Gi) is an estimate.
Ports: game 2456/udp (`PORT`) and query = game port + 1, udp. The image ignores `QUERY_PORT`; it is only set so PlayHub maps public port + 1 to itself. Keep it.
Settings: 26. Files: `api/games/valheim.yaml` and `/tmp/claude-1000/s/563019185463/scratchpad/tests/valheim.json` (3 runs).
Verified without the game: dry run. `setup` plus the image's own init.sh and start.sh ran against a stand-in server binary that printed its arguments, with awkward characters, a repeat start and emptied values; all correct. Modifier names, preset order, password rules and admin/allowed list format were checked in the decompiled current server code.
Password: a public server quits if its password is under 5 characters or part of the world name. `setup` then unlists the server and logs why. So the default server (no password) is unlisted.
Doubt 1: an unlisted server may not answer a2s, so player status may be missing. Test run 3 checks this with default settings; if only its status query fails, the game itself is fine.
Doubt 2: with crossplay on (the image's default, ours is off) the game doesn't use Steam's server registration, so expect no player status. The crossplay form text says so. No run covers it.
Max players other than 10 downloads BepInEx and installs a mod; run 2 covers it. Status will probably still report a maximum of 10, which the game hardcodes. World seed isn't offered (no server argument for it).
"Update at Every Start" is on by default because game and server versions must match; if Steam is unreachable, the server then won't start. `adminlist.txt` and `permittedlist.txt` are rewritten from the form at every start; `bannedlist.txt` is left alone.
Left behind: I used the `mcr.microsoft.com/dotnet/sdk:8.0` image for decompiling and didn't remove it, as I couldn't tell whether it was there before.
