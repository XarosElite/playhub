# Arma 3 (`arma_3`) handoff notes
Status: written. Setup tested in the image (defaults, odd values, emptied values, failed mission download) with setuptest.py. The game itself can't run here (needs a Steam login).

## Findings
- Tested with steamcmd in the image, 2026-12-23: app 233780 with an anonymous login gives "No subscription"; Workshop item 450814997 (app 107410) gives "Failure".
- Sizes from api.steamcmd.net/v1/info/233780: 2.3 GB download, 5.4 GB installed (Linux). Branch creatordlc adds about 16 GB.
- LinuxGSM (image modules workshop_core.sh, command_update.sh, check.sh): `workshopmods` is installed to serverfiles/workshop at UPDATE_ON_START and added to -mod=.
- Ports follow -port: +1 query, +2 Steam, +3 unused, +4 BattlEye (LinuxGSM info_game.sh).
- community.bistudio.com answers scripts with a Cloudflare challenge (403), so other sources are used for the settings.
