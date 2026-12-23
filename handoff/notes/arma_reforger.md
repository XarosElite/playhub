# Arma Reforger (`arma_reforger`) handoff notes

Status: yaml written; setup test and test plan in progress. The game was never started.

- Image ghcr.io/gameservermanagers/gameserver:armar (1.05 GB), Steam app 1874900, anonymous. Download 9.3 GB, installed 12 GB (api.steamcmd.net).
- Config: /data/serverfiles/armarserver_config.json (LinuxGSM _default.cfg). The game checks it strictly.
- The official wiki blocks automated reads. Keys and limits come from github.com/nick100lay/arma-reforger-server-config-utils (checked by its author against server 1.8.0.13) and github.com/acemod/docker-reforger (launch_config.py).
- Persistence keys go in game.gameProperties.persistence (acemod code, loafhosts guide).
- serverMinGrassDistance 0 is rejected, so the key is left out.
