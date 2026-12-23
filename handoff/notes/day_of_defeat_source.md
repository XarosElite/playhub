# Day of Defeat: Source (`day_of_defeat_source`)
Status: READY TO TEST. The game itself has not been started yet.
- Image ghcr.io/gameservermanagers/gameserver:dods, Steam app 232290, anonymous. 0.9 GB download, 2.1 GB installed.
- Names and class limits from server_srv.so.
- Yaml written by scratchpad/src/gen.py together with the two other Source games of this batch; edit the yaml by hand from now on.
- Some defaults are not known, so those fields are empty = the game's own. The test asks the console for each one.
- Setup tested in the image: defaults, odd values, emptied values.
