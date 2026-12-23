# Zombie Panic! Source (`zombie_panic_source`)
Status: setup and server checked by hand, PlayHub run in the test queue.
- LinuxGSM `zps`, app 17505 (anonymous), 3.6 GB to download, 7.9 GB on disk.
- Crashes at the start with its own libcurl; LinuxGSM's fix puts in the system's (needs the zps image).
- All 22 settings read back on the real server, with odd characters in the name: right. What they do is from the server's own help.
- Admins go into data/adminsystem.json, workshop items into data/collection.txt. With empty fields files written by hand stay as they are. The format is the one of the files that come with the game. Not checked: that the server takes the admins and downloads the items.
- `sv_zps_bot_enable` is left out: only for debugging, and it marks the server as changed.
- Start options after the first map: none needed.
