# Romestead (`romestead`) handoff
Status: IN PROGRESS
- Image `indifferentbroccoli/romestead-server-docker:latest` (v1.0.1, small, debian + .NET 8 + DepotDownloader). Installs Steam app 4763510 anonymously into /home/steam/server-files, then writes config.json there from env (no JSON escaping, so `setup` must escape).
- Game's own config.json has one key more than the image writes: SleepThresholdMs (-1).
- Port 8050/udp, env PORT.
- Left: decompile Server.dll for save path, more settings; yaml; test plan.
