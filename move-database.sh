#!/usr/bin/env bash
# Moves the database of a PlayHub from before 2.0.0 into a named volume, where
# "docker compose down" can't lose it. Run it once, after getting the new version
# and before starting it. Only for Docker Compose. See "Upgrading" in the README.
set -euo pipefail
umask 077
cd "$(dirname "$0")"

fail() { echo "$*" >&2; exit 1; }
[ -f .env ] || fail "There is no .env here. For a new installation, copy default.env instead."
if grep -q '^POSTGRES_DATA=.' .env; then echo "The database already has its own volume. Nothing to do."; exit 0; fi

containers() {  # containers SERVICE: this installation's, running or not
  docker ps -aq --filter "label=com.docker.compose.service=$1" --filter "label=com.docker.compose.oneoff=False" \
    --filter "label=com.docker.compose.project.working_dir=$PWD"
}
old=$(containers db)
[ -n "$old" ] || fail "There is no database container for $PWD.
If this is a new installation, add this line to .env:  POSTGRES_DATA=db_data
If you ran \"docker compose down\", your data is still in an unnamed volume: don't prune volumes, and see the README."
[ "$(wc -w <<<"$old")" = 1 ] || fail "There is more than one database container: $old"

psql_in() { docker exec -i "$1" sh -c 'psql -v ON_ERROR_STOP=1 -qtA -U "$POSTGRES_USER" "$POSTGRES_DB"'; }
wait_for() {  # over TCP: the image's first start answers only on its socket until it is done
  for _ in $(seq 60); do
    docker exec "$1" sh -c 'pg_isready -q -h 127.0.0.1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' && return
    sleep 1
  done
  fail "The database doesn't start. See: docker logs $1"
}
count() {  # rows in every table
  psql_in "$1" <<<"SELECT tablename, (xpath('/row/n/text()', query_to_xml(format('SELECT count(*) AS n FROM public.%I', tablename), false, true, '')))[1] FROM pg_tables WHERE schemaname = 'public' ORDER BY 1"
}

echo "Stopping PlayHub. Game servers keep running."
for service in api docker-executer; do
  for container in $(containers "$service"); do docker stop -t 930 "$container" >/dev/null; done
done
docker start "$old" >/dev/null
wait_for "$old"

dump="playhub-db-$(date +%Y%m%d-%H%M%S).sql"
volume=$(docker inspect -f '{{range .Mounts}}{{.Name}}{{.Source}} {{end}}' "$old")
echo "Saving the database to $dump"
docker exec "$old" sh -c 'pg_dump --clean --if-exists -U "$POSTGRES_USER" "$POSTGRES_DB"' > "$dump"
before=$(count "$old")

[ -z "$(tail -c1 .env)" ] || echo >> .env
echo "POSTGRES_DATA=db_data" >> .env
trap 'echo "That failed, but nothing is lost: the database is in $PWD/$dump, and still in $volume. See \"Database\" in the README to restore it." >&2' ERR
echo "Starting the database in its new volume"
docker compose up -d --no-deps db
new=$(containers db)
wait_for "$new"
psql_in "$new" < "$dump" >/dev/null
[ "$(count "$new")" = "$before" ] || { echo "The new database doesn't have the same rows." >&2; false; }
trap - ERR

echo "Done, every row is there. Start PlayHub with:  docker compose up -d --build
Keep $dump until you have seen your servers in PlayHub. It contains passwords."
