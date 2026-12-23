# Running With Rifles (`running_with_rifles`)
Status: CAN'T BE TESTED HERE. The server is part of the game (app 270150), Steam only gives it to an account that owns it. TELL USER.
- LinuxGSM `rwr`. The settings are in the game's AngelScript start script; `setup` writes a changed copy (playhub.as) next to it and leaves the original alone.
- Names of the start_server attributes: from what LinuxGSM reads out of the script. Names of the rules (m_friendlyFire etc.): from UserSettings in public mods that carry a copy of the game's script.
- Setup was tested in the image on a script I wrote after these, NOT on the real one: default, odd characters, deathmatch, a script without start_server. If the real one differs, the server starts with the game's own settings and says so in the log.
- To check with a real account: the first start, that the port is the public one, that the rules are taken over, the stop.
