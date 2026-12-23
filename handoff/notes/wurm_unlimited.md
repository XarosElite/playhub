# Wurm Unlimited (`wurm_unlimited`) handoff notes
Status: in progress. The real game was never started.
- Image ghcr.io/gameservermanagers/gameserver:wurm (1.43 GB, built 2026-12-19). Steam app 402370.
- LinuxGSM passes everything as start parameters (start=Creative adminpwd=.. queryport=.. ...). World settings live in sqlite (serverfiles/<world>/sqlite/wurmlogin.db, table SERVERS).
- Next: install (not start) into scratchpad/wurm/data, read server.jar, write yaml, test setup, write tests/wurm_unlimited.json.
