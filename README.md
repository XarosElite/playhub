# Playhub 2.0

[Release notes](frontend/CHANGELOG.md) · [Upgrading](#upgrading) · [Backups](#backups) · [Releases](#releases)

Playhub 2.0 is a self-hosted game server manager. It runs game servers as Docker containers on one machine, or as pods in a Kubernetes cluster. It provides a web interface to deploy, monitor, and manage dedicated game servers such as Minecraft and Palworld.

## Features

- **Multi-Game Support**: Deploy dedicated servers for 92 games, from Minecraft, Palworld and Valheim to Rust, Counter-Strike 2 and Factorio, each with its own settings in the web interface. Each game is a file in [`api/games`](api/games/README.md), or an entry in `api/games.yaml`, so more can be added without code.
- **Server Lifecycle Controls**: Start, stop, restart, and delete servers directly from the Web UI.
- **Your Choice of Runtime**: Docker on one machine, or Kubernetes with one pod per game server, chosen by an environment variable.
- **Sign-In With Any OpenID Connect Provider**: Google, Authentik, Keycloak and others, several at once if you like.
- **In-Browser Logs and Terminal**: Follow a server's log and open a shell in its container, over WebSockets.
- **Live Monitoring**: Server status, player counts for games that report them, and memory use. CPU use per server is only available with Docker.
- **Task Queue Architecture**: Uses Redis Queue (RQ) to run server operations asynchronously in the background.
- **Port Auto-Assignment**: Every server gets a free port from a range you choose.

## System Architecture

PlayHub consists of these services. Docker Compose runs them on one machine; in a cluster you deploy them yourself, see [Kubernetes](#kubernetes).

- **Frontend**: React, TypeScript, Vite, Mantine UI, and xterm.js terminal.
- **API**: FastAPI backend handling sign-in, server configuration, job enqueuing, system stats, and WebSocket terminal streaming.
- **Redis**: Queue for background jobs.
- **Database**: PostgreSQL storing users, servers, their settings, shares and activity. The worlds are not in it, see [Backups](#backups).
- **Worker** (`docker-executer`): Python RQ worker that creates and controls the game servers, in Docker or Kubernetes. With Compose it only runs when `GAME_RUNTIME=docker`.

- **Docker Proxy**: `tecnativa/docker-socket-proxy` providing restricted access to the Docker daemon. Only with `GAME_RUNTIME=docker`.

[Charts of both versions](#backend-design-architecture) are further down.

## Prerequisites

- Docker and Docker Compose
- User permissions to interact with Docker (`docker` group or elevated access)

## Configuration

Create a `.env` file in the project root based on `default.env`, which describes every variable:

```bash
cp default.env .env
```

Key environment variables in `.env`:

| Variable | Description | Default |
| --- | --- | --- |
| `BUILD_TARGET` | `development` or `production` | `development` in `default.env`, `production` if unset |
| `FRONTEND_PORT` | Port exposed for the Web UI | `4201` (dev) / `80` (prod) |
| `API_PORT` | Port exposed for the FastAPI backend | `8000` in `default.env`, `8001` if unset |
| `POSTGRES_DB` | PostgreSQL database name | `playhub` |
| `POSTGRES_USER` | PostgreSQL user | `playhuber` |
| `POSTGRES_PASSWORD` | PostgreSQL password. Choose your own before the first start: it is set when the database is created | `Blayhub` |
| `POSTGRES_HOST`, `POSTGRES_PORT` | Where the API and the worker reach PostgreSQL | `db`, `5432` |
| `POSTGRES_DATA` | Docker volume the database is kept in. Required with Docker Compose | `db_data` in `default.env` |
| `REDIS_URL` | Redis used by the API and the worker | `redis://redis:6379/0` |
| `GAME_RUNTIME` | Where game servers run: `docker`, `kubernetes` or `none` | `docker` in `default.env`, `none` if unset |
| `COMPOSE_PROFILES` | Starts the services the runtime needs. Keep it at `${GAME_RUNTIME}` | `${GAME_RUNTIME}` |
| `GAME_PORT_MIN`, `GAME_PORT_MAX` | Ports handed out to game servers | `10000`, `10250` |
| `GAME_PUBLIC_HOST` | Address players connect to | detected |
| `PUBLIC_URL` | Address people open PlayHub at | `http://localhost:4201` |
| `SESSION_SECRET` | Signs session cookies, at least 32 characters | none, required to sign in |
| `OIDC_PROVIDERS` | Sign-in providers, see [Signing in](#signing-in) | none, required to sign in |
| `AUTH_ALLOWED_EMAILS` | Only let these email addresses in (comma-separated) | everyone who can sign in |

Compose also publishes Redis (6379, without a password) and PostgreSQL (5433) on the machine. Don't forward those ports, and block them in the firewall if others can reach the machine.

---

## Upgrading

Game servers aren't part of PlayHub's own services, so they keep running and players stay connected while you upgrade. Only the website is away for a moment.

### With Docker Compose

1. [Back up](#backups) the database and `.env`.
2. Get the new version and compare your `.env` with `default.env`, in case there are new variables. The [release notes](frontend/CHANGELOG.md) say what else to do:
   ```bash
   git pull
   git diff ORIG_HEAD HEAD -- default.env
   ```
3. **From before 2.0.0 only:** move the database, see [below](#from-before-200-with-docker-compose).
4. Rebuild and restart:
   ```bash
   docker compose up -d --build
   docker compose logs -f api
   ```

The API adds missing tables and columns by itself when it starts. People stay signed in as long as `SESSION_SECRET` stays the same.

If the worker is busy, `up` waits until it has finished its job, which can take a few minutes.

The database is in the volume `db_data`, so `docker compose down` keeps it. `docker compose down --volumes` deletes it.

PlayHub uses PostgreSQL 18. Another major version can't read its data, so don't change the version of the `db` service without dumping the database first and restoring it into the new one.

### On Kubernetes

1. Back up the database.
2. Build the three images from the same release, e.g. the tag `v2.0.0`, with `--build-arg VERSION=$(./version.sh)`, and tag them with that version.
3. Roll out the API, worker and frontend together. New versions of the API and the worker belong together.
4. If new games were added, check that your network policy and quota allow their ports, memory and storage.

A worker finishes its job before it stops, if its pod has the `terminationGracePeriodSeconds` described [below](#kubernetes).

This project's own deployment does this by itself for every release, see [Releases](#releases).

### What changes for servers you already have

Nothing, until someone changes one of the server's settings and saves. PlayHub then replaces the container or pod, keeps the world, and uses the current game file. Start, stop and restart reuse the old setup. So after an upgrade:

- **New settings and fixes in a game file** reach a server the next time its settings are changed.
- **New settings start at their default.** On Minecraft 1.21.9 and newer, for example, command blocks are turned off unless you tick them, and the form's values replace what you edited by hand in `server.properties`.
- **More storage** in a game file only counts for new servers on Kubernetes; an existing volume keeps its size.
- **The game's image**: Docker keeps using the one it has. Run `docker pull <image>`, then change a setting. Kubernetes checks for a newer image at each start if the tag is `latest`.

If a server can't start with its new settings, PlayHub goes back to the old ones.

### From before 2.0.0, with Docker Compose

The database used to be in an unnamed volume, which `docker compose down` followed by `up` left behind. Move it into its own volume once, after `git pull` and before starting the new version:

```bash
./move-database.sh
```

It stops PlayHub (not the game servers), saves the database to a file, starts it in the new volume, checks that every row is there, and adds `POSTGRES_DATA=db_data` to `.env`. Until then, Compose refuses to start with a message that `POSTGRES_DATA` is missing. Don't just add the line yourself: PlayHub would start with an empty database. The old volume isn't deleted.

### From a version without `GAME_RUNTIME`

**Game servers.** Without `GAME_RUNTIME`, the worker isn't started, and creating or controlling servers answers "No game runtime is configured". Add both lines to `.env` to keep using Docker:

```bash
GAME_RUNTIME=docker
COMPOSE_PROFILES=${GAME_RUNTIME}
```

Then upgrade as above. Your game servers and their worlds are kept.

The Docker proxy no longer publishes port 2375, because anyone who could reach it controlled Docker on the machine. If you used that port yourself, use the Docker socket instead.

**Sign-in.** Firebase is replaced by OpenID Connect, see [Moving from Firebase](#moving-from-firebase).

---

## Backups

PlayHub makes no backups. **Deleting a server in PlayHub deletes its world.**

| What | Docker | Kubernetes |
| --- | --- | --- |
| Worlds, mods and the game's own files, one volume per server | Docker volume `playhub-<server name>-data` | PersistentVolumeClaim `gs-<server id>` in `KUBE_NAMESPACE` |
| Users, servers, settings, shares, activity | PostgreSQL, in the volume `db_data` | the PostgreSQL you deployed |
| Configuration and secrets | `.env` | your manifests and Secrets |
| Redis | only jobs, no backup needed | only jobs, no backup needed |

The volume is mounted in the container at the game's `data_path`, e.g. `/data` for Minecraft. For most games it also holds the downloaded game, so it can be tens of gigabytes. Docker normally keeps volumes in `/var/lib/docker/volumes`. Keep a copy of your backups on another machine: they contain passwords.

### Worlds on Docker

Stop the server in PlayHub first, so the world is saved and doesn't change during the copy. For a server named `my-server`:

```bash
docker run --rm -v playhub-my-server-data:/data:ro -v "$PWD":/backup alpine \
  tar czf /backup/my-server.tar.gz -C /data .
gzip -t my-server.tar.gz && echo "the archive is complete"
```

Check the name with `docker volume ls` first: Docker makes an empty volume if you mistype it. Very old servers have an unnamed volume instead; `docker inspect -f '{{range .Mounts}}{{.Name}} {{.Destination}}{{end}}' my-server` shows it.

To restore, stop the server (or create one of the same game and stop it), then replace everything in its volume:

```bash
docker run --rm -v playhub-my-server-data:/data -v "$PWD":/backup:ro alpine \
  sh -c 'gzip -t /backup/my-server.tar.gz && find /data -mindepth 1 -delete && tar xzpf /backup/my-server.tar.gz -C /data'
```

### Worlds on Kubernetes

Find the server's claim:

```bash
kubectl -n playhub-games get pvc \
  -o custom-columns='CLAIM:.metadata.name,SERVER:.metadata.annotations.playhub/server-name'
```

Stop the server in PlayHub, then start a pod that mounts the claim, here `gs-12`:

```bash
kubectl -n playhub-games apply -f - <<'EOF'
apiVersion: v1
kind: Pod
metadata:
  name: playhub-backup
spec:
  containers:
    - name: backup
      image: alpine
      command: [sleep, "86400"]
      resources: { requests: { cpu: 100m, memory: 128Mi }, limits: { memory: 512Mi } }
      volumeMounts: [{ name: data, mountPath: /data }]
  volumes:
    - name: data
      persistentVolumeClaim: { claimName: gs-12 }
EOF
kubectl -n playhub-games wait --for=condition=Ready pod/playhub-backup --timeout=120s

# Back up
kubectl -n playhub-games exec playhub-backup -- tar czf - -C /data . > my-server.tar.gz
gzip -t my-server.tar.gz && echo "the archive is complete"

# Or restore: replaces everything in the volume
gzip -t my-server.tar.gz && kubectl -n playhub-games exec -i playhub-backup -- \
  sh -c 'find /data -mindepth 1 -delete && tar xzpf - -C /data' < my-server.tar.gz

kubectl -n playhub-games delete pod playhub-backup
```

Delete the pod before you start the server again. If your storage can make snapshots, snapshots of stopped servers' volumes are quicker for regular backups.

When a server is deleted, its claim goes too. With the reclaim policy `Retain` the data stays on the storage until you remove it there; with `Delete` it is gone.

### Database

With Docker Compose:

```bash
docker compose exec -T db sh -c 'pg_dump --clean --if-exists -U "$POSTGRES_USER" "$POSTGRES_DB"' > playhub.sql
```

To restore it, which replaces what is in the database now:

```bash
docker compose stop api docker-executer
docker compose exec -T db sh -c 'psql -v ON_ERROR_STOP=1 -q -U "$POSTGRES_USER" "$POSTGRES_DB"' < playhub.sql
docker compose start api docker-executer
```

On Kubernetes, run the same `pg_dump` in your PostgreSQL pod.

**If the database is lost but the volumes are still there**: on Docker, create a server with the same game and exactly the same name, and it uses the old volume with the world in it. The settings have to be entered again. On Kubernetes, back up the old claim and restore it into a new server.

---

## Choosing where game servers run

`GAME_RUNTIME` decides:

| Value | Game servers are | Use it for |
| --- | --- | --- |
| `docker` | containers on the machine running Docker Compose | a single machine |
| `kubernetes` | pods, one per server, on any node with room | a cluster |
| `none` (or unset) | not available; everything else works | trying out PlayHub |

Any other value stops the API and the worker with an error.

### Docker

`COMPOSE_PROFILES=${GAME_RUNTIME}` turns on the Compose profile `docker`, which adds the `docker-executer` and `docker-proxy` services. With any other runtime they are not started, and nothing in PlayHub can reach Docker.

When switching away from `docker`, remove the two services that are still running, with `docker compose --profile docker rm --stop docker-executer docker-proxy`. Servers aren't moved between runtimes.

### Kubernetes

Docker Compose doesn't deploy PlayHub to a cluster, and this repository contains no manifests: they are kept in the separate deployment repository, `AsgardHomelabOps/playhub`. What PlayHub needs from a cluster:

- **The images** built from `api/`, `frontend/` and `docker-executer/`. The API and the worker get the same `GAME_RUNTIME=kubernetes`, `KUBE_*`, `REDIS_URL` and `POSTGRES_*` variables.
- **A namespace for game servers** (`KUBE_NAMESPACE`, default `playhub-games`). It can enforce the `baseline` Pod Security Standard.
- **Service accounts** for the API and the worker with these permissions in that namespace, and none elsewhere:

  | | Resources | Verbs |
  | --- | --- | --- |
  | Worker | `statefulsets`, `services`, `persistentvolumeclaims`, `secrets` | get, list, watch, create, patch, update, delete |
  | Worker | `pods`, `events` | get, list, watch |
  | API | `pods` | get, list, watch |
  | API | `statefulsets`, `pods.metrics.k8s.io` | get, list |
  | API | `pods/log` | get |
  | API | `pods/exec` | get, create |

- **Storage**: a default storage class, or one named by `KUBE_STORAGE_CLASS`. Each server gets a `ReadWriteOnce` volume of `KUBE_STORAGE_SIZE`.
- **A way in for players**, chosen by `KUBE_SERVICE_TYPE`:
  - `NodePort` (default): players connect to any node. `GAME_PORT_MIN` and `GAME_PORT_MAX` must be within 30000-32767.
  - `LoadBalancer`: needs a load balancer such as MetalLB. `KUBE_SERVICE_ANNOTATIONS` can make the servers share one address, e.g. `{"metallb.io/allow-shared-ip": "playhub"}`.
  - `ClusterIP`: only reachable inside the cluster.

  Set `GAME_PUBLIC_HOST` to the address players should use.
- **metrics-server** for memory use. CPU use per server isn't available on Kubernetes.
- **Room for the games.** Each game's `resources` in its file take precedence over `KUBE_CPU_REQUEST`, `KUBE_MEMORY_REQUEST`, `KUBE_MEMORY_LIMIT` and `KUBE_CPU_LIMIT`. Palworld, for one, asks for 8 GB of memory and may use 16 GB; a quota or limit on the namespace must allow that.

Each server is a StatefulSet, Service, Secret (its settings) and PersistentVolumeClaim (its world), all named `gs-<server id>`. A stopped server is scaled to 0 and uses no CPU or memory. Deleting a server deletes its claim; whether the data on the volume goes too depends on the storage class's reclaim policy.

You can run several workers to start more servers at the same time. A worker that is asked to stop finishes its job first, which can take 15 minutes, so give its pod a `terminationGracePeriodSeconds` of at least 930.

Outside a cluster, the API and the worker use your kubeconfig.

---

## Signing in

PlayHub signs people in with OpenID Connect. List the providers you want in `OIDC_PROVIDERS`, using ids of your choice (lowercase letters and digits), and configure each with variables that contain its id in capitals:

| Variable | Description |
| --- | --- |
| `OIDC_<ID>_ISSUER` | The provider's issuer URL. Not needed for the id `google` |
| `OIDC_<ID>_CLIENT_ID` | Client id you get from the provider |
| `OIDC_<ID>_CLIENT_SECRET` | Client secret. Leave it out for a public client |
| `OIDC_<ID>_NAME` | Text on the sign-in button. Default: the id, capitalised |
| `OIDC_<ID>_SCOPES` | Default `openid email profile` |
| `OIDC_<ID>_PROMPT` | What the provider should ask, e.g. `select_account` or `login`. Default: `select_account` for the id `google`, otherwise up to the provider |
| `OIDC_<ID>_PUBLIC_URL` | Offer this provider at another address than `PUBLIC_URL`, see [Several addresses](#several-addresses) |
| `OIDC_<ID>_ALLOWED_EMAILS` | Replaces `AUTH_ALLOWED_EMAILS` for this provider |
| `OIDC_<ID>_TRUST_EMAIL` | `true` treats every email from this provider as verified. Default `false` |

All providers also need:

- `PUBLIC_URL`: exactly the address people open PlayHub at, including the port if there is one, without a path, e.g. `https://playhub.example.com`. In development that's `http://localhost:4201`. From any other address, changes and live updates are refused with a 403.
- `SESSION_SECRET`: at least 32 random characters, e.g. from `openssl rand -hex 32`. Changing it signs everyone out.

Register this redirect URI with each provider: `{PUBLIC_URL}/api/auth/callback/{id}`, e.g. `https://playhub.example.com/api/auth/callback/google`.

Without these settings, or with a mistake in any of them, PlayHub starts but nobody can sign in (503). The API's startup log names the variable at fault. Run `docker compose up -d` after changing them (a plain restart keeps the old values); that also goes for removing someone from `AUTH_ALLOWED_EMAILS`.

Never point an existing id at a different issuer: people are recognised by the id and their account number there, so someone could end up in another person's account. Use a new id instead.

By default everyone who can sign in with a provider can use PlayHub. With Google that's anyone with a Google account, so set `AUTH_ALLOWED_EMAILS`.

### Google

1. In the [Google Cloud console](https://console.cloud.google.com/apis/credentials), configure the consent screen, then create an OAuth client ID of the type **Web application**.
2. Add `{PUBLIC_URL}/api/auth/callback/google` to its authorized redirect URIs.
3. Add to `.env`:

```bash
OIDC_PROVIDERS=google
OIDC_GOOGLE_CLIENT_ID=...apps.googleusercontent.com
OIDC_GOOGLE_CLIENT_SECRET=...
AUTH_ALLOWED_EMAILS=you@gmail.com,friend@gmail.com
```

### Authentik

1. Create an application with an **OAuth2/OpenID** provider: client type *Confidential*, a **Signing Key** chosen (sign-in fails without one), and `{PUBLIC_URL}/api/auth/callback/authentik` as the redirect URI.
2. Add to `.env`, with the application's slug in the issuer (including the slash at the end):

```bash
OIDC_PROVIDERS=authentik
OIDC_AUTHENTIK_ISSUER=https://auth.example.com/application/o/playhub/
OIDC_AUTHENTIK_CLIENT_ID=...
OIDC_AUTHENTIK_CLIENT_SECRET=...
```

Authentik may report emails as not verified, while `AUTH_ALLOWED_EMAILS` and [moving accounts](#moving-from-firebase) need verified ones. `OIDC_AUTHENTIK_TRUST_EMAIL=true` makes PlayHub accept them. **Only set it if people can't change their own email address in Authentik, or choose one that nobody checks when they sign up** (e.g. through an invitation): otherwise they could enter someone else's and take over that person's account. The safer way is an `email` scope mapping in Authentik that returns `email_verified: true` only for addresses you have checked.

### Other providers

Any provider that supports OpenID Connect discovery and the authorization code flow works, such as Keycloak, Authelia, Zitadel or Microsoft Entra ID. `{ISSUER}/.well-known/openid-configuration` must exist, and tokens must be signed with an asymmetric algorithm such as RS256. For example, Keycloak next to Google:

```bash
OIDC_PROVIDERS=google,keycloak
OIDC_KEYCLOAK_NAME=Our Keycloak
OIDC_KEYCLOAK_ISSUER=https://keycloak.example.com/realms/home
OIDC_KEYCLOAK_CLIENT_ID=playhub
OIDC_KEYCLOAK_CLIENT_SECRET=...
```

### Several addresses

PlayHub can be open at more than one address, each with its own providers. For example, Google on the internet and Authentik at home:

```bash
PUBLIC_URL=https://playhub.example.com
OIDC_PROVIDERS=google,authentik
OIDC_GOOGLE_ALLOWED_EMAILS=you@gmail.com,friend@gmail.com
OIDC_AUTHENTIK_PUBLIC_URL=http://playhub.lan
```

A provider only works at its own address, and its redirect URI is there too, here `http://playhub.lan/api/auth/callback/authentik`. Someone who uses both gets two accounts, unless both providers give the same verified email address.

### Moving from Firebase

1. Set up at least one provider as described above. If people signed in with Google through Firebase, use Google.
2. If your provider doesn't mark emails as verified, decide on `OIDC_<ID>_TRUST_EMAIL` now. It must be set **before anyone signs in**: accounts are only matched the first time, and someone who got a new account keeps it.
3. Remove `FIREBASE_PROJECT_ID` and the `VITE_FIREBASE_*` variables from `.env`; they are no longer read. `AUTH_ALLOWED_EMAILS` still works.
4. Run `docker compose up -d --build`. Everyone has to sign in again.

People keep their servers and shares if the new provider gives the same email address they used with Firebase, and it is verified or trusted. Anyone else gets a new, empty account.

---

## Running the Application

### Running in Development

In development mode, Vite provides hot module replacement (HMR) for the frontend, and FastAPI reloads when its code changes. The code is copied into the images, so your edits only reach the containers while `docker compose watch` runs.

1. Ensure `BUILD_TARGET=development` in your `.env` file:
   ```bash
   BUILD_TARGET=development
   ```

2. Build and start the services:
   ```bash
   docker compose up -d --build
   ```

3. Copy your edits into the running containers as you save them:
   ```bash
   docker compose watch
   ```
   The API restarts when a game file changes. The worker doesn't reload by itself: run `docker compose restart docker-executer`.

4. Access the services:
   - **Frontend UI**: [http://localhost:4201](http://localhost:4201)
   - **API Docs (Swagger)**: [http://localhost:8000/docs](http://localhost:8000/docs)

---

### Running in Production

In production mode, the frontend is compiled and served through a light Nginx image, and FastAPI runs in production mode.

1. Set these in your `.env` file, with the address you open PlayHub at:
   ```bash
   BUILD_TARGET=production
   FRONTEND_PORT=80
   PUBLIC_URL=http://localhost
   ```

2. Build and start the production stack:
   ```bash
   docker compose up -d --build
   ```

3. Access the services:
   - **Frontend UI**: [http://localhost:80](http://localhost:80) (or your configured `FRONTEND_PORT`)
   - **API**: [http://localhost:8000](http://localhost:8000)

---

## Releases

PlayHub has version numbers such as `2.1.0`. The current one is at the top of the page; click it to read what changed in each version. Each version is also a [GitHub release](https://github.com/XarosElite/playhub/releases).

<img width="954" height="720" alt="Branches are merged into a release branch. Merging the release branch into main tags the version, publishes its notes on GitHub, builds the images with that version and deploys them" src="docs/design-releases.svg" />

### Version numbers

| Change | Example | When |
| --- | --- | --- |
| Last number | `2.0.0` to `2.0.1` | only fixes |
| Middle number | `2.0.1` to `2.1.0` | new features or games |
| First number | `2.1.0` to `3.0.0` | people who host PlayHub have to do something when upgrading |

The version is written in one place: the first `## ` heading of [`frontend/CHANGELOG.md`](frontend/CHANGELOG.md), above that version's release notes. `./version.sh` reads it, and so does everything else.

### Making a release

`main` only holds releases, because everything merged there goes live. Work happens in release branches.

1. **Start.** Make the branch `release/2.1.0` from `main`, and add the new version at the top of the release notes:
   ```markdown
   ## 2.1.0 (unreleased)

   ### New

   - What people will notice, one line each
   ```
2. **Work.** Make a branch for each feature or fix, with a pull request into `release/2.1.0`. Add a line to the release notes if people will notice the change.
3. **Release.** Replace `unreleased` with the date, e.g. `2027-01-31`, and open a pull request from `release/2.1.0` into `main`. The check "Version and release notes" fails if the branch and version don't match, the date or notes are missing, or that version is already out.
4. **Merge.** The rest happens by itself:
   - `.github/workflows/release.yml` makes the tag `v2.1.0` and the GitHub release with the notes, then hands the commit to the private deployment repository.
   - That builds the `api`, `frontend` and `docker-executer` images with the tag `2.1.0`, and points the cluster at them.
   - PlayHub shows `v2.1.0` at the top. The API's docs and the logs of the API and the worker name it too.

**An urgent fix** is a release as well, just a small one: `release/2.0.1` from `main`. Merge `main` into any other open release branch afterwards, so the fix is in there too.

**Going back** to an older version is done in the deployment repository, by pointing it at that version's images again. A version number is never used twice.

With Docker Compose, `git checkout v2.1.0` gets a version, and [Upgrading](#upgrading) explains the rest. `main` is always the latest release.

---

## Testing

Every part of PlayHub has automated tests. Run them all in Docker (nothing touches your running stack or game servers):

```bash
./run-tests.sh                 # api, worker, frontend, e2e and nginx
./run-tests.sh api worker      # just some suites
RUN_DOCKER_TESTS=1 ./run-tests.sh worker   # also test the worker against the real Docker daemon
RUN_KUBE_TESTS=1 ./run-tests.sh worker     # ... and against a throwaway Kubernetes cluster (k3s, needs a privileged container)
```

| Suite | Where | What it covers |
| --- | --- | --- |
| **API** (pytest) | `api/tests/` | Every route (auth, servers, sharing, settings, activity, jobs, system), the WebSockets (live list, logs, terminal), games.yaml validation, sign-in with a fake OpenID Connect provider using real signatures, the user directory, the background monitor (crash detection, stats, player counts), the Minecraft status ping against a fake server, port allocation, database constraints and startup, and real RQ queuing on fakeredis. |
| **Worker** (pytest) | `docker-executer/tests/` | Every job (create, recreate with rollback, start, stop, restart, delete) with both backends, against a fake Docker and a fake Kubernetes. Opt-in tests run them against the real Docker daemon (`RUN_DOCKER_TESTS=1`, only touches `playhub-itest-*` containers) and a real cluster (`RUN_KUBE_TESTS=1`), with `redis:7` as a stand-in game. |
| **Frontend** (Vitest + Testing Library) | `frontend/src/**/*.test.ts(x)` | API client, stores (live socket, reconnect/backoff, polling fallback, optimistic actions), every component and page, hooks, form validation. |
| **E2E** (Playwright) | `frontend/e2e/` | The real app in Chromium, Firefox and a phone, against a fake API (`e2e/fakeBackend.ts`) with a fake sign-in: signing in/out, creating, controlling, sharing and deleting servers, the server page, layout on small screens. |
| **Nginx** (`nginx/test.sh`) | `frontend/nginx/` | The production frontend image: static files and the `/api` proxy, including WebSockets, against a stub API. |

The API and worker tests use SQLite by default and Postgres when `TEST_DATABASE_URL` is set (the Docker runner always uses Postgres).

Running suites directly while developing:

```bash
# API / worker
cd api && pip install -r requirements-dev.txt && pytest
cd docker-executer && pip install -r requirements-dev.txt && pytest

# Frontend
cd frontend && yarn install
yarn test            # unit + component tests (yarn test:watch, yarn test:coverage)
npx playwright install && yarn test:e2e   # browser tests
```

GitHub Actions runs everything on pushes to `main` and on pull requests (`.github/workflows/tests.yml`).

## Useful Commands

```bash
# View live logs for all services
docker compose logs -f

# View logs for a specific service
docker compose logs -f api
docker compose logs -f docker-executer   # with GAME_RUNTIME=docker

# Stop PlayHub, but not the game servers
docker compose stop

# Restart a single service
docker compose restart api
```

## Server Management

- **Create Server**: Via the Web UI, select a game and its settings. A free port between `GAME_PORT_MIN` and `GAME_PORT_MAX` is assigned automatically; games that need several get them in a row.
- **Change Settings**: Saving changed settings replaces the server's container or pod and keeps its world. Settings are stored in the `config` JSON field in the database.
- **Delete Server**: Deletes the world too. See [Backups](#backups).
- **Let Players In**: Forward `GAME_PORT_MIN`-`GAME_PORT_MAX`, TCP and UDP, on your router to the machine running Docker, or to the address of your cluster's load balancer. No other ports are needed for games, even if a game normally uses another one.

## Backend Design Architecture

### Non vibe coded

<img width="954" height="868" alt="Playhub Backend Design" src="https://github.com/user-attachments/assets/39439f77-8070-4948-a696-72690cbdc65d" />

### Docker version

With `GAME_RUNTIME=docker`, everything runs on one machine and each game server is a container.

<img width="954" height="960" alt="PlayHub on Docker: the UI calls the API, which queues jobs in Redis. The Docker Executor runs them through the Docker Proxy, and players connect to the game server container" src="docs/design-docker.svg" />

### Kubernetes version

With `GAME_RUNTIME=kubernetes`, each game server is a pod, and the worker asks the Kubernetes API for it instead of Docker.

<img width="954" height="960" alt="PlayHub on Kubernetes: the UI calls the API, which queues jobs in Redis. The worker runs them through the Kubernetes API, and players connect to the game server pod through its Service" src="docs/design-kubernetes.svg" />

### How a game file is used

Each game is one YAML file. No code is generated from it: the API reads it, and the form, the checks and the server all work from that data.

<img width="954" height="1040" alt="The API reads the game files when it starts and keeps the checked result in memory. The UI builds its form from it, the API checks what people enter against it, and the worker gets a description of the server to run" src="docs/design-game-files.svg" />

1. **Load.** When the API starts, `load_games()` reads `api/games.yaml` and every `api/games/<game type>.yaml`, fills in the shared `common_fields` and checks each key. With a mistake in any file the API doesn't start, and its log says which file and key.
2. **Form.** `GET /servers/games` sends the games to the browser without the parts only the backend needs. `EnvironmentFields.tsx` picks an input for each field by its `type` and `enum`, so a new game needs no frontend code.
3. **Check.** `validate_environment()` checks the values again in the API, fills in defaults and returns two things: the settings, saved in Postgres, and the env vars for the container.
4. **Run.** `server_spec()` combines the env vars with the game's image, ports, setup script and resources. The worker gets this as a job and turns it into a container, or into a Secret, StatefulSet, Service and volume. It never reads the YAML itself.
5. **Start.** In the container, the `setup` script writes the game's config files from the env vars, then starts the game. This happens at every start.

Saving changed settings goes through steps 3 to 5 again.

| In the game file | Used by | For |
| --- | --- | --- |
| `name`, `category`, `note` | UI | the list of games and the hint above the form |
| `fields`, `common_fields`: `type`, `label`, `enum`, `min`, `max`, `default`... | UI and API | the form, and checking what was entered |
| a field's `env`, `true_value`, `false_value` | API | the env var a setting becomes |
| `image`, `env`, `setup`, `entrypoint`, `linuxgsm` | worker | what the container runs |
| `internal_port`, `protocol`, `ports`, `port_env` | API and worker | reserving public ports and leading them to the game |
| `data_path` | worker | where the volume with the world is mounted |
| `resources` | worker, only on Kubernetes | CPU, memory and the volume's size |
| `status_query`, `status_port` | API | player counts |

#### From YAML to the Mantine form

There is no form component per game and no generated `.tsx` file. One hand-written React component, `EnvironmentFields.tsx`, draws the form for every game in the browser. It loops over the fields it got from `GET /servers/games` and returns a Mantine component for each:

| Field in the YAML | Mantine component |
| --- | --- |
| `type: boolean` | `Checkbox` |
| any other type with an `enum` | `Select`, showing the `enum_labels` |
| `type: integer` or `number` | `NumberInput`, with `min` and `max` |
| `type: password` | `PasswordInput` |
| `type: string`, or no type | `TextInput` |

For example, this field:

```yaml
MAX_PLAYERS:
  type: integer
  label: Max Players
  default: 20
  min: 1
  max: 100
```

is drawn as if someone had written this, with the form's state connected to it:

```tsx
<NumberInput label="Max Players" placeholder="Default: 20" min={1} max={100} allowDecimal={false} />
```

`label`, `description`, `placeholder` and `required` are passed on, and `section` becomes a heading. `environment.ts` next to it fills in the defaults and shows mistakes before anything is sent. The window for a new server and a server's Settings tab use the same component.

Only two things about the form are written in the frontend itself: the server name field, and the icons in `frontend/src/assets/games`, each named after its game type. A game without one gets a general icon. A new *kind* of input, such as a slider, would need a new `type` in `config.py` and in `EnvironmentFields.tsx`.

To add a game, see [`api/games/README.md`](api/games/README.md).

### Component Overview

- **Frontend** (React + Vite + Mantine UI): Provides the web interface for server management, monitoring, and terminal access. Uses xterm.js for WebSocket-based interactive terminals.
- **API** (FastAPI): Signs people in with OpenID Connect. Handles HTTP requests for server lifecycle (create/start/stop/delete), job enqueuing, system stats, and WebSocket streams for the live list, logs and terminal. Checks every few seconds how the servers are doing. Connects to PostgreSQL for persistent data and Redis for the job queue.
- **Docker Executer** (Python RQ worker): Background worker that processes server lifecycle jobs from the Redis queue (`tasks/gamejobs.py`) and writes the outcome to PostgreSQL, with a backend for each runtime. The Docker backend talks to the Docker daemon via `docker-socket-proxy`; the Kubernetes backend talks to the cluster's API.
- **Redis**: Message queue. Holds the jobs the API leaves for the worker, and how they went.
- **PostgreSQL**: Persistent storage for users and their sign-ins, servers (name, game type, state, ports, settings as JSON), who they are shared with, and their activity.
- **Docker Proxy** (`tecnativa/docker-socket-proxy`): Provides restricted access to the Docker daemon for the API and worker services. Only runs with `GAME_RUNTIME=docker`.
