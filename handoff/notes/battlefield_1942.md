# Battlefield 1942 (`battlefield_1942`)
Status: READY TO TEST through PlayHub. Started by hand in the image with our setup: it loads the map and plays.
- Image ghcr.io/gameservermanagers/gameserver:bf1942. LinuxGSM downloads the 79 MB server files (1.612, both expansions) and libncurses5 from linuxgsm.download.
- Measured: 55 MB memory, UDP ports GAME_PORT, QUERY_PORT and GAME_PORT + 123 (All-Seeing Eye, an old server browser; not opened, players don't need it).
- The setup reads from each map file which modes it has, so a map that doesn't fit is left out with a message instead of stopping the server.
- The game moves setCurrentLevel in maplist.con by itself; PlayHub writes the list again at every start.
- Not known: whether today's players with community master servers need "List Publicly".
