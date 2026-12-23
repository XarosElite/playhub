# Starbound (`starbound`) handoff notes
Status: CAN'T BE TESTED HERE (needs a Steam account that owns the game). api/games/starbound.yaml (20 settings) and scratchpad/tests/starbound.json (runs: []) are written.

## Findings
- Tested with steamcmd in the image, 2026-12-23: app 211820 says "fully installed" to an anonymous login but sends no files; app 533830 (server tool)
  says "No subscription". A full LinuxGSM auto-install with an anonymous login also ends in "Success!" without files, so `setup` checks for
  linux/starbound_server, removes the install marker and retries after 5 minutes.
- Sizes from api.steamcmd.net/v1/info/211820: about 740 MB download, 1.1 GB installed on Linux.
- Config: serverfiles/storage/starbound_server.config (JSON), changed with jq (in the image). Bans and the owner's own accounts and keys are kept.
  Keys checked against LinuxGSM's Game-Server-Configs sb/starbound_server.config and the OpenStarbound source (a fork, not the official binary).
- No plain server password in the game: it has accounts (serverUsers). SERVER_PASSWORD makes one shared account and blocks anonymous joins.
- TCP 21025 is the game, UDP 21025 the a2s query. LinuxGSM's template turns RCON (21026) on, setup turns it off.
- Workshop mods: LinuxGSM's `workshopmods`, applied by the image's UPDATE_ON_START. UPDATE_CHECK is 0 to avoid hourly Steam logins.

## Tested in the image, without the game
setup twice with awkward values, emptied again, broken JSON, missing config, missing server files; dry run.

## Doubts / left
- Real start, a2s answer, joining, Workshop mods, memory (1.5/4 Gi is an estimate) and special characters in the Steam password with a real login.
- From LinuxGSM's core_dl.sh: a failing login is tried about 10 times per install, and lib/linuxgsm.sh repeats that after a minute. Steam may
  rate-limit the address. A shared fix would be to wait longer or stop when the log says the login failed.
- Steam Guard codes can't be entered.

## Final report
CAN'T BE TESTED HERE. Image ghcr.io/gameservermanagers/gameserver:sb, port 21025 TCP (game) + UDP (query), 20 settings, about 1.8 GB with the image.
Setup and dry run are tested, the real server was never downloaded or started. Before a real test: a Steam account that owns Starbound, with Steam Guard off.
