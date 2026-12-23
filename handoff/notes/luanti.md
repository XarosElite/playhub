# Luanti (`luanti`) handoff

Status: IN PROGRESS (researched, writing yaml)

Image choice: `ghcr.io/luanti-org/luanti` (the project's own, 67 MB, Alpine, uid 30000, has curl/unzip/awk). The LinuxGSM image (tag `luanti` exists, ~1 GB) downloads a third party's server build (github.com/rollerozxa/luantiserver) and Minetest Game 5.8.0 only.
Findings (source 5.18.1): image has no game, so `setup` downloads one from ContentDB (content.luanti.org/packages/AUTHOR/NAME/download/?engine_version=X redirects to .../releases/ID/download/, so no JSON needed). Mods in WORLD/worldmods load without enabling. A world belongs to one game. Config: "key = value"; a value of just `{` or `"""` would break the file. The `name` setting makes that player admin, but whoever joins first with it picks its password, so a small mod sets it.
