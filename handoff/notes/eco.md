# Eco (`eco`): handoff notes

Status: in progress. No yaml or test plan yet.

## Findings
- `indifferentbroccoli/eco-server-docker` doesn't exist (checked Docker Hub and their GitHub organisation).
- Use the developer's own `strangeloopgames/eco-game-server:latest` (850k pulls, updated 2026-12-21, about 260 MB compressed, 715 MB unpacked). The game is in the image, nothing to download. Runs as root, has jq. WORKDIR /app, CMD `./EcoServer --nogui`, VOLUME /app/Storage.
- Ports in Configs/Network.eco: game 3000/udp, web 3001/tcp (needed by the client), RCON 3002 and Steam 3003 (don't expose).
- Settings are JSON in /app/Configs/<Name>.eco. The image only ships <Name>.eco.template. Holiday isn't valid JSON (`new Date(...)`), don't pass it to jq.
- The server needs a login: `-userToken=<token>` (made on play.eco), or `-offline`. Source: strings in the EcoServer binary.
- Env vars seen in the binary, not checked yet: ECO_REMOTE_ADDRESS, ECO_GAME_SERVER_PORT, ECO_WEB_SERVER_PORT, ECO_RCON_SERVER_PORT, ECO_STEAM_SERVER_PORT, ECO_ADMIN, ECO_SERVER_ID, ECO_STORAGE_TYPE.
- mod.io mods: ids go in ModKit.eco `SubscribedMods`, `ModUpdateMode: Install`; they load after one more restart. Source: /app/Mods/README.md.

## Plan
- data_path /app/Storage; make /app/Configs and /app/Mods/UserCode links into it; write settings with jq in `setup`, starting from the templates.

## Left
- Check keys, enums and env vars in the decompiled code (scratchpad/eco/src, made with ilspycmd), then yaml, dry run, setup test, scratchpad/tests/eco.json.

## Doubts
- What works without a token (`-offline`) is unknown.
- Whether the server follows the links to Configs and UserCode must be tested.
