# humanitz: the agent's final report

STATUS: READY TO TEST. The game has not been started.
Image: indifferentbroccoli/humanitz-server-docker:latest (April 2026, 348 MB, native Linux server from the game's "linuxbranch" beta). Files: /tmp/claude-1000/s/563019185463/scratchpad/wt/games/api/games/humanitz.yaml and /tmp/claude-1000/s/563019185463/scratchpad/tests/humanitz.json (2 runs).
Ports: 7777/udp game (PORT), 27015/udp query (QUERY_PORT, a2s status). Both listen on the public ports. RCON is kept off.
Settings: 76. All ini keys and defaults come from the REF_GameServerSettings.ini shipped with the current server; a script checked that the game-setting defaults match it.
Download: about 1.6 GB (1.14 GB game, plus image). No Steam account needed.
Verified: the dry run passes for the defaults and both test runs. The setup script plus the image's real init.sh and start.sh ran twice in a container, with the downloader and game replaced by stubs. That covered quotes, spaces, $, &, / and \, then emptied values. The ini, the text files and the game's arguments came out right.
How it works: setup does the install itself (then UPDATE_ON_START=false) and rebuilds GameServerSettings.ini from the REF file at each start, so direct edits to that ini are lost. It also patches start.sh, because the image loses STEAM_SERVER_NAME when it switches user.
Doubt, admins and reserved slots: AdminList.txt and F_ReservedSlots.txt follow the game's ReadMe. One hosting guide says the admin list doesn't work, and the exact ID format (plain SteamID64) is unconfirmed. Checking needs a real player. /adminaccess with the password is the documented alternative.
Doubt, passwords: " and \ are escaped in the usual Unreal way; whether the game reads that back correctly is untested. In the server name, " becomes ' and \ is dropped.
Doubt, resources: 5Gi request and 10Gi limit rest on one host's figure of about 5 GB idle; the 24 player maximum also comes from hosting sites. The test prints memory use, so adjust after it.
Doubt, stopping: the image sends SIGTERM and I don't know if the game saves on it. Up to one autosave interval (default 5 minutes) could be lost.

12-24: the run "failed" only because the test waited for "Session created", which this version never logs. The server was up in 15 seconds with the game port open; the test now waits for "Creating EOS Session". Not known: whether Epic's session really gets listed. A leftover that turned RCON on is removed.
- 12-24: both runs OK, settings arrive. The game raises SaveIntervalSec=30 to 60, so the form starts at 60.
