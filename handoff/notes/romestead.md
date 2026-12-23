# Romestead (`romestead`) handoff
Status: READY TO TEST (the game itself was never started)

## Done
- `api/games/romestead.yaml` (6 settings), test plan `tests/romestead.json`, dry run OK.
- `setup` run in the image with the image's own write_config: twice with quotes, $, &, /, backslash, backticks, then emptied. config.json was valid JSON with the right values each time.

## Findings
- Image `indifferentbroccoli/romestead-server-docker:latest` = v1.0.1 (May 2026, 139 MB packed, 71,800 pulls). Its scripts are the same as in the GitHub repo. Installs Steam app 4763510 anonymously (64 MB download, 193 MB on disk), root start, game runs as `steam`.
- From decompiling Server.dll and CandideServer.dll (game 0.26.2.4):
  - config.json has 9 keys. The image writes all but SleepThresholdMs, which the server overwrites at start anyway. Nothing else can be set: rates, day length and so on exist only inside the save file.
  - No world name: it shows a menu on the console and never starts. So the name is required.
  - World name = folder in saved_worlds. The auto-create path doesn't check it, so `setup` replaces dots and slashes.
  - Sizes: 0 small, 1 standard, 2 large, 3 tiny.
  - Seeds that aren't whole 32-bit numbers go through .NET's GetHashCode, which differs per start. So only numbers are offered.
  - Autosave every 6 minutes; `stop` on stdin saves (the image sends it on SIGTERM and waits 30 s). Saves are in server-files/saved_worlds, on the volume.
  - No Steam or a2s query, one UDP port. No server name and no admin password exist.
  - With players on and more than 4 CPUs visible, the server loop keeps one core busy.
- Steam store: made for 1-8 players. The server itself has no upper limit; 32 is PlayHub's own choice.

## Left
Test queue. Check memory use, as 2Gi/6Gi is an estimate (the image's README says 4 GB minimum, 8 recommended).

## Final report
READY TO TEST. indifferentbroccoli/romestead-server-docker:latest, UDP 8050 (env PORT, listens on the public port), 6 settings, about 0.3 GB download. Open: never started for real; memory is an estimate; no status query; the game offers no more settings than these.
