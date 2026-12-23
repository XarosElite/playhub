# Fistful of Frags (`fistful_of_frags`)
Status: READY TO TEST. The game itself has not been started yet.
- Image ghcr.io/gameservermanagers/gameserver:fof, Steam app 295230, anonymous. 1.3 GB download, 3.4 GB installed.
- Settings from fof's own server_example.cfg and names in server_srv.so. PlayHub picks the game's own map list for the mode (mapcycle*.txt).
- Yaml written by scratchpad/src/gen.py together with the two other Source games of this batch; edit the yaml by hand from now on.
- Some defaults are not known, so those fields are empty = the game's own. The test asks the console for each one.
- Whether Break Bad and Elimination work on Shootout maps is a guess.
- Setup tested in the image: defaults, odd values, emptied values.
- The queue run said OK but the limit was always 16: LinuxGSM's fofserver.cfg has "maxplayers 16". setup removes that line now (12-23). By hand the start option gives 5 and 24.
