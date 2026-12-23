# factorio: notes (work in progress)

Image: factoriotools/factorio:stable (2.1.28 on 2026-12-21, auto-updated, 30M pulls, 133 MB download, 402 MB on disk). Source: https://github.com/factoriotools/factorio-docker. didstopia/factorio-server exists but was not compared in depth.
Entrypoint /docker-entrypoint.sh, runs as root, chowns /factorio, drops to uid 845 with setpriv. jq, awk, curl are in the image.

Findings (from the image's scripts and data/*.example.json)
- PORT env sets the UDP port. RCON always listens in the container with a random password; the health check uses it. Don't publish it.
- server-settings.json, server-adminlist.json, server-whitelist.json in /factorio/config: written by `setup` with jq.
- Public listing without username and token stops the server, so setup must only turn it on with both.
- The whitelist flag is always passed. Plan: remove the whitelist file when the form's list is empty.
- `find $SAVES` = 0 saves: the image creates a world from map-gen-settings.json and map-settings.json. The game always loads the newest file in /factorio/saves.
- Plan for several worlds: /factorio/saves is a symlink to /factorio/worlds/<name>.
- Plan for presets: setup writes the preset's values (data/base/prototypes/map-gen-presets.lua) to the two json files, not PRESET, as it is unclear how PRESET mixes with other settings.
- Mods: names go in mods/mod-list.json, UPDATE_MODS_ON_START=true downloads them (needs USERNAME and TOKEN), not their dependencies. update-mods.sh forgets to skip the built-in "recycler": set UPDATE_IGNORE=recycler.

Left: yaml, setup test without the game, test plan tests/factorio.json.
