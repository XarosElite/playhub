# Squad 44 (squad_44)
- Image ghcr.io/gameservermanagers/gameserver:squad44 (1 GB). App 746200, anonymous: 16.5 GB download, 34.8 GB installed (api.steamcmd.net, depot 746202, Feb 2026 build).
- Got only the real config files and the server program with DepotDownloader (filelist) and read the program:
  Server.cfg keys come from the function at 0x2ae4d40; MapVoting and AllowDevProfiling are NOT read any more. Extra ones that are:
  ServerPassword, RaasSeed, VehicleClaimingDisabled, bVehicleTeamRequirementDisabled, bVehicleKitRequirementDisabled, AllowDevAccess.
  Lines starting with # or // are skipped, split at the first =, trimmed, one pair of outer quotes removed, empty value = not set.
  RANDOM= takes ALWAYS, FIRST, anything else is in order. FIXEDMAXTICKRATE= sets t.maxfps.
- Ports: 10027/udp game, 10037/udp query (developer's Steam post); BeaconPort= is read by the program too (join queue, default 15000).
- RCON stays off while Rcon.cfg has no password (shipped so).
- LinuxGSM installs mods from workshopmods into PostScriptum/Plugins/Mods at each start.
- Setup tested in the image with the real config files: defaults, awkward values, second run identical, emptied again, hand edits kept, every map mode.
- Workshop items (app 736220) give their manifest to an anonymous login.

## Final report
STATUS: in the test queue since 12-24. yaml, setup test and dry run done; the game never ran.
Doubts: memory (6Gi/16Gi is a guess; the developer recommends a 32 GB machine), the three vehicle settings, RaasSeed, AllowDevAccess
(names from the program, effect not seen), letters outside ASCII in names, whether the join queue port shows as listening before it is used.
The developer's port list also has query port + 1; not opened, no use of it found.
A game update that replaces a file in ServerConfig comes after setup, so PlayHub's values are back at the next start.

12-24, first real start with default settings: up and answering Steam queries. The game uses Steam's relay (SteamNetDriver), so the game and join queue ports never show as open: the test must not wait for them.

12-24, real run with changed settings and a restart: OK. Name, 7 places, first map Foy RAAS and the Workshop maps are taken over. 2.8 GB memory when empty.
