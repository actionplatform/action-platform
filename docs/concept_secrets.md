# Secrets

Secrets is the first **service** an app can enable on the platform. A secret is a named value applied to one or several of the app's [scopes](concept_scopes.md). The platform keeps the catalog; the value lives only in the organization's secret backend.

## Enable the service

The service is declared in [`platform.toml`](concept_manifest.md):

```toml
[services]
secrets = "platform"
```

`action-platform services add secrets` writes that line, and so does `services_add` on the hosted platform, which also enables the service on the app. The app's **Services** list it (`GET projects/{project}/apps/{app}/services`), and `PUT` or `DELETE projects/{project}/apps/{app}/services/secrets` enables or disables it (`app.configure`). The service cannot be disabled while the app keeps a secret.

## Connections

A **connection** belongs to the organization. It names a secret backend plugin, the account, the region and the role the platform assumes through its [identity](concept_identity.md), never a scope. One connection is the organization's **default**, and every secret is written through it. The first connection becomes the default; another one takes over with `POST services/secrets/connections/{id}/default`. A test (`POST services/secrets/connections/{id}/test`) asks the backend whether the connection works and keeps the answer as the connection's state. A connection still holding a value cannot be removed, and the default cannot be removed while another connection exists. Every connection route needs `connect.manage`.

## Backends

The core knows no provider. It defines the `SecretBackend` interface (`put`, `get`, `delete`, `list`, `metadata` and an optional `check`) in `action_platform.core.secrets`. The package ships no backend; a plugin package ships one under the `action_platform.secret_backend` entry-point group, the same way a deploy target ships under `action_platform.deploy_target`:

```toml
[tool.poetry.plugins."action_platform.secret_backend"]
vault = "my_vault_backend:VaultBackend"
```

The entry-point name is the backend's slug, the value a connection's `plugin` names; a plugin cannot take the slug of a built-in backend. A backend declares its connect form in `options` (the `Option` a plugin declares, with its action button) and may ship a `connect_template`, the stack its connect command deploys; `GET services/secrets/backends/{plugin}/connect.yaml` serves it without a session. A backend is built from the connection's settings (`account`, `region`, `role` and the backend's own options) and, where the platform can sign one, a function that answers its OIDC token for an audience. Each value is addressed by app, scope and name. `GET services/secrets/connections` lists the available backends next to the connections.

## AWS SSM Parameter Store (`aws-ssm`)

The `aws-ssm` backend ships in the `apx-aws` plugin, not in the package. Install it with `pip install apx-aws`; the hosted API image already includes it. It keeps each value as a `SecureString` parameter, encrypted with the account's default `aws/ssm` key, at `/action-platform/<app>/<scope>/<NAME>`.

**Breaking change.** Earlier versions built `aws-ssm` in, and `action-platform[aws]` installed boto3 for it. The package no longer ships any secret backend, and the `aws` extra is gone. Without a plugin that registers `aws-ssm`, connections that name it fail with "no secret backend 'aws-ssm' is installed" until `apx-aws` is installed.

The Secrets connection is its own: it does not reuse the AWS account connected for a deploy target under Connect › Cloud. The platform does the connecting. It is the OIDC issuer, and it assumes the role the connection names with its token for the organization (subject `org:<slug>:...`, audience `sts.amazonaws.com`), so no AWS key is ever stored.

Connecting works like the AWS Lambda connection. On **Connect → Secrets → AWS SSM Parameter Store → Configure**, press **Connect AWS**. The button copies a command and opens AWS CloudShell in `us-east-1`; paste the command and press Enter. It fetches the connect stack from the platform (`GET services/secrets/backends/aws-ssm/connect.yaml`, the `connect.yaml` the plugin ships), deploys it as `action-platform-secrets` with the platform's URL and the organization's slug, and prints the account ID. Put that ID in **AWS account ID**. Nothing else is asked: the connection takes the backend's name, the parameters live in `us-east-1` on the standard tier, and the organization's first connection becomes the default.

The stack is its own: its own role and its own connection record, even when the organization connected the same account for AWS Lambda. The stack creates:

- the IAM OIDC provider for the issuer. AWS allows one provider per URL in an account: the command passes the one another stack already created (the AWS Lambda connect stack, for one) as `OidcProviderArn`, and the stack then creates only the role. Running the command again keeps the provider the stack already uses;
- the role `ActionPlatformSecrets` (path `/action-platform/`), trusting tokens of `Organization` and any slug in `Organizations`. Running the command for another organization keeps the slugs the stack already trusts;
- its policy: `ssm:PutParameter`, `GetParameter`, `GetParameters`, `GetParametersByPath` and `DeleteParameter` on `/action-platform/*` only, `ssm:DescribeParameters` (AWS grants it on every parameter or none), and the `aws/ssm` key through SSM.

After an upgrade that changes the template (its `TemplateVersion` output), press **Connect AWS** again: CloudFormation updates the stack in place and the account ID stays the same.

Through the API, a connection takes these settings:

