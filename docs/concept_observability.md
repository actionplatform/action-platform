# Observability

Every component reports to [Sentry](https://sentry.io) when given a DSN, and stays silent otherwise. Use one Sentry project per component so releases and issues do not mix: `cli`, `api`, `web`. The Python ones — CLI, MCP server, API — all start through `action_platform.bootstrap`: `.env` first, then Sentry.

| Component | Variable | Release tag | Extra |
|---|---|---|---|
| API | `AP_SENTRY_DSN` | `api@<version>` (the api component version) | always installed |
| CLI | `AP_SENTRY_DSN` | `cli@<version>` | opt-in: `pip install "action-platform[sentry]"` and export the DSN |
| MCP server | `AP_SENTRY_DSN` | `mcp@<version>` | same as the CLI |
| Web | `SENTRY_DSN` | `web@<version>` | `@sentry/nextjs`; browser, server and edge |

With the compose files and Dokploy, set `AP_SENTRY_DSN_API` and `AP_SENTRY_DSN_WEB` in `.env`; they reach the containers under the names above.

## Instance health

Sentry reports what went wrong; the instance also answers whether it is able to work.

- **`GET /api/health`** — no token, no details. `200 {"status": "ok", ...}` when the database answers, the migrations are at head and a worker was seen in the last minute for each of the two kind groups; `503` with the same body otherwise: `{status, database, migrations, workers: {light, deploy}}`. `light` is the worker that takes sync, release, push, install and the imports, `deploy` the one that takes deploy, readiness and tear-down. An instance run on purpose without one of them reports `503` for as long as it has none. It is a probe for a monitor; the containers' own checks stay on `/api/version`.
- **`GET /api/v1/instance/health`** — the owners of an organization, for that organization. The same fields plus the queue per job kind of that organization only (queued, running, age of the oldest queued job, whether a live worker takes that kind), whether the platform sends email, whether each of the organization's own OAuth apps is set up, and the versions. Nothing of the deployment itself — the workers by name, the mail server, Google sign-in, error reporting — is served to an organization.
- **`POST /api/v1/instance/test-email`** — owners only. Sends a message to the signed-in owner and answers `{sent, to, error}`; on failure `error` carries the SMTP server's text.
- **Settings → Status** in the web (owners) shows all of it, refreshed every ten seconds, with **Send test email**. Whoever runs the platform reads the rest from its containers, logs and `action-platform-api worker --check`.

Workers write a heartbeat (table `worker`: name, kinds, host, started, last seen; the host stays in the database and is not served) every fifteen seconds, also while a long job runs; one silent for sixty seconds does not count, and rows older than a day are dropped when a worker starts. `action-platform-api worker --check --name <name>` exits `0` when the worker of that name is alive and `1` otherwise; it is the healthcheck of `worker` (`--name worker`) and `worker-sync` (`--name worker-sync`) in the compose files. A job queued for more than two minutes with no live worker for its kind carries `no_worker: true`, and the web says `No worker is running for <kind> jobs` instead of waiting.

## What is sent

- Unhandled exceptions and HTTP 5xx, with the request route (never the body) and the release. In the web app every server action that answers `{ ok: false }` also reports the underlying error unless it is an expected API answer below 500 (`lib/result.ts`).
- Python `logging` records at INFO and above, as Sentry logs; the browser, server and edge send `console.warn` and `console.error` as logs.
- Traces for a sample of requests — `AP_SENTRY_TRACES_SAMPLE_RATE` / `SENTRY_TRACES_SAMPLE_RATE`, default `0.1`.
- In the browser, a session replay only when an error happens, with all text masked and media blocked.

`send_default_pii` / `sendDefaultPii` are off: no IPs, cookies, headers or user identifiers. Code-host tokens never enter a request body that Sentry could see — they travel in the `credentials` field of API requests, which the SDK does not capture.

The environment defaults to `production`; set `AP_SENTRY_ENVIRONMENT` / `SENTRY_ENVIRONMENT` to tell staging apart. With the compose files and Dokploy, `AP_SENTRY_ENVIRONMENT` in `.env` reaches the api, worker, worker-sync and web.

## Web and CLI details

The browser reads the DSN at runtime from the page, so no rebuild is needed to set or change it; server-side request errors are logged as JSON and forwarded. Source maps upload only when `SENTRY_AUTH_TOKEN`, `SENTRY_ORG` and `SENTRY_PROJECT` are present at build time; the published images build with them when the repository secret `SENTRY_AUTH_TOKEN` exists (see Releases below).

The CLI reports only when the SDK is installed and `AP_SENTRY_DSN` is exported — never from a developer's machine by default.

## Releases

When the platform deploys a stable `api/vX.Y.Z` or `web/vX.Y.Z` release through its docker target, the `Package Docker` workflow it dispatches registers the Sentry release `api@X.Y.Z` or `web@X.Y.Z` in the `action-platform` organization, with its commits (`set_commits: auto`) and the `production` environment. The worker image reports as `api` and shares the `action-platform-api` project; web goes to `action-platform-web`, and its source maps are uploaded by the Sentry Next plugin during the image build. The release name comes from each component's `LAST_VERSION`, the same value the SDKs report.

Add the repository Actions secret `SENTRY_AUTH_TOKEN` (an organization auth token or internal integration with the scopes `project:releases` and `org:read`); without it the steps are skipped and the workflow stays green. Link the GitHub repository under Sentry → Settings → Integrations so commits resolve, then add these code mappings:

| Project | Stack trace root | Source root |
|---|---|---|
| `action-platform-api` | `/usr/local/lib/python3.12/site-packages/app/` | `apps/api/app/` |
| `action-platform-api` | `/usr/local/lib/python3.12/site-packages/action_platform/` | `action_platform/` |
| `action-platform-web` | `app:///` | `apps/web/` |

## An app's logs, traces, alerts and metrics

`action-platform logs query|tail`, `traces list`, `alerts list` and `metrics query <cpu|memory|requests|errors|latency>` (MCP `logs_query`, `logs_tail`, `traces_list`, `alerts_list`, `metrics_query`; API `GET /api/v1/projects/{project}/apps/{app}/observe/{logs|traces|alerts|metrics}?scope=`, with `metric=` for metrics) read what an app's deployed targets say about themselves in one scope. The platform resolves where to read from the deploy itself: each deploy target may return an `ObserveDriver` (`DeployTarget.observer(ctx)`) built from what its deploy already knows, such as the account it deploys to and the names of the resources it made. Nothing about providers, drivers or connections is chosen or shown: the answer is the items per target.

A target without a driver, or whose driver does not read the signal, adds nothing; when no target serving the scope reads it, the answer is `available: false` with `no observability source for this app` (the CLI exits non-zero). Nothing is made up to fill the gap.

Every read is bounded on the server: at most a day back (`since`, 1 to 1440 minutes, default 60) and at most 500 items per target (`limit`, default 100). A tail is a poll, not a stream: `after` (epoch milliseconds, the newest timestamp already seen) returns only newer lines; `logs tail` polls every 5 seconds over the last 15 minutes and stops after 10 minutes at most.
