# Quake Live (`quake_live`)
Status: READY TO TEST. The game itself has not been started yet.
- Image ghcr.io/gameservermanagers/gameserver:ql, Steam app 349090, anonymous. A2S on the game port.
- Everything is from the game's server.cfg, server_readme.txt and mappool*.txt (scratchpad/qlwork/dl).
- Remote control (ZeroMQ, TCP) is turned off. Match rules belong to "factories"; making own ones from the form is left out.
- Setup tested in the image: defaults, odd values, each kind of map list, a ban made in the game survives.
- Check in the test: the port and the settings are taken over (LinuxGSM's qlserver.cfg sets 27960 first, playhub.cfg comes last).
- First test: net_port and sv_maxclients in playhub.cfg came too late, so the server stayed on 27960. They are start options now.