| Setting | Value |
|---|---|
| `plugin` | `aws-ssm` |
| `account` | the account ID the command prints; the role is `arn:aws:iam::<account>:role/action-platform/ActionPlatformSecrets` |
| `role` (optional) | another role ARN, which wins over `account` |
| `region` | where the parameters live; default `us-east-1` |
| `tier` (option) | `standard` (default) or `advanced` |

A standard parameter holds up to 4 KB, and a larger value is refused before it reaches AWS. The `advanced` tier holds up to 8 KB and AWS charges for each advanced parameter. The connection test assumes the role, writes a throw-away parameter under `/action-platform/_check/`, reads it back and deletes it, and reports each step. A refusal to assume the role answers `unauthorized` and names the token's subject.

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

Values are **overwrite only**. A value goes in with `POST` (a new secret) or `PUT` (a new version, optionally on a new set of scopes; a scope left out loses its value). No answer, log, job or table ever carries a value: not the management API, not the database, not `platform.toml`. The only answer with a value is the runtime read below.

## Runtime tokens and the runtime read

An application reads its secrets at runtime through the platform, never from the backend. It presents a **runtime token**: bound to one app and one scope, read-only and revocable.

`POST projects/{project}/apps/{app}/services/secrets/runtime-tokens {scope, name?, expires_in_days?, allowed_cidrs?}` issues one (`201`). The answer carries `token`, which starts with `apsr_`, once: the platform keeps only its SHA-256 digest and its first twelve characters (`prefix`) to name it. `GET .../runtime-tokens` lists the tokens with `last_used_at`, `expires_at`, `allowed_cidrs` and `revoked_at`, never the token itself; `DELETE .../runtime-tokens/{id}` revokes one for good (`204`).

A token issued with `expires_in_days` (1 to 3650) stops working at `expires_at`; an expired token answers the same `401` as a revoked one. Without it a token lives until revoked: the platform imposes no default expiry. An organization can cap the lifetime with `PUT services/secrets/policy {runtime_token_max_days}` (`GET` reads it, null lifts the cap; both need `settings.manage`): a token asked for longer is refused with `422`, and one asked without an expiry gets the cap. Tokens already issued keep their expiry.

A token issued with `allowed_cidrs` (IPv4 or IPv6 networks or single addresses, kept in canonical form) answers only reads from those networks; a read from anywhere else answers `403` (code `secrets_address_refused`, no value) and lands in the access log as `refused` with the token's prefix and the address. An empty list means anywhere. The client address is the one the rate limits and the audit log use: the peer, or the address a trusted proxy appended to `X-Forwarded-For`. Behind a reverse proxy, set `AP_TRUSTED_PROXIES` to the proxy's network; otherwise every read seems to come from the proxy, and a network list that leaves it out refuses every read. A header the client sends itself never counts.

The application sends the token as `Authorization: Bearer apsr_...`:

| Call | Answer |
|---|---|
| `GET /api/v1/runtime/secrets` | `{app_id, scope, items: [{name, version, value}]}`: every secret applied to the token's scope |
| `GET /api/v1/runtime/secrets/{name}` | the same shape with that one secret; `404` when it is not applied to the scope |

The platform resolves the app and the scope from the token and reads each value through the backend of the connection that holds it. A missing, unknown or revoked token answers `401` (code `secrets_runtime_token`); the secrets service disabled on the app `409`; a value the backend does not answer `502` (code `secrets_backend`) with the reason, never the value; more than 120 reads a minute with one token, counted across every API worker and replica, `429` (code `secrets_rate_limited`). Answers carry `Cache-Control: no-store`. Every read is logged and marks the token used, with the address it came from (`last_used_at` and `last_address` in the token list).

## Token injected on deploy

An app that enabled the service (`secrets = "platform"` under `[services]` in `platform.toml`) needs no manual token in the workloads the platform deploys. On each deploy the platform runs, it mints a runtime token for the app and the scope being deployed and hands the deploy target two environment variables for the deployed workload:

| Variable | Value |
|---|---|
| `AP_RUNTIME_TOKEN` | the fresh `apsr_...` token |
| `AP_API_URL` | the platform's public URL, for example `https://platform.example.com` |

