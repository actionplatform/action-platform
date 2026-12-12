# Secrets

Secrets is the first **service** an app can enable on the platform. A secret is a named value applied to one or several of the app's [scopes](concept_scopes.md). The platform keeps the catalog; the value lives only in the organization's secret backend.

## Enable the service

The service is declared in [`platform.toml`](concept_manifest.md):

```toml
[services]
secrets = "platform"
```

`action-platform service add secrets` writes that line, and so does `apps_service` on the hosted platform, which also enables the service on the app. The app's **Services** list it (`GET projects/{project}/apps/{app}/services`), and `PUT` or `DELETE projects/{project}/apps/{app}/services/secrets` enables or disables it (`app.configure`). The service cannot be disabled while the app keeps a secret.

## Connections

A **connection** belongs to the organization. It names a secret backend plugin, the account, the region and the role the platform assumes through its [identity](concept_identity.md), never a scope. One connection is the organization's **default**, and every secret is written through it. The first connection becomes the default; another one takes over with `POST services/secrets/connections/{id}/default`. A test (`POST services/secrets/connections/{id}/test`) asks the backend whether the connection works and keeps the answer as the connection's state. A connection still holding a value cannot be removed, and the default cannot be removed while another connection exists. Every connection route needs `org.manage`.

## Backends are plugins

The core knows no provider. It defines the `SecretBackend` interface (`put`, `get`, `delete`, `list`, `metadata` and an optional `check`) in `action_platform.core.secrets`. A plugin package ships a backend under the `action_platform.secret_backend` entry-point group, the same way a deploy target ships under `action_platform.deploy_target`:

```toml
[tool.poetry.plugins."action_platform.secret_backend"]
aws-ssm = "apx_secrets_ssm:SsmBackend"
```

The entry-point name is the backend's slug, the value a connection's `plugin` names. A backend is built from the connection's settings (`account`, `region`, `role` and the plugin's own options) and, where the platform can sign one, a function that answers its OIDC token for an audience. Each value is addressed by app, scope and name. `GET services/secrets/connections` lists the installed backends next to the connections.

## The catalog

For each secret the platform keeps the name, the scopes, a version, who created and changed it, and for each scope a state:

| State | Meaning |
|---|---|
| `pending` | the write has not run yet |
| `applied` | the backend holds the secret's version for that scope |
| `failed` | the backend refused; `error` says why, redacted of the value |

Writes to several scopes are not atomic. Each scope is written on its own and keeps its own state. A failed scope is written again with `POST .../secrets/{id}/scopes/{scope}/retry`: with a value it writes that value, without one it copies the current version from a scope where it was applied.

Two secrets of an app may share a name when their scopes do not overlap, such as `DB_URL` on `dev` and another `DB_URL` on `prod`. A scope the app does not have is refused.

Deleting a secret removes its value scope by scope; a scope the backend refuses stays `failed` and keeps the secret, and deleting again retries it. When the default connection changed, the next write of a scope removes the copy the previous connection held.

Values are **overwrite only**. A value goes in with `POST` (a new secret) or `PUT` (a new version, optionally on a new set of scopes; a scope left out loses its value). No answer, log, job or table ever carries a value: not the management API, not the database, not `platform.toml`.

## Who may do what

| Action | Permission |
|---|---|
| Read the catalog | reach the app |
| Create, overwrite, retry, delete a secret; read the access log | `secrets.manage` on the project (maintainer and deployer, the `release` token scope) |
| Enable or disable the service | `app.configure` |
| Manage connections | `org.manage` |

## Access log

Every write lands in the app's access log (`GET .../secrets/access-log`): who, which secret and scope, the action (`created`, `updated`, `retried`, `deleted`), the version and how it ended. Reads at runtime join it in a later release.

## From the CLI and the MCP

```bash
action-platform service add secrets
action-platform secrets set DB_URL --scope dev --scope prod   # prompts for the value, hidden
action-platform secrets list
action-platform secrets retry <id> prod
action-platform secrets delete <id> --yes
action-platform secrets log
action-platform secrets connections
```

The MCP tools are `secrets_list`, `secrets_set`, `secrets_retry`, `secrets_delete`, `secrets_log` and `secrets_connections`.
