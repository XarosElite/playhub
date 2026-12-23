# Rising World (`rising_world`) handoff notes

Status: READY TO TEST. yaml and scratchpad/tests/rising_world.json are written. The game was never started.

## Findings
- Image ghcr.io/gameservermanagers/gameserver:rw (1.76 GB). Steam app 339010, anonymous, 0.7 GB download, 2.6 GB installed (api.steamcmd.net, and really installed).
- LinuxGSM uses Steam branch `unity`, now labelled "Do not use"; same build as public today. We set branch="".
- Every key we write is in serverfiles/server.example.properties of the installed game (0.9.4.5). LinuxGSM's example config is from 0.6.7.2, don't use it.
- Ports: Server_Port TCP+UDP. The query port for the server list is always Server_Port-1, TCP (forum.rising-world.net/thread/11490). PlayHub counts ports
  upwards, so the first public port is the list port and the game is the second. Shared code has no "port before the server's own", so the shown address has the list port.
- From the game's texts (il2cpp metadata): ready line "Dedicated server is ready! (", files whitelist.txt, blacklist.txt, scheduler.txt in the server folder,
  "Restart is disabled, shutting down...". Admins made in the game are saved to Server_Admins, so setup only removes ids it added itself (/data/.playhub-admins).
- UIDs are SteamID64 (Data/SDK/javadoc.zip, Player.getUID).
- LinuxGSM stops the game with the console command `shutdown` and waits up to 120 s. The restart command only stops it (Server_RestartEnabled=False); the shared cron job starts it again.

## Doubts, for the real test
- Format of whitelist.txt (one id per line is a guess). Log should say "SERVER WHITELIST ENABLED" and "Add to whitelist".
- Memory (2Gi/6Gi is a guess; makers say 1-2 GB small, 4-8 GB for many players). RESTART_HOURS was only read from the example scheduler, not tried.
- Does the game keep our values when it rewrites server.properties.
- The installed game was deleted again. Its example config and texts (lits.txt) and gen.py + head.yaml, which make the yaml, are in scratchpad/rw.

## Final report
- 56 settings, dry run fine. Setup tested in the image: with the default settings (only expected changes), awkward values twice in a row, emptied again. Lines and ids the owner added survive.
- Left: the real test, and the doubts above.
