# Insurgency: Sandstorm (`insurgency_sandstorm`) handoff notes

Status: ready to test. Setup tested in the image with every mode, awkward values and emptied values; all scenarios exist in the game files.

- Image ghcr.io/gameservermanagers/gameserver:inss (1.04 GB). LinuxGSM name inssserver, Steam app 581330, anonymous, about 4.1 GB download, 4.9 GB on disk.
- LinuxGSM passes start options only (map?Scenario=..?MaxPlayers=.. -Port -QueryPort -hostname) and turns RCON on by default, so startparameters must be replaced.
- Game settings: Insurgency/Saved/Config/LinuxServer/Game.ini (blank after install); Insurgency/Config/Server/Admins.txt, MapCycle.txt.
- Sources: official admin guide (web.archive.org 20230118004151 of insurgencysandstorm.mod.io/guides/server-admin-guide); the real server binary and pakchunk0 (DepotDownloader, depot 581333) in scratchpad/insswork: str.txt (binary strings), ini/ (default config), scen.json (every scenario, its level and mode), rules.json (defaults per mode from goxy701/insurgency-sandstorm-mod-launcher).
- Without a map cycle the server plays versus maps after the first match, so setup writes a cycle for the chosen mode.
- Mods left out: since 1.20 the server needs its own mod.io account and a one-time code sent by e-mail.
- Plan: setup resolves map + mode + side to a scenario, writes the start options to a file that LinuxGSM's config reads, writes Game.ini, the map cycle, Admins and Motd files.
