#!/usr/bin/env bash
# Tests the production image (static files and the /api proxy) against a stub
# API: first without it, then with it started later. Needs only Docker.
#   ./nginx/test.sh [image]     (builds the production image if none is given)
set -euo pipefail
cd "$(dirname "$0")"

run="playhub-itest-frontend-nginx-$$"
image=${1:-}
cleanup() {
  docker rm -f "$run-web" "$run-api" >/dev/null 2>&1 || true
  docker network rm "$run" >/dev/null 2>&1 || true
  if [ -z "${1:-}" ]; then docker image rm "$run" >/dev/null 2>&1 || true; fi
}
trap 'status=$?; if [ $status -ne 0 ]; then docker logs "$run-web" 2>&1 | tail -20 || true; fi; cleanup "${1:-}"' EXIT

if [ -z "$image" ]; then
  image=$run
  docker build --target production -t "$image" ..
fi

node=(docker run --rm --network "$run" -v "$PWD:/test:ro" node:22-slim node)
docker network create "$run" >/dev/null

# The trailing slash is a likely typo that must not break request paths.
docker run -d --name "$run-web" --network "$run" --network-alias web -e API_UPSTREAM=http://api:8000/ "$image" >/dev/null
"${node[@]}" /test/checks.mjs without-api

docker run -d --name "$run-api" --network "$run" --network-alias api -v "$PWD:/test:ro" node:22-slim node /test/stub.mjs >/dev/null
"${node[@]}" /test/checks.mjs with-api
echo "nginx image: all checks passed"
