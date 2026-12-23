# Mindustry (`mindustry`) handoff

Status: READY TO TEST

## Done
- `api/games/mindustry.yaml` (47 settings) and `scratchpad/tests/mindustry.json` (2 runs). Dry runs OK.
- `setup` and the start script it writes were run in the image with a stand-in for `java` that logs the console commands and opens the port: defaults, awkward values, a map that doesn't exist, emptied again, resuming a save, crash, stop, own maps, mods from GitHub. The real server was never started.

## Findings
- No community image is good. ich777/mindustry-server: rebuilt monthly, but its default is an open web console. jonathanlo411/mindustry-beta-server: follows releases, but has Java 8 and the current jar needs 17. The others stopped at version 146 or before. So: eclipse-temurin:21-jre and server-release.jar (19 MB) from github.com/Anuken/Mindustry, kept in /data/server.
- Settings and commands were checked in the source of v160.9: ServerControl.java, Administration.java (Config), Rules.java, Maps.java, NetServer.java.
- Settings go to the server through its console (a fifo, /tmp/console). Command line arguments can't be used, as they are split at commas.
- The ping answer has the port (NetworkIO.writeServerData), so the server listens on the public one. It is written as a signed short: public ports above 32767 would not work.
- The server doesn't save when stopped and doesn't continue by itself, so the script does both. `loadautosave` picks the oldest save, so the script picks the newest and uses `load`. After a load, rules.hjson is not applied, so the rules are sent again.
- No built-in map except the PvP ones has two teams, so attack mode would be over at once, again and again. Five campaign maps with enemy bases (checked by parsing the files) are downloaded for it.

## Left
- The test queue. Look for: "Map loaded", then "Save loaded" after the restart; "set to" lines with the awkward values; rules.hjson with the rules; no "Unknown config" or "Error parsing rule".

## Doubts
- An emptied rule stays in the running game until the next map.
- Autosave is always on (the game's default is off). Pause While Empty is off as in the game, although on would suit most servers.
- Runs as root. Memory figures are estimates.
- Admin and whitelist need player IDs, and the player must have connected once: a limit of the game.

## Final report
READY TO TEST. eclipse-temurin:21-jre plus the official jar, one port (TCP and UDP, the public one, given in GAME_PORT), 47 settings, about 0.4 GB to download. Checked against the v160.9 source and with a stand-in for the server; the real server is untested.
- Pause While Empty now on by default (coordinator's choice)
