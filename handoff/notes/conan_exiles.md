# Conan Exiles Enhanced (`conan_exiles`) handoff

Status: FIXING, being retested after the first real run ran out of memory

## Done
- `api/games/conan_exiles.yaml` (63 settings), test plan `tests/conan_exiles.json` (3 runs). It also replaces the planned `conan_exiles_enhanced`: Steam's public Linux server is Enhanced (UE5), the old game has no Linux build.
- `setup` tested with the image's real scripts and a fake server: awkward values, twice, emptied again, Siptah switched on and off.

## Findings
- Image `indifferentbroccoli/conan-exiles-enhanced-server-docker` ("bOSS" = broccoli Open Source Software), 405 MB, plus a 3.8 GB game download.
- First real run: ready in 75 s, ports and a2s fine. About 3 minutes later the kernel killed the server at the 8 GiB test cap (8.3 GB held, no players). Not a crash, and not caused by `setup` or the image.
- Exiled Lands and Isle of Siptah are now one map, both loaded by default. `[Regions] ExcludedRegions=IsleOfSiptah` in Engine.ini leaves Siptah out and needs less memory (exiles-enhanced.inflexion.io/servers/regions). Siptah is a paid DLC, so it is off by default.
- Settings: exiles-enhanced.inflexion.io/servers/settings, and key names found in the server program. The game rewrites ServerSettings.ini at the start and drops optional settings that equal its own default.
- RCON is always on in this image. Its port isn't published, and `setup` sets a random password.

## Left
- Retest, then set the memory request and limit from the measured use.
- Does a mod load? The image writes `*ID\name.pak` to modlist.txt.

## Doubts
- PvP and raid hours are assumed to be UTC.
