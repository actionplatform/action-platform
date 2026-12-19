# Cloud identity

The platform is an OpenID Connect (OIDC) issuer, so deploys reach the cloud without stored access keys.

A deploy needs to be someone to the cloud it talks to. The platform does not keep cloud access keys; it signs a short-lived token that says which organization, project and app the deploy runs for, and the cloud trusts that token the way it trusts GitHub Actions — through OpenID Connect.

```mermaid
flowchart LR
    W[worker: deploy job] -->|mint sub=org:acme:project:shop:app:orders aud=sts.amazonaws.com| I[IdentityIssuer RS256]
    I --> T[JWT, 5 min, session tag]
    T -->|AssumeRoleWithWebIdentity ActionPlatformDeploy| STS[AWS STS]
    STS -->|temporary credentials, 1 h, tagged| P[deploy target: sam deploy]
    STS -.->|reads| K["/.well-known/jwks.json"]
```

## What the platform publishes

- `GET /.well-known/openid-configuration` — issuer (`AP_PUBLIC_URL`), `jwks_uri`, RS256.
- `GET /.well-known/jwks.json` — the public key. The pair is made on first use and kept in `signing_key` with the private half sealed by `AP_AUTH_SECRET`.

Both are open, served through the web app's domain, and what a cloud reads when you register the platform as an identity provider.

## Tokens

