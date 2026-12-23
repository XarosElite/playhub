# Project CARS (`project_cars`)
Status: READY TO TEST through PlayHub. Started by hand in the image with our setup, with default and odd values.
- Image ghcr.io/gameservermanagers/gameserver:pc, Steam app 332670, anonymous, 8 MB.
- Names of tracks, classes and settings come from the running server's own lists (/api/list/...). Steam's status question is answered on the query port (seen).
- The server comes with race rotation in Lua (sms_rotate); PlayHub writes its config at every start, and only the marked lines of pcserver.cfg.
- It uses 11 MB of memory. The game port only opens while a session runs.
- The server escapes nothing in names, so " and \ are removed.
- The game port is only opened once a player starts a session, so the test skips it.
