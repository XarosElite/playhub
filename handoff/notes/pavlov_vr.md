# Pavlov VR (`pavlov_vr`)
Status: READY TO TEST through PlayHub.
- LinuxGSM `pvr`, app 622970, 2.3 GB to download, 8.3 GB on disk, no account. Quest players need branch `shack`.
- Real server run by hand: loads the rotation, bots play, bot difficulty is taken over (easy/normal/hard), whitelist and moderator files are read, 1.3 GB with 9 players' worth of bots, stops in 2 s on SIGTERM.
- A free server key is needed to be in the list. TELL USER. Without it the log says the master server rejects the server.
- The "Server Status Helper" listens on game port + 400 (UDP). No option moves it (-QueryPort and -BeaconPort tried), and PlayHub can't publish it. TELL USER. Not known whether the list hides such a server or only lacks the ping.
- The wiki calls the moderators file mods.txt and mods for the game AdditionalMods.
- Setup test: default, odd characters, back to default.
