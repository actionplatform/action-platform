# Security

How the platform authenticates people and programs, protects secrets, verifies webhooks and reaches the cloud. Each item states what the code does today. Reporting a vulnerability is in [SECURITY.md](../SECURITY.md).

## Model

```mermaid
flowchart LR
    U[Browser] -->|session cookie| WEB[Web app]
    C[CLI / MCP] -->|bearer token| API
    WEB -->|same session| API[API]
    H[Code host] -->|signed webhook| API
    API --> DB[(Postgres<br/>sealed secrets)]
    WK[Worker] -->|5-minute OIDC token| CLOUD[Cloud account]
```

The web app is a client of the API. Every permission decision is made by the API: the caller's role in the organization, narrowed by the token's scope and reach. [Access control](concept_access_control.md).

## People

| Item | Behaviour |
|---|---|
| Sign-up | closed. The first account needs the setup token derived from `AP_AUTH_SECRET` (or `AP_SETUP_TOKEN`), compared in constant time. Everyone else joins by invitation |
| Passwords | scrypt (N=16384, r=16, p=1, 64-byte key) with a random salt, NFKC-normalised, compared in constant time; at least 8 characters |
| Google sign-in | optional (`AP_GOOGLE_CLIENT_ID`, `AP_GOOGLE_CLIENT_SECRET`); signs in an existing account or one with a pending invitation |
| Sessions | random token, 7-day lifetime refreshed after one day; the cookie is HMAC-SHA256 signed, `httpOnly`, `SameSite=Lax`, `Secure` behind HTTPS. A disabled user's sessions are deleted on use |
| Password reset | a link valid 30 minutes, sent only when SMTP is configured. Setting the new password signs out every session and revokes every API token of the account |
| Rate limits | per client IP, counted in the database (`rate_limit_counter`, fixed one-minute windows) so every API worker and replica shares one limit and a restart keeps the count: sign-in, sign-up, password change, forgot, reset, Google, device code, device token, opening, accepting, sending and verifying an invitation. Five wrong passwords lock the account for 15 minutes, on every worker. Runtime secret reads: 120 a minute per runtime token, shared the same way |

## Programs

