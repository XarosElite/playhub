# Codename CURE (`codename_cure`)
Status: READY TO TEST. The game itself has not been started yet.
- Image ghcr.io/gameservermanagers/gameserver:cc, Steam app 383410, anonymous. 3.5 GB download, 7.2 GB installed.
- Names from server_srv.so. adminlist.txt takes the part of a Steam ID after U:1:.
- Yaml written by scratchpad/src/gen.py together with the two other Source games of this batch; edit the yaml by hand from now on.
- Some defaults are not known, so those fields are empty = the game's own. The test asks the console for each one.
- At most 5 people in the game's own modes; LinuxGSM starts 6 slots.
- Setup tested in the image: defaults, odd values, emptied values.
