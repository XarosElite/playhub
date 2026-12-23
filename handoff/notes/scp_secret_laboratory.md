# SCP: Secret Laboratory (`scp_secret_laboratory`)
Status: READY TO TEST. The game itself has not been started yet.
- Image ghcr.io/gameservermanagers/gameserver:scpsl. No Indifferent Broccoli image for this game was found. Steam app 996560, anonymous, about 0.6 GB installed.
- One UDP port, public one through GAME_PORT. No a2s, so PlayHub shows no player count. No server password in the game: the whitelist does that.
- Every key and default was checked in the server's own templates and decompiled code (scratchpad/scpsl).
- Setup tested in the image: defaults, odd values, hand-made changes that must stay, emptied values.
- Config is in a folder named after the port: bans and hand edits would stay behind if a server's port ever changes.
- Only servers verified by the makers are in the server browser; the note tells the owner.
