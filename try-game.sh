#!/usr/bin/env bash
# Starts one game from the catalog for real, checks that players could reach it, and removes it again:
#   ./try-game.sh terraria
#   ./try-game.sh terraria --set MAX_PLAYERS=8 --restart --follow
#   ./try-game.sh --help
set -euo pipefail
cd "$(dirname "$0")"
image=playhub-try-game
docker build -q --target test -t "$image" api >/dev/null
exec docker run --rm --init --network host -v /var/run/docker.sock:/var/run/docker.sock -v "$PWD:/repo:ro" \
    -e PYTHONDONTWRITEBYTECODE=1 --entrypoint python "$image" /repo/tools/try_game.py "$@"
