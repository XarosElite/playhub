# Playhub 2.0

Playhub 2.0 is a self-hosted game server manager. It runs game servers as Docker containers on one machine, or as pods in a Kubernetes cluster. It provides a web interface to deploy, monitor, and manage dedicated game servers such as Minecraft and Palworld.

## Features

- **Multi-Game Support**: Deploy dedicated servers for 92 games, from Minecraft, Palworld and Valheim to Rust, Counter-Strike 2 and Factorio, each with its own settings in the web interface. Each game is a file in [`api/games`](api/games/README.md), or an entry in `api/games.yaml`, so more can be added without code.
- **Server Lifecycle Controls**: Start, stop, restart, and delete servers directly from the Web UI.
- **Your Choice of Runtime**: Docker on one machine, or Kubernetes with one pod per game server, chosen by an environment variable.
- **Sign-In With Any OpenID Connect Provider**: Google, Authentik, Keycloak and others, several at once if you like.
- **In-Browser Interactive Terminal**: Attach directly to running game servers with an interactive terminal session over WebSockets.
- **Real-Time System Monitoring**: Live CPU and RAM usage charts, IP detection, and server status updates.
- **Task Queue Architecture**: Uses Redis Queue (RQ) to run server operations asynchronously in the background.
- **Port Auto-Assignment**: Every server gets a free port from a range you choose.

## System Architecture

Playhub consists of these services, managed via Docker Compose:

- **Frontend**: React, TypeScript, Vite, Mantine UI, and xterm.js terminal.
- **API**: FastAPI backend handling sign-in, server configuration, job enqueuing, system stats, and WebSocket terminal streaming.
- **Redis**: Queue and state storage for asynchronous background jobs.
- **Database**: PostgreSQL storing users, server metadata and settings.

Only when game servers run in Docker (`GAME_RUNTIME=docker`):

- **Docker Executer**: Python RQ worker that creates and controls the game servers. The same image is the worker for Kubernetes.
- **Docker Proxy**: `tecnativa/docker-socket-proxy` providing restricted access to the Docker daemon.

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
| `BUILD_TARGET` | Deployment target (`development` or `production`) | `development` |
| `FRONTEND_PORT` | Port exposed for the Web UI | `4201` (dev) / `80` (prod) |
| `API_PORT` | Port exposed for the FastAPI backend | `8000` in `default.env`, `8001` if unset |
| `POSTGRES_DB` | PostgreSQL database name | `playhub` |
| `POSTGRES_USER` | PostgreSQL user | `playhuber` |
| `POSTGRES_PASSWORD` | PostgreSQL password | `Blayhub` |
| `POSTGRES_PORT` | Internal PostgreSQL port | `5432` |
| `REDIS_URL` | Redis used by the API and the worker | `redis://redis:6379/0` |
| `GAME_RUNTIME` | Where game servers run: `docker`, `kubernetes` or `none` | `docker` in `default.env`, `none` if unset |
| `COMPOSE_PROFILES` | Starts the services the runtime needs. Keep it at `${GAME_RUNTIME}` | `${GAME_RUNTIME}` |
| `GAME_PORT_MIN`, `GAME_PORT_MAX` | Ports handed out to game servers | `10000`, `10250` |
| `GAME_PUBLIC_HOST` | Address players connect to | detected |
| `PUBLIC_URL` | Address people open PlayHub at | `http://localhost:4201` |
| `SESSION_SECRET` | Signs session cookies, at least 32 characters | none, required to sign in |
| `OIDC_PROVIDERS` | Sign-in providers, see [Signing in](#signing-in) | none, required to sign in |
| `AUTH_ALLOWED_EMAILS` | Only let these email addresses in (comma-separated) | everyone who can sign in |

---

## Upgrading

If you already run PlayHub, your `.env` predates some of these variables. Two of them need your attention.

**Game servers.** Without `GAME_RUNTIME`, PlayHub no longer controls game servers: the worker isn't started and creating or controlling servers answers "No game runtime is configured". Add both lines to `.env` to keep using Docker:

```bash
GAME_RUNTIME=docker
COMPOSE_PROFILES=${GAME_RUNTIME}
```

Then let running server jobs finish and rebuild everything with `docker compose up -d --build`. Your game servers and their worlds are kept.

The Docker proxy no longer publishes port 2375, because anyone who could reach it controlled Docker on the machine. If you used that port yourself, use the Docker socket instead.

**Sign-in.** Firebase is replaced by OpenID Connect, see [Moving from Firebase](#moving-from-firebase).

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
- **metrics-server** for CPU and memory charts.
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

In development mode, Vite provides hot module replacement (HMR) for the frontend, and FastAPI runs with live code reloading.

1. Ensure `BUILD_TARGET=development` in your `.env` file:
   ```bash
   BUILD_TARGET=development
   ```

2. Build and start the services:
   ```bash
   docker compose up -d --build
   ```

3. Access the services:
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

# Stop all running services
docker compose down

# Restart a single service
docker compose restart api
```

## Server Management

- **Create Server**: Via the Web UI, select game type and configuration. A free port between `GAME_PORT_MIN` and `GAME_PORT_MAX` is assigned automatically.
- **Server Configuration**: Server parameters and environment settings are stored in the `config` JSON field in the database.
- **Unique Ports**: Each server is assigned a unique port to prevent conflicts.

## Backend Design Architecture

### Non vibe coded

<img width="954" height="868" alt="Playhub Backend Design" src="https://github.com/user-attachments/assets/39439f77-8070-4948-a696-72690cbdc65d" />

### Docker version

With `GAME_RUNTIME=docker`, everything runs on one machine and each game server is a container.

<img width="954" height="960" alt="PlayHub on Docker: the UI calls the API, which queues jobs in Redis. The Docker Executor runs them through the Docker Proxy, and players connect to the game server container" src="docs/design-docker.svg" />

### Kubernetes version

With `GAME_RUNTIME=kubernetes`, each game server is a pod, and the worker asks the Kubernetes API for it instead of Docker.

<img width="954" height="960" alt="PlayHub on Kubernetes: the UI calls the API, which queues jobs in Redis. The worker runs them through the Kubernetes API, and players connect to the game server pod through its Service" src="docs/design-kubernetes.svg" />

### Component Overview

- **Frontend** (React + Vite + Mantine UI): Provides the web interface for server management, monitoring, and terminal access. Uses xterm.js for WebSocket-based interactive terminals.
- **API** (FastAPI): Signs people in with OpenID Connect. Handles HTTP requests for server lifecycle (create/start/stop/delete), job enqueuing, system stats, and WebSocket terminal streaming. Connects to PostgreSQL for persistent data and Redis for job queue management.
- **Docker Executer** (Python RQ worker): Background worker that processes server lifecycle jobs from the Redis queue (`tasks/gamejobs.py`), with a backend for each runtime. The Docker backend talks to the Docker daemon via `docker-socket-proxy`; the Kubernetes backend talks to the cluster's API.
- **Redis**: Message queue and state storage. Holds pending jobs, server status, and facilitates communication between API and workers.
- **PostgreSQL**: Persistent storage for server metadata including name, game type, state, port assignment, configuration (JSON), and creation timestamps.
- **Docker Proxy** (`tecnativa/docker-socket-proxy`): Provides restricted access to the Docker daemon for the API and worker services. Only runs with `GAME_RUNTIME=docker`.

Testing Mirror here