| Who asks | Subject | Extra claims |
|---|---|---|
| the worker, for a deploy job | `org:<org>:project:<project>:app:<app>` | `organization`, `project`, `app`, `stage` (the scope's name); for `sts.amazonaws.com`, the session tag below, added only when the organization, project and app are all known |
| `POST /api/v1/identity/token` — a caller with `app.release` on the project the body names, or without one on at least one project they reach (the CLI on a logged-in machine) | `org:<org>` (`:project:…:app:…` when the body names them) | `organization`, `project`, `app`, `actor` (the user's email), `scopes` (the permissions the caller holds on that project, or on every project they reach, and in the organization) |

`aud` is what the caller asks for (`sts.amazonaws.com`), `exp` five minutes out, `nbf` five seconds back, `jti` unique, and the header names the signing key (`kid`). A deploy target reaches the token through `ctx.identity_token(audience)` — None on a machine that is neither the platform nor logged in to one, and the target says so.

## Trusting it on AWS — a connected account

A token for `sts.amazonaws.com` about one app carries the session tag AWS reads from the claim `https://aws.amazon.com/tags`:

```json
"https://aws.amazon.com/tags": {
  "principal_tags": { "action-platform:prefix": ["ap-acme-shop-orders"] }
}
```

The account trusts the platform through the IAM-only connect stack of [apx-aws](https://github.com/actionplatform/apx-aws) (`apx_aws/shared/connect/deploy.yaml`), created once: an IAM OIDC provider for the platform, the `ActionPlatformAppBoundary` managed policy and one `ActionPlatformDeploy` role. Nothing of the platform runs in the account.

```mermaid
sequenceDiagram
    autonumber
    participant W as worker (deploy job)
    participant P as platform (IdentityIssuer)
    participant STS as AWS STS
    participant CF as CloudFormation

    W->>P: mint(sub=org:acme:project:shop:app:orders, aud=sts.amazonaws.com, stage)
    P-->>W: JWT (RS256, 5 min, principal_tags action-platform:prefix=ap-acme-shop-orders)
    W->>STS: AssumeRoleWithWebIdentity ActionPlatformDeploy + TagSession
    STS->>P: JWKS
    STS-->>W: temporary credentials (1 h), session tagged ap-acme--orders-
    W->>CF: sam deploy --stack-name ap-acme--orders--dev PermissionsBoundaryArn=… RolePath=/action-platform/ap-acme--orders-/ --tags action-platform:prefix=ap-acme--orders-
```

What the account enforces:

- **Trust** — `sub` must be `org:<org>:*` and `aud` `sts.amazonaws.com`; the session may carry only the tag `action-platform:prefix`, with a value `ap-<org>-*`.
- **One role, scoped per app** — the deploy role's policy names CloudFormation stacks, Lambda functions and layers, log groups and execution roles as `${aws:PrincipalTag/action-platform:prefix}-*`, so a session tagged for one app reaches none of another app's: the prefix is `ap-<org>--<app>-` (`action_platform.core.naming.aws_app_prefix`), and no slug holds `--`, so `ap-acme--web--*` never matches the app `web-x`'s `ap-acme--web-x--…`, nor a name made before, `ap-<org>-<project>-…`. A scope made before keeps its old prefix and its `<old prefix>-*` names (connect stack `TemplateVersion` 7). API Gateway permissions and the SAM artifact bucket (with its `aws-sam-cli-managed-default` stack) are shared within the account.
- **Execution roles within the boundary** — the deploy role creates roles only under the path `/action-platform/<prefix>/`, with `ActionPlatformAppBoundary` attached and its own prefix tag, and passes them to Lambda only. The target passes `RolePath` and `PermissionsBoundaryArn` to the template; the path, not the name, tells an app's roles apart. The boundary caps what a function may reach by the same tag.
- **Names fit** — the organization, app and scope are never cut: a name over a limit is refused, naming it. The old prefix of a scope made before is `ap-<org>-<project>-<app>` up to 53 characters (`action_platform.core.naming.aws_prefix`); a longer one keeps `ap-<org>-`, is cut, and ends in 6 hex chars of the full name's sha256, the same on every deploy.
- **Stack names** follow the prefix: the target passes `--stack-name ap-<org>--<app>--<scope>` itself (`<old prefix>-<scope>` for a scope made before); `samconfig.toml`'s `stack_name` only matters for a deploy with a repository's own role or the AWS CLI's chain.
- **Migrate name** moves a scope deployed under `ap-<org>-<project>-<app>` to the app's own prefix, without the project (`aws_app_prefix`): the deploy target's menu (Configuration › Deploy targets), `POST /api/v1/projects/{p}/apps/{a}/deploy-targets/{target}/migrate-name`, the `deployments_migrate` tool or `action-platform deployments migrate <target> --scope <scope> --migrate`. Every aws/lambda and aws/amplify target serving the scope gets its current release deployed under the new name and its health checked; that deployment becomes the URL the platform records for the target and scope; only then are the old stack or Amplify branch deleted, and the scope deploys under the new name from then on. It is refused while a custom domain belongs to the old resources or while they hold data — a CloudFormation type of `AWS::DynamoDB::Table`, `AWS::DynamoDB::GlobalTable`, `AWS::S3::Bucket`, `AWS::SQS::Queue`, `AWS::Kinesis::Stream`, `AWS::RDS::*`, `AWS::EFS::*`, `AWS::ElastiCache::*`, or a nested `AWS::CloudFormation::Stack` whose resources are not listed, read from the target's `diagnose` `details.resources` (a plugin that does not report it is refused, named), a failed deploy or health check leaves them serving, and a failed deletion keeps the scope on the old name until Migrate name runs again. A dry run by default (`--migrate` runs it); the run is a `migrate_name` job, recorded as a deployment of each target.
- **Who may deploy which app** is the platform's decision: it signs a token about an app only for a job or a caller allowed to release it.

The deploy role's ARN is the one setting the plugin asks for (Connect → Cloud → AWS Lambda → Configure → *AWS account ID*, which also takes the role's ARN), stored per organization in `plugin_option` and handed to every deploy job as `AP_AWS_LAMBDA_ROLE_ARN` with `AP_APP=<org>/<project>/<app>`.

`[deploy] role_arn = "…"` in a repository still works for a role of its own: the platform registered once per account as an identity provider, a trust policy on `aud` and `sub`, `sts:AssumeRoleWithWebIdentity` with the same token.

## Why not keys

A stored key is one secret for every app and every scope, valid until someone rotates it, invisible in CloudTrail beyond the user it belongs to. A token per deploy is scoped to one app, expires in minutes, and the cloud logs the `sub` — the audit trail names the app, not a shared account.

Step by step: [Deploy to AWS Lambda](guide_aws_lambda.md). Security overview: [Security](reference_security.md).
