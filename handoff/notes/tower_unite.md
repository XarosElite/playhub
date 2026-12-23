# Tower Unite (`tower_unite`)
Status: READY TO TEST. First real start through PlayHub: the condo loads and the server signs in to Steam, about a minute.
- The game port is never opened: the server says "SteamNetDriver bound to port ..." and uses Steam's relays, so only the query port listens. The test skips that port.
- Without the Tower token it repeats "CT auth token not set! Connection to AGC aborted." every 5 seconds and goes on running.
- Depot 439663, 1 GB to download, 4.2 GB in 155,000 files, no account.
- To be in the list of condos the owner needs a Steam token (app 394690) and a Tower token. TELL USER. Without them it isn't known whether players can join.
- The guide of the makers puts TowerServer.ini into Saved/Config/LinuxServer, LinuxGSM into Binaries/Linux. We write both.
- Titles of 18+ condos must have "18+" in them (rule of the makers).
