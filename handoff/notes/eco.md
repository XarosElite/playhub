# Eco (`eco`): handoff notes

Status: READY TO TEST. `api/games/eco.yaml` and `scratchpad/tests/eco.json` are done. The game itself has not been started yet.

## Choices and findings
- Image `strangeloopgames/eco-game-server:latest` (the developer's own, about 260 MB, game included). `indifferentbroccoli/eco-server-docker` doesn't exist.
- Findings come from the image's files and its decompiled server (scratchpad/eco/src, made with ilspycmd).
- Login: `-userToken=` from play.eco/account, otherwise `-offline`. Players who are online in Eco are refused by an offline server (Client.AuthenticateOnline), so real use needs a token.
- Settings are in /app/Storage/Configs (`-configDir`), changed with jq before each start. Other settings, in-game admins and the server's ID are kept.
- Ports: game udp and web tcp, both listening on their public ports. RCON is off because its password is always empty.
- GameSpeed, CollaborationLevel and SimulationLevel do nothing when only written to the file, so the multipliers are offered instead. The structural integrity presets copy the game's own table (StructuralIntegrityPresets.cs).
- World size and seed are only written when Storage/<world>.eco doesn't exist.
- Mods: /app/Mods links to the volume, and the game's own mod files there are links back to the image.

## Verified without the game
- Dry run; setup with default, awkward and emptied values, an admin added in the game, a broken settings file, an existing world. .NET follows the linked mod folders.

## Left
- Run the test plan. Check memory (3Gi/8Gi is an estimate) and that Medium and Large worlds fit.
- A real token and a player joining can't be tested without an account.

## First real run failed, cause found
- Offline mode couldn't load steamclient.so. Eco's install.sh links it into /usr/lib, the image doesn't. `setup` now makes the link. Being tested (scratchpad/eco/run1.sh, run2.sh).