The target applies them with the mechanism it already uses for environment (application environment for Dokploy, function environment for Lambda) through the `environment(ctx, variables)` method of `DeployTarget`, called before `deploy`, on every deploy. The method is mandatory: a target that does not implement it, and does not declare `no_workload = True` because it ships nothing that runs, fails the deploy before any target is touched, naming the target and the missing hook; a target whose `environment` raises fails the deploy before `deploy` runs. A deploy never reports success with a workload left without its token ([Workload environment](contribute_plugins.md#workload-environment)). The token exists in clear only in the deploy job and in the target's environment; the platform keeps only its digest, never logs it, masks it in the message of a deploy that failed (the deployment's error and the job's), and no list answers it. It is listed among the app's runtime tokens under the name `deploy`, with its expiry from the organization's cap when one is set.

Each deploy rotates it. Once the deploy succeeds, the platform revokes the token the previous deploy of that app and scope was given. When the deploy fails, or the target reports it failed, the new token is revoked and the previous one stays valid. Tokens issued by hand (`POST .../runtime-tokens`) are never touched, so they stay available for local development and runtimes the platform does not deploy. A dry run mints nothing.

The organization's audit trail records `runtime_token.issued_on_deploy` when a token is minted, `runtime_token.rotated` when a later deploy revokes it (`replaced_by` names the new token) and `runtime_token.discarded` when a failed deploy revokes its own; each carries `token_id`, `app_id` and `scope`, never the value.

## Runtime token threat model

A runtime token sits in the environment of the workload that reads with it. Anyone who can read that environment (a shell on the host, a process dump, a log that prints the environment, a CI job with access to the deploy variables) can read every secret of the token's app and scope, for as long as the token lives. The platform cannot tell that reader from the application.

- **Contain it.** Issue one token per app and scope, and one per workload when several run there, so a leak exposes one scope and revoking it stops one workload. Give it an expiry (`expires_in_days`, or the organization's cap) and limit it to the workload's networks (`allowed_cidrs`).
- **Notice it.** The token list shows `last_used_at` and `last_address`. Every address a token is read from for the first time lands in the organization's audit trail as `runtime_token.new_address` (`GET /api/v1/audit-events`), with the token's prefix in the subject and `token_id`, `app_id`, `scope`, `address` and `first_use` in the payload: an alert on that kind with `first_use` false flags a token read from somewhere new. A read refused by `allowed_cidrs` lands in the app's access log as `refused`.
- **Respond.** Revoke the token (`DELETE .../runtime-tokens/{id}`, `action-platform services secrets tokens delete`, `services_secrets_tokens_delete`): the next read answers `401`. Issue a new one and put it in the workload's environment; rotating the secrets the token could read is the safe assumption after a leak.

The platform never caches a value it read: every runtime answer carries `Cache-Control: no-store`, and each read asks the backend again. No access log line, audit event or error answer holds a value; they name the secret, the scope, the token's prefix and the address.

## SDKs

An application reads its secrets with an SDK: it takes the token from `AP_RUNTIME_TOKEN` and the platform URL from `AP_API_URL`, and talks only to the runtime read above.

| Language | Package | Repository |
|----------|---------|------------|
| Python | [`action-platform-secrets`](https://pypi.org/project/action-platform-secrets/) | [actionplatform/action-platform-secrets-python](https://github.com/actionplatform/action-platform-secrets-python) |

```python
from action_platform_secrets import Secrets

Secrets().get("DB_URL")
```

## Who may do what

| Action | Permission |
|---|---|
| Read the catalog, list runtime tokens | `secrets.view` on the project (developer and above; the `read` token scope) |
| Create, overwrite, retry a secret | `secrets.write` on the project (developer and above; the `write` token scope), plus `app.release` when the write reaches a scope of criticality `medium` or above (deployer and above; the `release` token scope) |
| Delete a secret | `secrets.delete` (maintainer and above; the `release` token scope) |
| Issue and revoke runtime tokens | `secrets.token` (maintainer and above; the `release` token scope) |
| Read the access log | `secrets.audit` (maintainer and above; the `release` token scope) |
| Read values at runtime | a live runtime token for the scope |
| Read or change the organization's maximum token lifetime | `settings.manage` |
| Enable or disable the service | `app.configure` |
| Manage connections | `connect.manage` |

## Access log

Every write and every runtime read lands in the app's access log (`GET .../secrets/access-log`): who, which secret and scope, the action (`created`, `updated`, `retried`, `deleted`, `read`, `refused`), the version and how it ended. A read names the runtime token by its prefix in `detail`.

## From the CLI and the MCP

```bash
action-platform services add secrets
action-platform services secrets create DB_URL --scope dev --scope prod   # prompts for the value, hidden
action-platform services secrets list
action-platform services secrets get DB_URL
action-platform services secrets update DB_URL --file ./db_url             # a new version on the same scopes
action-platform services secrets retry DB_URL prod
action-platform services secrets delete DB_URL --yes
action-platform services secrets log
action-platform secrets connections
action-platform services secrets tokens create prod --name web               # prints the runtime token once; expires in 90 days or at the organization's maximum
action-platform services secrets tokens create prod --expires-in-days 30     # stops working in 30 days
action-platform services secrets tokens create prod --allow 10.0.0.0/8       # read only from that network
action-platform secrets policy update 90 --yes                        # no runtime token lives longer than 90 days
action-platform services secrets tokens list                              # last use and the address it came from
action-platform services secrets tokens delete <id> --yes
```

The MCP tools are `services_secrets_list`, `services_secrets_get`, `services_secrets_create`, `services_secrets_update`, `services_secrets_retry`, `services_secrets_delete`, `services_secrets_log`, `secrets_connections`, `services_secrets_tokens_list`, `services_secrets_tokens_delete`, `secrets_policy_get` and `secrets_policy_update`. The old `secrets list`, `secrets set`, `secrets retry`, `secrets delete`, `secrets log` commands and `secrets_list`, `secrets_set`, `secrets_retry`, `secrets_delete`, `secrets_log` tools still answer, marked deprecated; `set` creates a secret whose name is new and updates one that exists.
