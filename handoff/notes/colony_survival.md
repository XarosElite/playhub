# Colony Survival (`colony_survival`) handoff notes
- LinuxGSM image :col installs anonymously (app 748090, 234 MB installed, game 0.18). Never started. Files in scratchpad/col/data, decompiled source in scratchpad/col/src.
- Game config: serverfiles/gamedata/settings/colserver.json (NewOptions + ServerSettings), documented in gamedata/help/hosting.txt and help/hosting_docker/server.config.json. General rules in gamedata/settings/server.json.
- 0.17 dropped ServerSteamPort/ServerQueryPort; joins go over Steam relay, or direct TCP.
