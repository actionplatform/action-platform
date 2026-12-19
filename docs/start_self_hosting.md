# Self-hosting

Postgres, a one-shot `migrate`, the Python API, two workers (`worker` and `worker-sync`) and the web app, plus Traefik and its Docker socket proxy in front of the web app when the instance has a domain, and an optional PgBouncer — [the services](#the-services) lists each. Everything after `docker compose up` happens in the browser.

This page follows `master`, which can describe settings the newest images do not read yet. The page that matches what you run is in the docs of its tag: `https://github.com/actionplatform/action-platform/blob/api/vX.Y.Z/docs/start_self_hosting.md`. What an operator downloads (`install.sh`'s compose files, the release assets below) always comes from the same tag as the images it names.

## One command

On a fresh Ubuntu/Debian host, as root:

```bash
curl -fsSL https://raw.githubusercontent.com/actionplatform/action-platform/master/deploy/install.sh | sudo sh
```

- installs Docker when missing
- resolves the newest stable `api/vX.Y.Z` and `web/vX.Y.Z` releases (release candidates are skipped) and downloads `docker-compose.yml` and `.env.example` from the `api/vX.Y.Z` tag, the commit the api image was built from
- writes `/opt/action-platform/.env` with the settings and `/opt/action-platform/secrets/{postgres_password,better_auth_secret,api_token}` with fresh values (`openssl rand -hex 32`); the containers read them from `/run/secrets/*`, never from the environment
- `PUBLIC_URL=http://<public ip>:3000`, and the image versions as explicit tags: `AP_IMAGE_API`, `AP_IMAGE_WORKER` (both the api version) and `AP_IMAGE_WEB`
- `docker compose pull && docker compose up -d`, prints the URL and, once the API is healthy, the setup token the first account asks for (see [first run](#first-run))

The compose files have no default image and no `pull_policy: always`: a missing `AP_IMAGE_*` stops `docker compose` with an error, and `docker compose up -d` (or a reboot) on an unchanged `.env` runs the same versions it ran before.

With a domain (DNS `A` record already pointing at the host) Traefik is added and Let's Encrypt issues the certificate:

```bash
curl -fsSL https://raw.githubusercontent.com/actionplatform/action-platform/master/deploy/install.sh | sudo sh -s -- platform.example.com you@example.com
```

Running the script again is the upgrade path — see [Upgrading](#upgrading).

## First run

Until the first account exists, anyone who reaches the URL could otherwise claim the instance. The first sign-up therefore needs a **setup token**: the setup wizard's Admin step asks for it, and `POST /api/auth/sign-up` without it answers `403 setup_token`. It is derived from the auth secret, so every API process agrees on it without storing anything, and it stops working once an account exists. Print it in the API container:

```bash
docker compose exec api action-platform-api setup token     # install directory, compose
```

On Dokploy open the `ap-api` container's terminal (service → *Logs*/*Terminal*, or `docker exec -it $(docker ps -qf name=ap-api) sh` on the host) and run `action-platform-api setup token`. While no account exists the API logs a warning at startup pointing at the command; it never logs the token. `AP_SETUP_TOKEN` (in `.env`, or under *Environment* on Dokploy) replaces the derived token with one of your own. Once an account exists the command refuses, `/api/auth/status` answers `"setup": "closed"`, and `/setup` sends anyone not signed in to `/login`.

Pin versions with `AP_REF` (api, worker and the compose files) and `AP_WEB_REF` (web); either one alone pins only that component and resolves the other:

```bash
curl -fsSL https://raw.githubusercontent.com/actionplatform/action-platform/master/deploy/install.sh \
  | sudo AP_REF=api/v0.41.2 AP_WEB_REF=web/v0.33.0 sh
```

## Dokploy

Dokploy already runs Traefik, so the compose file has no proxy and publishes no port. Two ways in.

Dokploy attaches compose services to the shared `dokploy-network`, where a service name resolves to any stack's container of that name. The Dokploy compose therefore names its services `ap-postgres`, `ap-pgbouncer`, `ap-migrate`, `ap-api`, `ap-worker`, `ap-worker-sync` and `ap-web`, and the web app reaches the API at `http://ap-api:7788`, so a neighbour's `api` or `postgres` never answers in their place. To keep the stack off that network entirely, turn on **Isolated deployment** in the compose service settings before deploying; it is also the way to run two Action Platform stacks on one Dokploy host.

A service created from a template older than these names keeps its data (the `pgdata` volume is named after the stack, not the service): import the new template, point the domain at `ap-web`, deploy, and remove the old `postgres`, `api`, `worker`, `worker-deploy` and `web` containers if Dokploy left them running; an `ap-worker-deploy` from a template before `ap-worker-sync` is removed the same way.

### Template (nothing to type)

`deploy/dokploy/` is a Dokploy template: `template.toml` declares the domain and generates `POSTGRES_PASSWORD` / `BETTER_AUTH_SECRET` / `AP_API_TOKEN`, and pins the images in `AP_IMAGE_API` / `AP_IMAGE_WORKER` / `AP_IMAGE_WEB`, and lists the optional `AP_SMTP_*`, `AP_GOOGLE_*` and `AP_SENTRY_DSN_*` empty under *Environment*; `template.b64` is the two files packed for import.

Every stable `api/v…` and `web/v…` [release](https://github.com/actionplatform/action-platform/releases) carries the files to import, built by the image workflow once the platform deployment of the release (its `api-images` or `web-images` docker target) pushed the images: `dokploy-template.b64`, `docker-compose.yml`, `docker-compose.dokploy.yml` and `env.example`, taken from the `api/vX.Y.Z` tag and pinned to that release and the newest stable release of the other component. Use the ones of the newest release that has them; release candidates get none. The `template.b64` on `master` is the source they are built from and can name other versions.

1. Project → **Create Service → Compose**, any name, *Create*.
2. In the service: **Advanced → Import Template** (or *Raw* → *Import*), paste the contents of the release's `dokploy-template.b64` (or of [`deploy/dokploy/template.b64`](../deploy/dokploy/template.b64) to run what `master` names), import. Compose, environment and the `ap-web` domain are filled in; the host is `<app>-<random>.<server ip>.traefik.me` until you change it.
3. **Domains**: edit the host to your domain, HTTPS on. Update `PUBLIC_URL` under *Environment* to match.
4. **Deploy**. Upgrades: [`deploy/dokploy/deploy.py`](#upgrades), which moves the compose and the `AP_IMAGE_*` tags together.
5. Run `action-platform-api setup token` in the `ap-api` container's terminal and open the domain: the setup wizard asks for that token before it creates the first account ([first run](#first-run)).

Regenerate `template.b64` after editing the compose or the toml: `sh deploy/dokploy/build.sh` — it also copies the compose to `deploy/docker-compose.dokploy.yml`, the file a Git-provider service reads; the two are one file.

### By hand

1. **Create Service → Compose**. Provider *Git*: repository `https://github.com/actionplatform/action-platform.git`, branch `api/vX.Y.Z` (the tag of the api release you run), compose path `deploy/docker-compose.dokploy.yml`, auto deploy off. Or provider *Raw*, with the `docker-compose.dokploy.yml` of that [release](https://github.com/actionplatform/action-platform/releases) pasted in. Never point the branch at `master`: every deploy would build from the newest compose, which can run options the pinned images do not have yet.
2. **Environment**: `PUBLIC_URL=https://platform.example.com`, `POSTGRES_PASSWORD`, `BETTER_AUTH_SECRET`, `AP_API_TOKEN` (`openssl rand -hex 32` each), and the images with explicit tags: `AP_IMAGE_API=actionplatformio/action-platform-api:X.Y.Z`, `AP_IMAGE_WORKER=actionplatformio/action-platform-worker:X.Y.Z` (the same version) and `AP_IMAGE_WEB=actionplatformio/action-platform-web:X.Y.Z` (the newest `api/v…` and `web/v…` [releases](https://github.com/actionplatform/action-platform/releases)). Save — the deploy fails with an unhealthy Postgres when the secrets are empty, and with `required variable AP_IMAGE_API is missing a value` when an image is.
3. **Domains → Add**: your host → service `ap-web`, container port `3000`, HTTPS on.
4. **Deploy**. Upgrades: [`deploy/dokploy/deploy.py`](#upgrades).
5. Print the setup token in the `ap-api` container's terminal (`action-platform-api setup token`) for the wizard's first account ([first run](#first-run)).

### Upgrades

A tag push builds nothing. An upgrade runs in this order:

1. **Release**: cut `api/vX.Y.Z` and `web/vX.Y.Z` on the platform.
2. **Platform deployment**: deploy each release to `prod` through its docker target (`api-images`, `web-images` in `platform.toml`). The platform dispatches `docker-publish-images.yml` on the release tag with `version` and `registry`; the workflow pushes the images and attaches the compose files to the release.
3. **Dokploy**: run `deploy/dokploy/deploy.py` with the same versions.

The compose a service runs has to come from the same `api/vX.Y.Z` tag as its images: a compose from a newer tag can pass the worker an option its image refuses, and the worker never starts. `deploy/dokploy/deploy.py` moves both in one `compose.update`, then deploys and waits for the deployment to finish:

- **Git source** (*Git* or *GitHub* provider): the branch becomes the tag `api/vX.Y.Z`, so Dokploy clones the compose of that tag; the compose path stays. The service has to build from this repository (`--repo` names another).
- **Raw source**: the compose becomes the release's `docker-compose.dokploy.yml`.

Either way the `AP_IMAGE_*` pins move to the same versions and auto deploy is turned off. A *Deploy* from the panel later redeploys the same tag, never `master`.

```sh
python3 deploy/dokploy/deploy.py --host dokploy.example.com --compose-id <id> --api X.Y.Z --web X.Y.Z
python3 deploy/dokploy/deploy.py --host dokploy.example.com --compose-id <id> --api X.Y.Z --web X.Y.Z --apply
```

The key is read from `DOKPLOY_API_KEY` (`--key-env` names another variable), or from `~/.env`. Without `--apply` it prints the plan: the source and the ref it moves from and to, the pins and the compose diff. Left out, `--api` and `--web` keep the versions pinned now. It refuses when a domain routes to a service the compose does not define, and, with `--apply`, when the compose renames services until `--stop-first` stops the old ones, so two Postgres containers never share the volume. With `--apply` it exits non-zero when the deployment fails (naming its log) or does not finish within `--timeout` seconds (900).

The tag is deployable only once its release has the `docker-compose.dokploy.yml` asset: the image workflow attaches it after `deploy/compose_commands.py` ran every `action-platform-api` command of both compose files with `--help` on the images they pin, and the helper refuses a release without it. Before that, every pull request that touches `deploy/` or `apps/api/` runs the same check with `--local` against the CLI of its own commit, so a compose never asks for an option its own commit's image lacks.

## Images without the bundled plugins

The `api` and `worker` images bundle `apx-aws`, `apx-dokploy`, `apx-jenkins` and `apx-sentry`; they are the `plugins` extra of `apps/api`, found at start through the `action_platform.plugins` entry points. An image without them starts and serves the same API: its Plugins page lists none of them, and a CI server, Dokploy or Sentry connection has no plugin to answer it.

Each platform deployment of a stable or release-candidate `api/v…` release also publishes `action-platform-api:X.Y.Z-core` and `action-platform-worker:X.Y.Z-core`, built without any plugin; `latest` never points at them. Pin them with `AP_IMAGE_API` and `AP_IMAGE_WORKER` (`python3 deploy/dokploy/deploy.py ... --api X.Y.Z-core` does both and keeps the compose of the `api/vX.Y.Z` release).

To build one yourself, pass the `PLUGINS` build argument: `docker build -f deploy/Dockerfile.api --target api --build-arg PLUGINS=none .` installs none, `all` (the default) installs all four, and a list such as `PLUGINS="apx-dokploy apx-sentry"` installs only those (their other libraries stay in the image).

## The services

The images are the supported way to run the API. From a checkout of the repository, `pip install ./apps/api` installs it with the `action-platform-api` command (`db migrate`, `serve`, `worker`), the way the images do.

```mermaid
flowchart LR
    I((internet)) -->|443| T[traefik · TLS]
    I -.->|3000 without a domain| W
    T --> W[web · Next.js]
    W -->|"/api/v1 · /api/auth"| A[api · Python]
    A --> P[(postgres)]
    K[worker · Python] --> P
    A -->|"push · release"| G{{source hosts}}
    K -->|"deploy"| C{{cloud}}
```

| Service | Image | Notes |
|---|---|---|
| `postgres` | `postgres:16-alpine` | volume `pgdata` |
| `migrate` | `actionplatformio/action-platform-api` | runs `action-platform-api db migrate` once per `up`; `api` and the workers start after it succeeds |
| `api` | `actionplatformio/action-platform-api` | Python; keeps nothing on disk — clones are made under the container's temp dir when a request needs them and rebuilt from the code host any time. Reachable from `web`, which also forwards `/api/v1` and `/api/auth` to it. |
| `worker` | `actionplatformio/action-platform-worker` | `action-platform-api worker` on the image with the build toolchains: runs every queued job but the sweeps and sync (`--exclude-kinds sync,sync_sweep,protection_sweep`): releases, deploys, rollout steps, readiness, pushes, installs, imports, protection, tear-downs, and any kind added later. Stateless like the API: any host, any number — `docker compose up --scale worker=3`. |
| `worker-sync` | `actionplatformio/action-platform-worker` | the same image and command limited to `sync`, `sync_sweep` and `protection_sweep` (`--kinds`), so the scheduled sweeps never wait behind a deploy |
| `web` | `actionplatformio/action-platform-web` | Next.js standalone, stateless: pages and server actions over the API. Port 3000. |
| `traefik` | `traefik:v3.3` | only with `--profile tls`; certificates in volume `letsencrypt` |
| `docker-proxy` | `tecnativa/docker-socket-proxy` | only with `--profile tls`; read-only view of the Docker socket for Traefik |
| `pgbouncer` | `edoburu/pgbouncer` | only with `--profile pooler` |
| `backup` | `postgres:16-alpine` | only with `--profile backup`; a daily `pg_dump` ([backups](#backups)) |

Images are published for every `api/vX.Y.Z` and `web/vX.Y.Z` tag to Docker Hub and mirrored to GHCR (`ghcr.io/actionplatform/…`). `.env` names the version of each: `AP_IMAGE_API`, `AP_IMAGE_WORKER`, `AP_IMAGE_WEB`.

Both worker services have a healthcheck that reads the worker's heartbeat (`action-platform-api worker --check --name worker|worker-sync`), so `docker compose ps` shows an unhealthy worker. The API answers `GET /api/health` for a monitor and each organization's owners see the same for their organization, with its queue and whether email is set up, under **Settings → Status** — see [observability](concept_observability.md#instance-health). A worker started by hand needs a `--name` for the check; the compose files give `worker` and `worker-sync`.

## Environment

| Variable | Required | Meaning |
|---|---|---|
| `PUBLIC_URL` | yes | where browsers reach the app; also the OAuth callback origin |
| `POSTGRES_PASSWORD` | yes | Postgres password. `docker-compose.yml` mounts it as the `postgres_password` secret (`POSTGRES_PASSWORD_FILE` for Postgres, `AP_DB_PASSWORD_FILE` + `AP_DB_HOST` for the API, the workers and `migrate`, which assemble the URL themselves); Dokploy hands it through the environment. Only the optional PgBouncer needs it as a variable. The web app has no database connection |
| `ACTION_PLATFORM_GIT_HOSTS` | no | comma-separated hosts the API may clone from (`github.com,gitlab.example.com`; subdomains included). Empty allows any `https://` host. `ssh://`, `git@` and `file://` are refused for user-supplied URLs; `AP_ALLOW_INSECURE_HTTP=1` admits `http://` for an internal GitLab. |
| `AP_ALLOW_PRIVATE_NETWORKS` | no | the API and its workers refuse an integration request — code host, CI server, registry, service plugin, a redirect or a pagination link — whose host resolves to a loopback, private, link-local (cloud metadata included) or otherwise non-public address. `1` admits private and loopback ranges (never link-local); a comma-separated list of CIDR ranges and host names (`10.20.0.0/16,gitlab.internal`) admits exactly those. Set it when a self-hosted GitLab, Jenkins or Dokploy lives on a private network. The CLI and the MCP server do not apply this check. |
| `AP_GIT_AUTHOR_NAME`, `AP_GIT_AUTHOR_EMAIL` | no | fallback identity for commits when a request carries none (defaults `Action Platform <cloud@actionplatform.io>`). Each organization sets its own commit identity in the setup wizard and in Settings → General; the web app sends it with every call. |
| `AP_API_TOKEN` | yes | the API's shared secret (`AP_API_TOKEN_FILE` points to a file with the value instead — the compose file uses `/run/secrets/api_token`). Routes outside `/api/v1/` and `/api/auth/`, which authenticate their callers themselves, require `Authorization: Bearer <token>`: the catalog (`/api/matrix`, `/api/gitflow/rules`, `/api/templates/prompt`). It is not an identity: `/api/apps/*` refuses it (`401`) and answers only a caller the `/api/v1` gate identified, so an app is read or changed only under `/api/v1/projects/{project}/apps/{app}/…` with a role. Treat it as a root credential all the same: keep it in a secret store or the `AP_API_TOKEN_FILE` file, never in the web app or a repository, and rotate it as [operations](start_operations.md#ap_api_token) shows. The open paths are `/api/version`, `/api/health`, `/docs`, `/redoc`, `/openapi.json` and the two `/.well-known/` documents. The web app does not send it. Unset, the API refuses to start unless `AP_ALLOW_UNAUTHENTICATED=1`. |
| — | — | A `.env` in the working directory is read on start for every variable the shell did not set (the CLI, the MCP server, the API and the worker alike) — by the entry point, never by importing the library. |
| `AP_DATABASE_URL` | yes, or the `AP_DB_*` variables | the API's connection to Postgres (`postgres://…`, `mysql://…` or `sqlite:///…`); `AP_DATABASE_URL_FILE` reads it from a file, and without either the API assembles it from `AP_DB_HOST`, `AP_DB_PORT` (5432), `AP_DB_USER`, `AP_DB_NAME` (both `action_platform`) and `AP_DB_PASSWORD` or `AP_DB_PASSWORD_FILE`. Set, the API runs its migrations on boot unless `AP_DATABASE_AUTO_MIGRATE=0` — see [database](concept_database.md). The compose files set `AP_DB_HOST` and the password file instead; `AP_DATABASE_POOL_SIZE` (default 5), `AP_DATABASE_MAX_OVERFLOW` (default 5) and `AP_DATABASE_POOL_RECYCLE` (default 1800 seconds) size its pool, and `AP_DATABASE_PGBOUNCER` turns prepared statements off behind pgbouncer — every request holds one connection and some hold two, so keep the sum, across API and worker replicas, below the Postgres `max_connections`. |
| `AP_ALLOW_UNAUTHENTICATED` | no | `1` lets the API start without `AP_API_TOKEN` — local development only |
| `AP_SENTRY_DSN_API`, `AP_SENTRY_DSN_WEB` | no | Sentry DSNs, one project per component; empty keeps reporting off. Reaches the containers as `AP_SENTRY_DSN` (API) and `SENTRY_DSN` (web); `AP_SENTRY_ENVIRONMENT` / `SENTRY_ENVIRONMENT` and `*_TRACES_SAMPLE_RATE` (default 0.1) tune them. See [observability](concept_observability.md). |
| `BETTER_AUTH_SECRET` | yes | signs sessions, API tokens and encrypts stored tokens (source hosts, CI servers such as the Jenkins token a dispatched deploy starts builds with, secret plugin options) — rotating it invalidates all three. The compose files hand it to the API as `AP_AUTH_SECRET` (`docker-compose.yml` as the file `AP_AUTH_SECRET_FILE=/run/secrets/better_auth_secret`), with `PUBLIC_URL` as `AP_PUBLIC_URL` (the device-flow verification address, the only origin OAuth and Google sign-in callbacks are built on, and the OIDC issuer: clouds read `<url>/.well-known/jwks.json` to trust deploy tokens — [identity](concept_identity.md)). |
| `DOMAIN`, `ACME_EMAIL` | with TLS | Traefik host rule and Let's Encrypt account |
| `WEB_PORT`, `WEB_BIND` | no | published port (default 3000) and the address it binds (default `0.0.0.0`; the port is published with the `tls` profile too) |
| `AP_PLATFORM_CONNECTIONS` | no | organizations (comma-separated slugs, or `*` for all) that may use the platform's own plugin options — the rows with an empty organization — and plugin credentials set as `AP_<SLUG>_<KEY>` in the API's and workers' environment. Empty (the default) grants none: every organization connects its plugins under Connect. An instance whose plugins were configured before options belonged to organizations keeps them on the platform; name its organization here, or fill the options in again under Connect. See [plugin options](use_plugins.md#options). |
| `AP_DATABASE_AUTO_MIGRATE` | no | `0` keeps the API and the worker from migrating on boot — the compose files set it and run `db migrate` once in the `migrate` service |
| `GITHUB_CLIENT_ID/SECRET`, `GITLAB_*`, `BITBUCKET_*` | no | OAuth apps, read by the API, that every organization falls back to; each organization's own (entered under Connect → Git, or its GitHub App created from the manifest) are stored with that organization and win for it, and no organization sees or uses another's |
| `ACTION_PLATFORM_TEMPLATES_REPO` | no | templates matrix, default `https://github.com/actionplatform/templates.git` |
| `AP_TRUSTED_PROXIES` | no | proxies whose `X-Forwarded-For` the API trusts for the client IP of rate limits, the audit log and runtime token networks (default: the private ranges) |
| `AP_CORS` | no | origins the API allows cross-origin; off by default |
| `AP_FORWARDED_ALLOW_IPS` | no | the proxies uvicorn trusts for `X-Forwarded-*` headers (default `*`); `AP_TRUSTED_PROXIES` is the separate list used for client addresses |
| `AP_DISPATCH_TIMEOUT`, `AP_VERIFY_TIMEOUT` | no | seconds a deploy follows the pipeline it dispatched (default 3600), and seconds it waits for the destination to list the version after the run succeeded (default 300) |
| `AP_AI_TIMEOUT` | no | seconds the API waits for the AI provider on one request (default 120) |
| `AP_FEEDBACK_REPO`, `AP_FEEDBACK_TOKEN`, `AP_FEEDBACK_HOST` | no | override where the MCP `feedback_send` tool files: by default `actionplatform/action-platform` with the token of the host connection of the app registered for it; `AP_FEEDBACK_HOST` is the host kind (default `github`) |
| `AP_BACKUP_HOUR`, `AP_BACKUP_KEEP_DAYS`, `AP_BACKUP_DIR` | no | the `backup` profile: hour of the daily dump (default 3), days kept (7), where dumps go (`./backups`) — see [backups](#backups) |
| `AP_SECRETS_DIR` | no | directory of the secret files (default `./secrets`) |
| `AP_SMTP_HOST`, `AP_SMTP_PORT`, `AP_SMTP_USER`, `AP_SMTP_PASSWORD`, `AP_SMTP_FROM`, `AP_SMTP_SECURITY` | no | SMTP server the API sends email through (password recovery and invitations). `AP_SMTP_SECURITY` is `starttls` (default, port 587), `ssl` (465) or `none`; `AP_SMTP_PASSWORD_FILE` reads the password from a file. Empty `AP_SMTP_HOST` means the API sends no email. An organization owner's Settings → Status sends a test message to them and shows the server's error. |
| `AP_GOOGLE_CLIENT_ID`, `AP_GOOGLE_CLIENT_SECRET` | no | OAuth client (type Web application) of a Google Cloud project for "Continue with Google"; its authorized redirect URI is `${PUBLIC_URL}/api/sign-in/google/callback`. `AP_GOOGLE_CLIENT_SECRET_FILE` reads the secret from a file. Google signs in an existing account (matched by Google's account id, or by the verified email the first time) and creates one only for an email with a pending invitation. |
| `AP_AI_SANDBOX`, `AP_AI_SANDBOX_DOCKER_HOST`, `AP_AI_SANDBOX_NETWORK`, `AP_AI_SANDBOX_CPUS`, `AP_AI_SANDBOX_MEMORY_MB`, `AP_AI_SANDBOX_COMMAND_SECONDS` | no | where Fix with AI runs the app's commands. `container` (default): one container per run of `ghcr.io/actionplatform/build-<language>` on the Docker daemon at `AP_AI_SANDBOX_DOCKER_HOST` (the worker image carries the docker CLI and `docker-compose.yml` passes these settings to the worker; it gives the worker no daemon, so point it at one, ideally on another machine), with only the checkout copied in, `--cap-drop ALL`, no new privileges, the worker's uid, 2 CPUs and 4096 MB by default; build, test and lint run disconnected from every network, install and relock reach the open network through `AP_AI_SANDBOX_NETWORK` (default `bridge`) — not only the package registries: the platform ships no egress allowlist, so restrict that network yourself (for example a Docker network whose only way out is a proxy that admits the registries) if you need it; Settings → AI states it. `process`: commands run as child processes of the worker with no worker variable, a home inside the run's temporary folder and CPU, memory and file-size limits — the network and the worker's files are not isolated, so only for a worker whose machine holds nothing else. `AP_AI_SANDBOX_COMMAND_SECONDS` (default 900) caps each command. Each worker taking `ai_fix` checks its sandbox with its heartbeat (once a minute: the docker CLI is there and `docker version` answers); Settings → AI and `GET /api/v1/settings/ai` (`sandbox`) show whether one is ready and why not. The sandbox only matters in sandbox mode (see [Fix with AI](#fix-with-ai)): it cannot be chosen, and Fix with AI is not started in it, until one is ready. CI mode, the default, needs none of these settings. |

### Fix with AI

Fix with AI turns on with AI itself (Settings → AI: an API key and **On**). Each organization picks how it runs under Settings → AI, **Fix with AI mode**:

- **CI** (default): nothing runs on the platform, so it needs no Docker daemon. The model reads and writes the app's files through the code host's API (GitHub or GitLab), and its writes stay in memory. The platform then opens an issue, commits on `bugfix/<issue>-<slug>` through the host's API after its git-flow audit, and opens a draft pull request labelled `ai-fix`. The label is created when missing; a token that may not is tolerated. The run then waits on the app's CI without holding a worker. The every-minute `sync_sweep` (on `worker-sync` in the compose files) and the CI events the host webhook already delivers (`workflow_run`, GitLab `Pipeline Hook`) bring it back. Green marks the pull request ready for review. Red gives the model the failed checks' log tail and the change so far for another commit on the same branch, 3 attempts in all; after that the run fails and the pull request stays a draft. No check within 15 minutes, or an app whose CI is `none`, leaves it **unverified**: a draft whose body says it was not tested. CI still running after 6 hours fails the run. A security fix that needs a lockfile regenerated (a transitive dependency) is refused and pointed to **Open fix PR**. It never merges or deploys.
- **Sandbox**: the model runs the app's own install, build, test and lint commands and its relock in the sandbox the `AP_AI_SANDBOX*` settings describe, and the platform opens the pull request only when the app's tests pass there. It is offered only while a worker reports a ready sandbox.

Every run counts against the organization's monthly token limit, and one run per app and target is active at a time.

The setup wizard's first step only checks that the API has its database and secret; with the compose files it passes at once. `AP_SETUP_TOKEN` (optional) replaces the setup token derived from the auth secret ([first run](#first-run)).

## Backups

One volume holds state: `pgdata` (accounts, organizations, projects, apps, encrypted tokens, OAuth apps, the registry, pending edits, jobs). Back up `pgdata`; keep `BETTER_AUTH_SECRET` (`secrets/better_auth_secret`) with it or the tokens cannot be decrypted. Daily dumps, restoring into a fresh host and rotating the secrets are in [operations](start_operations.md). Clones live under the API's and worker's temp dir (`AP_WORKSPACES` to move them, `AP_WORKSPACE_TTL` seconds between fetches, default 15) and can be deleted at any moment. Capacity: `AP_API_WORKERS` uvicorn processes for the API (default 2 in the compose files; each keeps its own clone cache). Two worker services share the queue: `worker` takes every kind but the sweeps and sync (`AP_WORKER_CONCURRENCY` at once, default 4) and `worker-sync` takes sync and the sweeps (`AP_SYNC_CONCURRENCY`, default 2), so a ten-minute deploy never holds a sync. A worker started without `--kinds` or `--exclude-kinds` takes every kind. A job holds only the locks its kind declares, on one worker or across both: the jobs that change an app's clone (release, push, install, tear-down) take turns, one deploy or rollout step runs at a time per app and scope, and a sync that reads the code host holds nothing; jobs of different apps, and deploys of one app to different scopes, run side by side. A deploy that dispatched a CI pipeline and only waits for its run does not hold a slot: the worker takes other jobs meanwhile (up to 16 such waits beside `AP_WORKER_CONCURRENCY`), and the run does not count against the organization's cap; a rollout's bake and swap pauses are rescheduled, never slept. User work is claimed before scheduled work, and one organization runs at most `AP_WORKER_ORG_CAP` jobs at once (default 4). A queued job says what it waits for (`waiting` on `GET /api/v1/jobs/{id}` and its logs, shown in the run log): the lock it found held and the job holding it, a rollout holding the scope, a retry, the organization's cap, or every worker slot busy. The `api` image carries Python, git and the API's Python packages, no toolchains; the `worker` image adds Go, Node, JDK and Ruby for the deploy targets, pnpm and yarn (corepack) and uv for the security fix pull request, plus `ap-build`, the one build entrypoint the cloud overlays call (`ap-build package` assembles a Lambda Web Adapter artifact for every language) — both published from the `api/vX.Y.Z` tag. Base images are pinned by digest and the API's Python dependencies install from `poetry.lock` with `--require-hashes`; the web image installs with `npm ci` — a release rebuilds exactly what the lock files say. `docker compose --profile pooler up -d` with `AP_DB_HOST=pgbouncer` (`ap-pgbouncer` on Dokploy) puts PgBouncer (transaction pooling, 500 clients) in front of Postgres when the replicas outgrow its connections. Every per-app listing and the queue's claim are indexed (migration 0014).

```bash
docker compose exec -T postgres pg_dump -U action_platform action_platform > backup.sql
docker compose --profile backup up -d backup   # a dump every day into ./backups, AP_BACKUP_KEEP_DAYS kept
```

## Building the images yourself

```bash
docker build -f deploy/Dockerfile.api --target api -t action-platform-api:local .
docker build -f deploy/Dockerfile.api --target worker -t action-platform-worker:local .
docker build -f deploy/Dockerfile.web -t action-platform-web:local .
AP_IMAGE_API=action-platform-api:local AP_IMAGE_WORKER=action-platform-worker:local AP_IMAGE_WEB=action-platform-web:local docker compose -f deploy/docker-compose.yml up -d
```

## Limits today

- The worker image carries git, `sam`, the AWS CLI and the toolchains of every web language (Go, Node, JDK + Maven, Ruby); the api image has the same Python packages (`sam` and the AWS CLI come with `apx-aws`) without the toolchains. The host needs room for both and for the build artifacts of deploys.
- Domains are set in `.env` (or in Dokploy), not from the app's Settings.
- Sync, push, release, readiness, deploy, destroy and import always run as jobs on the worker; release and deploy dry runs and the rest of the calls run inline. Queued work is in [database](concept_database.md#jobs).

## Upgrading

Each component ships on its own tag and image: `api/vX.Y.Z` → `actionplatformio/action-platform-api`, `web/vX.Y.Z` → `actionplatformio/action-platform-web`, `vX.Y.Z` → `action-platform` on PyPI ([releases](concept_releases.md)). To upgrade:

1. Run `install.sh` again (with the same arguments, or none). It resolves the newest `api/v…` and `web/v…` releases (or the `AP_REF` / `AP_WEB_REF` you pin), prints `api <current> → <target>, web <current> → <target>`, and when either changes it dumps the database with `pg_dump` into `/opt/action-platform/backups/pre-upgrade-<UTC time>.sql` and prints that path. Then it downloads the compose files of the target api tag, writes the new tags into `.env` (everything else in `.env` and `secrets/` is kept), pulls and runs `docker compose up -d`. On Dokploy, change the `AP_IMAGE_*` tags under *Environment* and *Redeploy*. Upgrade the **api** before or together with the **web**: the web client is generated from the API's schema, so an older API may miss fields a newer web sends.
2. The compose `migrate` service applies the API's migrations before `api` and the workers start; nothing to run by hand.
3. Update the CLI where people use it: `pip install -U action-platform`. Tokens minted by `action-platform login` keep working across upgrades until they expire (90 days) or are revoked.

### Rolling back

Migrations only move forward, so going back to an older api means going back to the database from before the upgrade. In `/opt/action-platform`:

1. Set the previous tags in `.env` (`AP_IMAGE_API`, `AP_IMAGE_WORKER`, `AP_IMAGE_WEB`; the `api … → …` line `install.sh` printed has them).
2. If only the web changed, `docker compose up -d` is all. If the api changed, its migrations may have run: stop everything but Postgres, recreate the database from the dump and start again:

   ```bash
   docker compose stop web worker worker-sync api
   docker compose exec -T postgres psql -U action_platform -d postgres \
     -c 'DROP DATABASE action_platform' -c 'CREATE DATABASE action_platform OWNER action_platform'
   docker compose exec -T postgres psql -U action_platform action_platform < backups/pre-upgrade-<UTC time>.sql
   docker compose up -d
   ```

Anything written between the upgrade and the restore is lost. Add `--profile tls` to each `docker compose` command when the instance has a domain.

`GET /api/version` on the API and the sidebar footer in the web app (`web · api · lib`) show what is running.
