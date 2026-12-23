# satisfactory

- Image: indifferentbroccoli/satisfactory-server-docker:latest (v2.0.1, 140 MB). Runs as uid 1000 (needs a volume it can write; no fsGroup in shared code). DepotDownloader, app 1690800, 1.5 GB download, 2.9 GB on disk. Fallback: wolveix/satisfactory-server (starts as root, can claim the server).
- Volume /satisfactory; saves are in ~/.config/Epic/FactoryGame/Saved/SaveGames, so `setup` must link them into the volume.
- Ports: GAME_PORT udp+tcp (no remapping), RELIABLE_PORT tcp.
- Name, passwords, autosave etc. are only settable over the server's HTTPS API: plan is a background script from `setup` using -ini:Engine:[SystemSettings]:FG.DedicatedServer.AllowInsecureLocalAccess=1 (wiki Dedicated_servers/HTTPS_API).
- ServerSettings.<port>.sav is named after the port.
