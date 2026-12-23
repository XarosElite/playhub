# Wreckfest (`wreckfest`)
Status: READY TO TEST through PlayHub. Started by hand in the image with our setup: "Server connected.", takes 0.5 GB, stops in 2 seconds, the saved server state shows our name, password and track.
- Windows server (361580, 5.7 GB, no account) in Wine, in the image indifferentbroccoli/vrising-server-docker because it has Wine 11 and DepotDownloader. Its own scripts aren't used. Nothing else is needed: it also runs without a display.
- The Wine files (1.4 GB) are kept in the volume, as making them takes a minute.
- xvfb-run hangs as process 1 of a container.
- Its console has no output; the log file is shown instead.
- In the test only GAME_PORT and 27017 (Steam, outgoing) were open, not the query and steam port. It doesn't answer Steam queries, so no status. Not known: whether the server list shows it.
- Track lists (race and arena) are the ones in the program. Two tracks have no known display name (urban08_1, urban09_1).
- Left out: car_restriction and weather (no list of valid names), mods (have to be copied to the server).
- Wreckfest 2 is another server.
