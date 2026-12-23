# Bellwright (`bellwright`) handoff notes

STATUS: READY TO TEST. Yaml and tests/bellwright.json are written; the game itself has never been started.

## Findings
- Image `indifferentbroccoli/bellwright-server-docker:latest` (2.8 GB, from 2026-12-10, about 440 pulls). Windows server under Wine, user 1000. Its scripts are identical to GitHub's.
- Steam app 4664430, downloaded without a login: 3.4 GB, 5.8 GB on disk (steamcmd.net). Checked again at every start.
- Ports UDP: game, query, ping. The admin port 27266 must be on inside the container: the image applies world-settings.json and saves on stop through it. The server gets a random secret from `setup`, also in /tmp/.mist_admin_secret, where bw-admin.sh looks.
- Password: passed as MIST_SERVER_PASSWORD, which the server's exe contains. It allows any characters and stays off the command line.
- PLATFORM is fixed to Crossplay: the exe says Steam mode without -SteamServer=1 is LAN only, and the image can't pass that. Steam players can join Crossplay (github.com/m3thyl/bellwright-server README).
- Crossplay doesn't answer Steam queries (low.ms knowledge base), so status_query is none. Max 45 players is from there too.
- 23 world settings with ranges: image README and m3thyl's admin guide agree.
- Keep items on death: console variable mist.DisableDeathItemDrop, name and help text are in the exe. Set in Engine.ini; whether the game reads it there is untested.

## Tested without the game
Dry run; `setup` in the image: first start, repeated, awkward values, damaged JSON, CRLF ini, back to defaults. The image's sync_settings with a stubbed admin tool. In that test `rm` was a no-op, so only the helper's temp file cleanup wasn't exercised.

## Doubts
- 8 GB is the README's minimum; tests here are capped at 8 GB.
- Query port may stay closed in Crossplay, so the test plan has --unchecked query.
- A double quote in the server name becomes a single one. A comma may cut the name short: see the second run.
- Docker stops after 30 s, the image waits up to 75 s for the save.
- Kubernetes: uid 1000 must be able to write the volume (no fsGroup in shared code).
- Scratch files (exe, sources, setup test) are in scratchpad/bw, about 200 MB, and can go.

## Final report
READY TO TEST. 33 settings, UDP ports 7777, 27015, 27265 (public port = container port), about 4.6 GB for image and game. Dry run repeated after the pause: fine. No containers or processes left. The image (2.8 GB) is kept.
