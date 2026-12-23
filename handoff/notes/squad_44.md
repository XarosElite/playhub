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
