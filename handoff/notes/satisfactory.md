# satisfactory

- Image: indifferentbroccoli/satisfactory-server-docker:latest (v2.0.1, 140 MB). Runs as uid 1000 (needs a volume it can write; no fsGroup in shared code). DepotDownloader, app 1690800, 1.5 GB download, 2.9 GB on disk. Fallback: wolveix/satisfactory-server (starts as root, can claim the server).
- Volume /satisfactory; saves are in ~/.config/Epic/FactoryGame/Saved/SaveGames, so `setup` must link them into the volume.
- Ports: GAME_PORT udp+tcp (no remapping), RELIABLE_PORT tcp.
- Name, passwords, autosave etc. are only settable over the server's HTTPS API: plan is a background script from `setup` using -ini:Engine:[SystemSettings]:FG.DedicatedServer.AllowInsecureLocalAccess=1 (wiki Dedicated_servers/HTTPS_API).
- ServerSettings.<port>.sav is named after the port.
- API facts checked on real 1.2.5 servers: github Naftaliro/kestrels-nest docs/SATISFACTORY.md, TheCrowBro/Valheim-Easy-Server- internal/games/satisfactory/FACTS.md; option names/values: TrollyLoki/jicsit server-https/*.java. All names also found in the server's own .so files.
- Design (changed): no AllowInsecureLocalAccess. A perl script (no jq in the image) claims the server, keeps an API token in the volume, sets name/passwords/options, creates or loads the world; `setup` stays PID 1 and saves the world on stop.
- yaml written; next: test setup against a fake API in python (satisfactory-src/fake.py), then test plan

# Final report
STATUS: READY TO TEST (the real game was never started). Files: /tmp/claude-1000/s/563019185463/scratchpad/wt/games/api/games/satisfactory.yaml, /tmp/claude-1000/s/563019185463/scratchpad/tests/satisfactory.json (2 runs)
Image: indifferentbroccoli/satisfactory-server-docker:latest (as asked; 0.35 GB, kept, last push 2026-12-12). Fallback: wolveix/satisfactory-server, which starts as root.
Ports: GAME_PORT udp+tcp (7777) and RELIABLE_PORT tcp (7778), both on the public number. The game's admin API shares the game's TCP port and players need it, so it can't be hidden. status_query none: the game doesn't speak a2s.
Settings: 35 (4 common, 31 own). ADMIN_PASSWORD is required, because anyone could claim an unclaimed server; try-game needs --set ADMIN_PASSWORD=...
Download: about 1.7 GB (game 1.5 GB, 2.9 GB on disk). Resources 4Gi request, 12Gi limit, 15Gi storage: from the image's and wiki's advice, not measured.
Design: name, passwords, world and options exist only in the game's HTTPS API, so `setup` writes a perl script (no jq in the image) that claims the server, applies them and creates or loads the world. `setup` stays PID 1: it updates the game (starts the installed version if Steam fails), saves the world on stop, and starts the game again when it exits with 0. An API token is kept in the volume (/satisfactory/.playhub, mode 700).
Verified: dry run; setup in the real image with a fake game and a fake API I wrote: first start, restart, awkward values, emptied and swapped passwords, new port, lost token, failed update, switching worlds, Creative Mode on and off. Option names were found in the server's own .so files.
Not verified: everything against the real API. Request formats and values come from the wiki and three GitHub projects, two of which report runs on real 1.2.x servers. My fake API repeats those assumptions.
Doubts: (1) "DuneDesert" without a space comes from one project, others use "Dune Desert"; run 2 uses it, check startloc in its log. (2) The format of the API token in the RunCommand answer; without it, changing the admin password later fails with a log line. (3) Whether the autosave, tick rate and crash report -ini options take effect.
Kubernetes: the image runs as uid 1000, so the volume must be writable for it (no fsGroup in shared code); otherwise it logs that and exits.
Behaviour: PlayHub's name, passwords and options overwrite in-game changes at each start. Left out: the image's raw bandwidth settings (Network Quality covers them) and the daily restart time. Mod dependencies must be listed by hand.
