# Database

One Postgres (or MySQL, or SQLite) holds every organization, project, app, token and session. The Python API is the only process with a connection besides its workers: it runs the migrations, keeps the schema and holds every business rule ([architecture](contribute_architecture.md)). The web app reads and writes through the API.

## Connecting the API

| Variable | Meaning |
|---|---|
| `AP_DATABASE_URL` (or `DATABASE_URL`) | `postgres://user:pass@host/db`, `mysql://…` or `sqlite:///path.db`. Required: the API refuses to start without it. |
| `AP_DATABASE_POOL_SIZE` | connections kept open per process, API or worker (default 5; SQLite ignores it) |
| `AP_DATABASE_MAX_OVERFLOW` | extra connections opened under load and closed afterwards (default 5) |
| `AP_DATABASE_POOL_RECYCLE` | seconds after which a pooled connection is replaced (default 1800) |
| `AP_DATABASE_PGBOUNCER` | `1` when the URL points at pgbouncer in transaction mode: psycopg stops preparing statements. Unset, it is on for port 6432 or a host whose name contains `pgbouncer` or `pooler`; `0` forces it off |
| `AP_JOB_RETENTION_DAYS` | days a finished (`done`) job, its log lines and a cached code-host answer are kept (default 30); the daily `retention_sweep` deletes older ones, except a job a deployment, a release check, a change run or a Fix with AI run points at |
| `AP_EVENT_RETENTION_DAYS` | days a platform event (`platform_event`, what the event stream replays) is kept (default 30); the daily `retention_sweep` deletes older ones in batches |

Postgres and MySQL drivers ship with the API; SQLite needs nothing.

On boot the API migrates to the latest revision before it serves a request, unless `AP_DATABASE_AUTO_MIGRATE=0`; then `GET /api/version` reports `ready: false` until `action-platform-api db migrate` runs. The compose files set it to `0` and migrate once in the `migrate` service. The compose files start the API and the worker only after Postgres is healthy.

## Migrations

Alembic, shipped with the API — one revision per change:

