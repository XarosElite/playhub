# American Truck Simulator (`american_truck_simulator`)
Status: READY TO TEST through PlayHub. Same yaml as euro_truck_simulator_2, whose server was started by hand.
- Image ghcr.io/gameservermanagers/gameserver:ats, Steam app 2239530, anonymous. Settings from the makers' wiki.
- The server needs server_packages.sii and .dat, which a player exports from the game (export_server_packages in the console). PlayHub can't take uploads, so there are two address fields. Without them it gets files for the plain map without DLCs from github.com/LsHallo/ets2-dedicated-convoy-server (Apache licence, fixed commit, checksums checked). TELL USER: that is a download from somebody else's project.
- Files put into the volume by hand stay as long as PlayHub has not downloaded any itself.
- server_config.sii is written again at every start, so changes by hand are lost.
- Both yamls were made with scratchpad/ets/gen.py.
- The game port itself never shows up as open, only the query port (players connect through Steam). The test waits for "Session running".
