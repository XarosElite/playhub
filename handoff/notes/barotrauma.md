# Barotrauma (`barotrauma`)
Status: READY TO TEST through PlayHub.
- LinuxGSM `bt`, app 1026340, 86 MB to download, no account. Setting names from the game's source (public on GitHub).
- Setup test with the real server (1.x, default and odd values): the server read serversettings.xml and wrote all 124 values back the same. Setup twice gives the same files, a damaged file is set aside, admins taken off the list are removed, admins added in the game stay.
- Our defaults differ from the game's: submarine by vote and start when players are ready, because nobody has a host's menu. Difficulty 20 as in LinuxGSM.
- Mods aren't offered. 0.3 GB of memory while empty. Stops in 1 s on SIGTERM.