| Revision | What |
|---|---|
| `0001` | the 19 tables the web app already has — same names, same columns, same foreign keys and cascades |
| `0002` | `job`: the queue for sync, release, deploy, push, import and tear-down (`destroy`, `destroy_project`) work |
| `0003` | `registry`: the apps the API manages (id, name, url, default branch), shared by every instance and worker |
| `0004` | `oauth_app`: the OAuth apps used to connect code hosts (client id, sealed secret, base URL, GitHub App slug) |
| `0005` | `registry.branch` and `draft`: the checked-out branch per app and pending edits as rows — clones are disposable |
| `0006`, `0009` | `plugin_option`: what a plugin remembers, keyed by organization, plugin and key (the values behind a plugin's Configure under Connect) |
| `0007` | `signing_key`: the RSA pair behind the platform's OIDC issuer, private half sealed |
| `0008` | `app_config`: the app's `platform.toml` as the platform keeps it — the database is the source of truth, the file in the repository a mirror |
| `0010`, `0011` | `ci_host`, `ci_run`, `app.ci_host_id` and `app.ci_job`: the CI servers an organization connected (token sealed), the runner and job each app reads, and the runs imported from it (`number` a big integer: GitHub run ids) |
| `0012` | `deployment`: a release arriving at one of the app's targets — target, stage, version, status up to `verified`, executor (platform, GitHub Actions, Jenkins, manual), the job or CI run that did it |
| `0013` | `release` becomes the platform's table: `component` and `version` per tag, one row per `(app, tag)`, `source` naming who first knew it (`platform`, a host, `git`); `deployment.release_id` references it |
| `0014` | indexes on every per-app listing (`release`, `pull_request`, `ci_run`, `deployment`, `job`) and on the queue's claim, hosts and members by organization |
| `0015` | `app_snapshot`: what the app pages read, one JSON row per app, taken from the clone after every change — reads never touch git |
| `0016` | `source_host.webhook_secret_encrypted`: the secret the host signs deliveries with |
| `0017` | `release_readiness`: whether a release can reach a stage — one row per `(release, stage)` with `status`, `ok`, the checks as JSON, the job that ran them and when |
| `0018` | `job_log`: every line a job wrote, in order (`job_id`, `seq`, `line`, `at`), appended by the worker as it runs so a page can follow |
| `0019` | `scope`: where an app's releases are deployed — name, kind, criticality; `release.shape`: candidate, stable or hotfix |
| `0020` | `scope` loses the columns an earlier build wrote (target, options, run_by, url, derived) and `app.scopes_seeded` |
| `0021` | `app_config.file_hash`: the `platform.toml` last imported from or exported to the clone — a sync that finds the file changed in the repository imports it again |
| `0022` | `service_connection`: an organization's OAuth connection to a service that is not a code host (Sentry), one per kind, tokens sealed |
| `0023` | `app_adoption`: where each app stands on the way onto the platform (state, reason, language, CI, version, install branch and pull request), written by the `install` job |
| `0024` | `user.disabled_at`: an operator turned the account off; it cannot sign in or use its sessions and tokens |
| `0025` | `invitation`: `email` may be empty when the invitation is bound to a code-host login (`host_kind`, `host_login`); `team_ids` are the teams the person joins on accepting |
| `0026` | `invitation.emailed_at` and `email_error`: when the invitation email last went out and why the last send failed |
| `0027` | `worker`: the heartbeat each worker process writes, so the API can tell whether anyone is taking jobs |
| `0028` | `invitation`: the code-host account's immutable id a login invitation is bound to |
| `0029` | `app_protection`, `protection_event`, `protection_default`: what each app's code host enforces of git-flow, the events that changed it, the organization's default |
| `0030` | `oauth_app`: the id and sealed private key of a GitHub App created from the manifest |
| `0031` | `oauth_app`: the sealed secret GitHub signs a manifest App's webhook deliveries with |
| `0032` | `app`: when the next scheduled sync is due, and when one last found a change |

A database the web app created has no `alembic_version` table but does have `user`; the API recognises that, stamps it at `0001` and applies only what follows. Nothing is recreated, nothing is copied: pointing the API at the web app's database is the whole data migration.

```bash
action-platform-api db status                       # dialect, current and head revision
action-platform-api db migrate                      # same as boot, on demand
action-platform-api db migrate --url sqlite:///dev.db
action-platform-api db backup [--out FILE|-]           # pg_dump, plain SQL
action-platform-api db restore FILE|- [--force]       # psql in one transaction; --force drops existing tables
```

Both read `AP_DATABASE_URL` unless `--url` is given.

## Tables

`user`, `session`, `account`, `verification`, `device_code` — accounts and sign-ins. `organization`, `member`, `invitation`, `team`, `team_member` — who belongs where. `audit_event` — who invited, imported, removed, left, changed a team or the default branch protection in an organization ([audit events](concept_access_control.md#audit-events)). `project`, `app`, `source_host`, `template_source`, `organization_setting` — what each organization runs. `release`, `pull_request` — the platform's releases (any source) and pull requests imported from the source host; `release_readiness` — per release and scope (`stage`), whether it can be deployed there, as the worker last checked. `scope`, `deployment` — the app's scopes and every delivery. `ci_host`, `ci_run` — CI servers and imported runs. `app_config`, `app_snapshot`, `app_adoption`, `draft` — the app's configuration, what its pages read, its adoption state and its pending edits. `oauth_app`, `service_connection`, `plugin_option`, `signing_key` — connections, plugin settings and the OIDC key, secrets sealed. `app_protection`, `protection_event`, `protection_default` — branch protection. `worker` — heartbeats. `api_token`, `api_token_client` — tokens from `action-platform login` and the clients seen using them. `registry` — the apps the API manages. `job_log` — what each job wrote, one row per line. `job` — queued work with `kind`, `status` (`queued` → `running` → `done` | `failed`), `attempts`, `run_after`, `locked_at` / `locked_by` and a `dedupe_key` unique per app and kind so the same sync is never queued twice.

On Postgres each [module](contribute_architecture.md#modules) keeps its tables in its own schema: `approval_policy_set`, `approval_policy`, `approval_request`, `approval_decision`, `approval_event` and `freeze` are in `governance` (migration `0060`), `context_entry` in `context` (migration `0066`), everything else in `public`; their foreign keys to `organization`, `project`, `app` and `user` cross the schemas. SQLite and MySQL have one namespace, so the API translates the module schemas away and those tables stay beside the others. `db backup` dumps every schema, and `db restore --force` drops the module schemas with `public`.

## Jobs

The queue claims with `SELECT … FOR UPDATE SKIP LOCKED` on Postgres and a compare-and-set update elsewhere, so several workers share one queue without taking the same row. Each job has a `priority` — 2 for what a person asked for, 1 for scheduled work (the protection sweep and its reconciles, webhook syncs), 0 for the sync sweep and its scheduled syncs — and the claim takes the highest first, then the oldest; a request that joins a queued job through its dedupe key raises that job to its own priority. An organization with `AP_WORKER_ORG_CAP` jobs running (`--org-cap`, default 4, `0` for none) waits until one ends, so one organization never fills every worker; a deploy that only follows the CI run it dispatched (its payload holds `dispatched`) is not counted. A job sent back to the queue (a lock held, a rollout holding its scope, a retry) keeps why under `waiting` in its payload. `action-platform-api worker [--once] [--interval]` loops: reap jobs whose worker vanished (its lock not refreshed for five minutes, or the worker not beating for two), claim, run, `done` with the result or `failed` with the error — a refusal from the platform's own rules fails at once, anything else is tried at most three times, 30 s and then 60 s apart. Payloads never hold credentials; the worker reads them from `source_host` when it runs, exactly as the gate does for inline calls ([API](use_api.md#jobs)).

One model per table, grouped by context (auth, organization, projects, configuration, activity, integrations, jobs); every request runs in one session that commits on success and rolls back on any exception. Ids are 36-character strings, valid on every dialect.

## What still lives in the web app

Nothing. The web app has no database connection, no secret and no migrations: it reads and writes through `/api/v1` and `/api/auth` with the caller's cookie. Every rule — who may do what, which token opens which repository, what a device may be granted — is Python.
