# No More Room in Hell (`no_more_room_in_hell`)
Status: READY TO TEST. The game itself has not been started yet.
- Image ghcr.io/gameservermanagers/gameserver:nmrih, Steam app 317670, anonymous. 3.3 GB download, 6 GB installed (Steam depot sizes).
- Setting names are from nmrih/bin/server_srv.so (fetched with DepotDownloader into scratchpad/nmrihwork). mp_maxrounds, which LinuxGSM's sample config has, is not in it.
- Defaults are not known for certain, so many fields are empty = the game's own. The test asks the console for each one ("def."): check the descriptions against that log, also what RESPAWNS_* and sv_alltalk mean.
- Setup tested in the image: defaults, odd values, map lists, emptied values. Not tried: Workshop maps.
