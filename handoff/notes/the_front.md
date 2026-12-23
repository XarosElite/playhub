# The Front (`the_front`)
Status: server checked by hand, PlayHub run in the test queue (needs 8 GB of free memory).
- LinuxGSM `tf`, app 2334200 (anonymous), 3 GB to download. Uses 7.4 GB of memory with nobody on it. Takes 1.5 to 3 minutes until it answers.
- It opens TheFrontManager/ServerConfig_<ConfigServerName>.ini (seen with strace), section [BaseServerConfig]. With only that file, Steam's rules list showed our title and the password flag, but the name was "NoName": the name has to be a start option. The player limit and admins are given as start options too.
- All names of settings are in the program. Not checked: the effect of the single rates in the game.
- Admins: separated by commas or semicolons, both give two entries in its admin file (Saved/GameStates*/Accounts/GM.csv).
- The Steam status reply has a number for a name and 200 places, so status_query is none.
- Own settings can be added to the file by hand, they stay.
- Left out, as I found no reliable list of their values: GMDeathDropMode, CorpsePickAuthority, ServerTags.
- Stopping took 25 to 44 seconds while it was still loading.
- MultiHome is 0.0.0.0 and OutIPAddress LinuxGSM's public IP, as in LinuxGSM's default. "Connect Players Through Steam" is UseSteamSocket.
