# ark_survival_evolved: the agent's final report

STATUS: READY TO TEST. The game has never been started; my queued run was stopped before it got a container, so there are no real-run results.
Files: /tmp/claude-1000/s/563019185463/scratchpad/wt/games/api/games/ark_survival_evolved.yaml and /tmp/claude-1000/s/563019185463/scratchpad/tests/ark_survival_evolved.json (2 runs).
Image: ghcr.io/gameservermanagers/gameserver:ark (1 GB, kept). Ports, all UDP: game 7777, raw 7778 (the game always uses game port + 1), query 27015 (a2s status). RCON is not enabled.
Settings: 63 in the loaded catalog, written to GameUserSettings.ini and Game.ini or passed as start parameters.
Size: about 11 GB download including the image, 23 GB installed (Steam depot data). Storage is set to 50Gi. RAM is my estimate, not measured: 6Gi request, 12Gi limit. try.py caps it at 8Gi here, so an out-of-memory stop in the test would not prove the yaml wrong.
Verified: the dry run passes. The setup script ran in the real image on LinuxGSM's config template: awkward values twice (identical result), then defaults with values emptied (cleared correctly). The start line expands as intended, and user text never reaches it.
Setting names, sections and most defaults come from the ARK Server Manager source and LinuxGSM's template, because the ARK wiki blocks automated access. Run 1 checks each name against the server binary and prints "NOT IN BINARY" for any that are missing.
Run 2 checks changed settings, one Workshop mod, and whether stopping saves the world. Still unknown: whether mods download on Linux, whether the game reads quotes and symbols in names and passwords correctly, and whether 7200 s is enough.
Aquatica's level name comes only from a search summary of the wiki; run 1 lists the map files, so remove it if it isn't there.
My choices: an empty admin password becomes a new random one at every start. Epic crossplay is off by default (LinuxGSM has it on); when on, it uses the public IP LinuxGSM looks up online. Setup raises the open-file limit to the container's hard limit, as the default here is 1024.
