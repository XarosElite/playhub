# Starbound (`starbound`) handoff notes
Status: writing. Image ghcr.io/gameservermanagers/gameserver:sb works.
## Findings
- Needs a Steam account that owns the game (tested with steamcmd in the image, 2026-12-23): app 211820 anonymously says "fully installed" but
  downloads nothing (only steamapps/), app 533830 (dedicated server tool) says "No subscription". So no real test here: runs: [].
- LinuxGSM installs 211820 with steamuser/steampass. Config: serverfiles/storage/starbound_server.config (JSON).
- Game TCP 21025, Steam-style query UDP 21025 (runQueryServer), RCON 21026 (must stay off).
## Left
yaml, setup test in image, dry run, tests/starbound.json
