# Avorion (`avorion`) handoff
Status: in progress
- Image ghcr.io/gameservermanagers/gameserver:av (LinuxGSM). App 565060, anonymous download.
- All settings are in /data/serverfiles/galaxy/avserver/server.ini (INI). LinuxGSM starts with --galaxy-name avserver --datapath.
- Example ini (2.3.1): GameServerManagers/Game-Server-Configs av/server.ini
- Looking at the game files in docker volume `playhub-itest-avorion-look` (container playhub-itest-avorion-dl); remove both when done.
