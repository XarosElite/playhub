# Terraria (`terraria`) handoff

Status: READY TO TEST

## Done
- `api/games/terraria.yaml` (32 settings) and `scratchpad/tests/terraria.json` (3 runs). Dry runs OK for all three.
- `setup` tested in the image with the image's own config, install and mod scripts: twice with awkward values, emptied again, and switched between Terraria and tModLoader and back. The game itself was never started.

## Findings
- Image `indifferentbroccoli/terraria-server-docker` (386 MB, updated 2026-12-12), source on GitHub under the same name. Volume /terraria, needs PUID/PGID. Downloads Terraria (57 MB, now 1.4.6.2) or tModLoader (61 MB + .NET) at every start. If that fails it goes on with what is there.
- It writes serverconfig.txt from scripts/templates/serverconfig.txt.template (envsubst) at every start. `setup` replaces that template, because it lacks special seeds, Journey permissions, backups and slow liquids.
- Settings were checked in the config parser of the decompiled TerrariaServer.exe 1.4.6.2 and tModLoader v2026.10.3.1 (output in scratchpad/terraria-src/dec, can be deleted). The password is URL-decoded, so `setup` writes % as %25. `priority=1` does nothing (length bug), so it isn't offered.
- 1.4.6 listens on TCP and also UDP (GNS) on the same port. tModLoader is TCP only.
- Special seeds are not in tModLoader (1.4.4.9). It can't open worlds of newer Terraria either, so its worlds are in worlds-tmodloader. When the type changes, `setup` removes the other program's files, not worlds or mods.

## Left
- The test queue. Look for: UDP listening in runs 1 and 2; run 2's probe should show 25 (password wanted), then a reply of type 03 (password accepted); the .wld header should show the seed; run 3 should load RecipeBrowser.

## Doubts
- The game runs as root and the image does chown -R /terraria at start (NFS with root_squash).
- Mod dependencies are not downloaded by themselves.
- 6 GB limit and 1 GB request are estimates, not measured.

## Final report
READY TO TEST. 7777 TCP+UDP, 32 settings, about 0.5 GB download, 3 test runs (default, changed settings, tModLoader with a mod). Open: the real game was never started; memory figures are estimates.