| Item | Behaviour |
|---|---|
| API tokens | minted by `action-platform login` (browser device flow) or the web app; HS256 JWT signed with a subkey of `AP_AUTH_SECRET`. The JWT itself is not stored; its id is looked up on every call, so revoking it takes effect at once |
| Lifetime | 90 days; 30 days with the `admin` scope |
| Scope and reach | `read`, `write`, `release`, `admin`; one organization or all, optionally one project or one app. Never more than the owner's role |
| Visibility | **Team → Sessions** (the key icon *Connected apps* next to your name) lists each token, the programs seen using it and every browser session, all revocable |
| Runtime tokens | `apsr_…`, bound to one app and one scope, read-only; only a SHA-256 digest is stored. They may expire and be limited to networks, and a read from a new address is recorded. [Secrets › Runtime tokens](concept_secrets.md#runtime-tokens-and-the-runtime-read) |
| Shared API secret | routes outside `/api/v1/` and `/api/auth/` require `Authorization: Bearer <AP_API_TOKEN>`, compared in constant time; it is not an identity, so `/api/apps/*` refuses it and answers only a caller the `/api/v1` gate identified. The API refuses to start without it unless `AP_ALLOW_UNAUTHENTICATED=1`. Open paths: `/api/version`, `/api/health`, `/docs`, `/redoc`, `/openapi.json`, `/.well-known/openid-configuration`, `/.well-known/jwks.json` |

## Secrets at rest

`AP_AUTH_SECRET` is the root secret. Per-purpose subkeys are derived from it with HKDF. Source-host tokens, CI server tokens, OAuth app secrets and keys, webhook secrets, plugin secrets and the OIDC private key are sealed with AES-256-GCM before they reach the database. Plugin secrets stored in plain text by an older version are sealed on boot. Losing or rotating the secret: [Operations](start_operations.md#losing-the-auth-secret).

## Web requests

| Item | Behaviour |
|---|---|
| Cross-site requests | a mutating `/api/v1` call without an `Authorization` header is refused when its `Origin` or `Referer` names another host |
| Content Security Policy | per-request nonce, `strict-dynamic`, `frame-ancestors 'none'`, `base-uri 'self'` |
| CORS | off unless `AP_CORS` lists origins |
| Proxies | `X-Forwarded-For` is trusted only from `AP_TRUSTED_PROXIES` (private ranges by default) |

## Webhooks

| Host | Verification |
|---|---|
| GitHub | `X-Hub-Signature-256` HMAC |
| Bitbucket | `X-Hub-Signature` (SHA-256) HMAC |
| GitLab | `X-Gitlab-Token` |

All compare in constant time. A host with no stored secret, or an empty one, is refused. Webhook bodies are capped at 2 MB.

GitHub App deliveries reach `/api/webhooks/github-app`. The organizations a delivery reaches are only those whose stored secret verifies the signature. The `X-GitHub-Hook-Installation-Target-Id` header only narrows which secrets are tried. Fields in the body (`organization`, `installation`, repository owner) never choose an organization. The repository name then finds apps inside those organizations only, on a GitHub host.

### Checking the routing in production

1. For each organization that holds the GitHub App, push a commit to one of its apps.
2. In the GitHub App settings, Advanced, check the delivery got `202`.
3. In each organization, check that only the pushed app shows a new last webhook time.
4. Send a forged delivery and expect `403`:

```bash
curl -s -o /dev/null -w '%{http_code}\n' -X POST "$API_URL/api/webhooks/github-app" \
  -H 'x-github-event: push' -H 'x-github-hook-installation-target-id: <app id>' \
  -H 'x-hub-signature-256: sha256=0000' -d '{"repository":{"full_name":"<owner>/<repo>"}}'
```

## Templates and plugins

- Templates from repositories other than the official one render in a separate process, with a sandboxed Jinja environment, no hooks, no platform secrets in the environment and symlinks confined to the template. [Templates › How a template is rendered](concept_templates.md#how-a-template-is-rendered).
- A plugin is Python code that runs inside the API and the worker. Install only plugins you trust. [Plugins › Trust](use_plugins.md#trust).

## Network and logs

- Outbound calls from the API and the worker refuse private and link-local destinations unless `AP_ALLOW_PRIVATE_NETWORKS` allows them.
- CI logs passed through the platform are masked for known secret shapes (tokens, keys, `Authorization` headers).

## Cloud access

The platform stores no cloud access key. For a deploy, the worker signs an RS256 token about one app, valid five minutes. On AWS, the connected account exchanges it for one-hour credentials on the `ActionPlatformDeploy` role, limited by a session tag to the app's own stacks, functions, layers, log groups and execution roles. Execution roles are created only under the app's path and with the `ActionPlatformAppBoundary` permissions boundary. [Cloud identity](concept_identity.md).

## What is recorded

The platform keeps:

- the organization's audit events: invitations, member and team changes, imports, the default branch protection, executed approvals and runtime token reads from a new address, read by `org.manage` only ([Access control › Audit events](concept_access_control.md#audit-events));
- approval requests with each decision, its note and its timeline ([Approvals](concept_approvals.md));
- the deployment history, with the executor and the person who deployed;
- job logs of every sync, release, readiness check, deploy and tear-down;
- each app's secrets access log: who wrote or read which secret in which scope, never a value ([Secrets](concept_secrets.md#access-log));
- branch protection events, including drift and who changed it when the host says;
- agent session timelines ([Agent sessions](concept_agent_sessions.md));
- the programs seen using each API token;
- the activity feed of releases, deployments, CI runs and pull requests.

`access audit` compares access on GitHub and other services with the roles on the platform. It reports drift; it is not an audit trail. [Service access](concept_service_access.md).
