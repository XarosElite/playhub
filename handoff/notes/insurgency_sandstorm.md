# Insurgency: Sandstorm (`insurgency_sandstorm`) handoff notes

Status: in progress. The game was never started.

- Image ghcr.io/gameservermanagers/gameserver:inss (1.04 GB). LinuxGSM name inssserver, Steam app 581330, anonymous, about 4.1 GB download, 4.9 GB on disk.
- LinuxGSM passes start options only (map?Scenario=..?MaxPlayers=.. -Port -QueryPort -hostname) and turns RCON on by default, so startparameters must be replaced.
- Game settings: Insurgency/Saved/Config/LinuxServer/Game.ini (blank after install); Insurgency/Config/Server/Admins.txt, MapCycle.txt.
