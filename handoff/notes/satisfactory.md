# satisfactory

- Image: indifferentbroccoli/satisfactory-server-docker:latest (v2.0.1, 140 MB). Runs as uid 1000 (needs a volume it can write; no fsGroup in shared code). DepotDownloader, app 1690800, 1.5 GB download, 2.9 GB on disk. Fallback: wolveix/satisfactory-server (starts as root, can claim the server).
- Volume /satisfactory; saves are in ~/.config/Epic/FactoryGame/Saved/SaveGames, so `setup` must link them into the volume.
- Ports: GAME_PORT udp+tcp (no remapping), RELIABLE_PORT tcp.
- Name, passwords, autosave etc. are only settable over the server's HTTPS API: plan is a background script from `setup` using -ini:Engine:[SystemSettings]:FG.DedicatedServer.AllowInsecureLocalAccess=1 (wiki Dedicated_servers/HTTPS_API).
- ServerSettings.<port>.sav is named after the port.
- API facts checked on real 1.2.5 servers: github Naftaliro/kestrels-nest docs/SATISFACTORY.md, TheCrowBro/Valheim-Easy-Server- internal/games/satisfactory/FACTS.md; option names/values: TrollyLoki/jicsit server-https/*.java. All names also found in the server's own .so files.
- Design (changed): no AllowInsecureLocalAccess. A perl script (no jq in the image) claims the server, keeps an API token in the volume, sets name/passwords/options, creates or loads the world; `setup` stays PID 1 and saves the world on stop.
- yaml written; next: test setup against a fake API in python (satisfactory-src/fake.py), then test plan
