# Terraria (`terraria`) handoff

Status: IN PROGRESS (research done, yaml next)

## Findings
- Image `indifferentbroccoli/terraria-server-docker` (386 MB, updated 2026-12-12). Source: github.com/indifferentbroccoli/terraria-server-docker. Volume /terraria. Needs PUID/PGID. Downloads the server (57 MB, now 1.4.6.2) at every start, or tModLoader (61 MB + .NET) with TMODLOADER_ENABLED=true.
- It writes serverconfig.txt from scripts/templates/serverconfig.txt.template (envsubst) at every start, so extra settings go into that template as ${VARS}.
- Config parser read by decompiling TerrariaServer.exe 1.4.6.2 (ilspycmd; output in scratchpad/terraria-src/dec, can be deleted). The password is URL-decoded, so % must be written as %25. `priority=1` is ignored by the game (length bug).
- 1.4.6 listens on TCP and, for its new networking (GNS), UDP on the same port. tModLoader (1.4.4.9) is TCP only.
- seed_* and other options only count when a world is created.
- Vanilla and tModLoader can't share /terraria (the image's README warns) and tModLoader can't open worlds of newer Terraria.

## Left
yaml, setup test, test plan.
