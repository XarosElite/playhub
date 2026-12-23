# Assetto Corsa (`assetto_corsa`)
Status: READY TO TEST through PlayHub. Started by hand in the image with our setup, with default and odd values.
- The game's own server (Steam app 302550) needs a Steam account that owns the game. We use AssettoServer instead: github.com/compujuckel/AssettoServer, image compujuckel/assettoserver:latest = 0.0.54 (December 2023, the last one that isn't a preview). It needs no files of the game.
- Without those files it can't check the players' cars, so cheating with changed cars is possible. The owner can put data.acd files in content/cars/<car>/.
- No field for admin Steam IDs: 0.0.54 refuses to start with them unless Steam sign-in is on, because IDs can be faked. The same is true for the list of allowed IDs, but there it only warns nobody; a password is safer.
- It asks an outside service for its public address at start and writes an invite link with it to the log.
- An empty skin name was accepted by the server; not checked with a real player.
