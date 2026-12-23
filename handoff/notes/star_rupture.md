# Star Rupture (star_rupture)
Status: researching, no yaml yet.
- Image: indifferentbroccoli/starrupture-server-docker (Wine, Steam app 3809400, anonymous). About 0.8 GB image, 3.0 GB game download, 22 GB on disk.
- One UDP port (DEFAULT_PORT). TCP on it is the remote control with a known hole, keep USE_DSSETTINGS=true.
- The game reads only 5 keys from DSSettings.txt (checked in the exe). -ServerName is not read by the game.
- The image sends passwords to starrupture-utilities.com to encrypt them, and without URL encoding. The format is RSA 4096 PKCS#1 v1.5, base64, with a public key from the server exe, so `setup` can do it with openssl.
- The image's stop handler looks for "wine-preloader", which doesn't exist in it, so the game is never told to stop.
- Looking into: [/Script/Chimera.CrCustomGameDeveloperSettings] in the ini (custom game settings).
