# Multi Theft Auto (`multi_theft_auto`)
Status: READY TO TEST through PlayHub. The plain LinuxGSM server was started by hand; our setup was tested in the image.
- One port: the game is UDP and the download of resources TCP, on the same number.
- The server list asks on the game port + 123 (UDP). PlayHub can't publish a port that depends on another one, so the server may be missing in the list. Players join by address. TELL USER.
- Standard resources from mirror.multitheftauto.com, renewed when the makers have newer ones. The maps of a mode are found by `gamemodes=` in their meta.xml and written to mapcycler/mapcycle.xml.
- The admin account is made by a small resource of ours, at every start. The first login binds the account to the player's computer (the game's own protection).
- webadmin, resourcebrowser, performancebrowser and resourcemanager (web pages) aren't started.
