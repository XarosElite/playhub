# Star Rupture (star_rupture)
Status: yaml and test plan written. Setup script tested without the game; the game itself has not been run.
- Image: indifferentbroccoli/starrupture-server-docker:latest (Wine, Steam app 3809400, anonymous). 0.8 GB image download, 3.0 GB game download (Steam manifest), 22 GB on disk.
- One UDP port (DEFAULT_PORT). TCP on it is the remote control with a known hole (wiki.starrupture-utilities.com, Vulnerability-Announcement), so USE_DSSETTINGS=true turns it off and TCP is not published. The admin password only serves that menu, so there is no field for it.
- The game reads only 5 keys from DSSettings.txt (strings in the server exe, hosting guides agree). -ServerName, which the image passes, is not in the exe, so there is no server name field.
- Custom game settings (enemies, death penalty and so on) exist in the exe as an ini class, but nothing in the server refers to that class. They seem to be settable only from the game's own menus.
- Save.AutoSaveCount and Save.ManualSaveCount are console variables in the exe, unlimited by default. Set through Engine.ini [SystemSettings]. Not yet seen working.
- AutoSave0 is always the newest save (exe code). A new game is only started if the world has no save.
- Passwords: the image sends them to starrupture-utilities.com to be encrypted. The format is RSA 4096, PKCS#1 v1.5, base64, with a public key from the server exe. `setup` does it with openssl and replaces the image's function. If an update changes the key, passwords stop working.
- Stop: the image looks for "wine-preloader", which is never there, so the game was killed. `setup` replaces that with SIGINT (Ctrl+C), then SIGKILL after 60 seconds.
- Doubts: no pause while nobody is online (image issue 8). Players must join by public address; the wiki says the server's outgoing address must be the same one.

## Report
READY TO TEST. 1 port (UDP 7777, public port through DEFAULT_PORT), 6 settings, about 3.8 GB download, 22 GB on disk.
Tested without the game: setup twice, awkward and emptied values, the encrypted password decrypts to the exact text, and the stop handler ends a Wine console program in 1 second.
Left: run /tmp/claude-1000/s/563019185463/scratchpad/tests/star_rupture.json. Check that AutoSave0.sav appears without a player, that the restart loads it, that a clean stop is logged, and that old autosaves are removed.
