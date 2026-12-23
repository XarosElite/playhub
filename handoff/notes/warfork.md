# Warfork (`warfork`)
Status: setup and server checked by hand, PlayHub run in the test queue.
- LinuxGSM `wf`, app 1136510 (anonymous), 860 MB, about 85 MB of memory with 4 bots.
- wfserver.cfg gets one line, `exec playhub.cfg`. Each game mode has its own file (configs/server/gametypes/<mode>.cfg) that is read after that and sets maps and limits, so ours (playhub_mode.cfg) is called from the last line of the chosen one. The line is taken out again when the mode changes.
- The second port (TCP) is the server's own small web server: players get missing maps and recordings from it.
- A setting with a \ or ; and names over 63 bytes are thrown away by the game, so setup cleans them. A " can't be written.
- 20 settings read back on the real console in Capture the Flag, Clan Arena and Team Deathmatch: right.
- Our setup always empties the remote control password.
- Not checked: whether it answers Steam's status query (it may, once it is signed in to Steam). `status_query` is none.
- Rekt and Tutorial are left out of the modes.
