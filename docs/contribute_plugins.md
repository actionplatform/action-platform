# Writing a plugin

Start from the template repository [actionplatform/apx-example](https://github.com/actionplatform/apx-example); [actionplatform/apx-aws](https://github.com/actionplatform/apx-aws) is a complete one (deploy targets, overlays, a secret backend, CLI, tools).

One repository per plugin is the rule. `apx-aws` is the exception: one package ships every AWS service (`aws-lambda`, `aws-amplify`, `aws-ssm`), each under its own entry points, so they share one session and one connect stack.

## Names

| | Format | Example |
|---|---|---|
| repository | `actionplatform/apx-example-<slug>` or `<you>/apx-<slug>` | `apx-aws` |
| PyPI | `apx-<slug>` | `apx-aws` |
| module | `apx_<slug>` | `apx_aws` |
| slug | `[a-z][a-z0-9-]*`, 2–32 chars (the official index's rule); not `access`, `ci` or `github`, which the core refuses, nor `core platform official admin system test internal`, which the official index refuses | `aws-lambda` |

## The package

```toml
[project]
name = "apx-aws"
dependencies = ["action-platform>=0.16"]

[project.entry-points."action_platform.plugins"]
aws-lambda = "apx_aws.lambda_:AwsLambdaPlugin"

[project.entry-points."action_platform.deploy_target"]
"aws/lambda" = "apx_aws.lambda_.target:LambdaTarget"

[project.entry-points."action_platform.release_strategy"]
calver = "apx_calver:Calver"

[project.entry-points."action_platform.changelog"]
plain = "apx_calver:Plain"
```

`action_platform.plugins` is the one group every plugin declares; the others are optional and name providers `platform.toml` picks (`[deploy] target`, `[release] strategy`, `[release] changelog`, `[source_host] kind`).

## The class

```python
from pathlib import Path

from action_platform.abc import Option, Plugin, Surface


class AwsLambdaPlugin(Plugin):
    slug = "aws-lambda"
    name = "AWS Lambda"
    description = "Deploy to AWS Lambda with SAM"
    min_core = "0.16"
    needs = ["env: AWS_PROFILE or AWS_ACCESS_KEY_ID", "tool: sam, aws"]
    options = [
        Option("role_arn", "Deploy role ARN", "text", help="The deploy role of your connected AWS account.", required=True),
    ]

    @property
    def overlays(self) -> Path:
        return Path(__file__).parent / "overlays"

    def register(self, surface: Surface) -> None:
        if surface.mcp is not None:
            @surface.mcp.tool()
            def logs(function: str, minutes: int = 15) -> dict:
                ...

        if surface.cli is not None:
            surface.cli.add_typer(cli.app, name="aws-lambda")

        surface.core.replace("deployer", RetryingDeployer)

    def after_deploy(self, results) -> None:
        ...
```

- `register` only declares. No I/O, no threads, no connections at import or in `register`; the tools and commands do the work when called.
- `surface.mcp.tool()` is the core's own decorator: the tool comes out as `aws_lambda_logs` (slug with hyphens as underscores, then the name — MCP clients accept `[A-Za-z0-9_-]` only), gets input and output schemas from the annotations (return a pydantic model or a typed dict), and a raised `ActionPlatformError` reaches the model as the tool's error text. While the plugin is disabled the tool answers with an error instead of running.
- `surface.core` is the wiring. `replace(slot, cls)` puts a **subclass** of the core's class in a slot; anything else is refused. Slots: `gitflow_rules` (`core.flow.gitflow.Rules`), `gitflow` (`core.flow.workflow.GitFlow`), `releaser` (`core.release.release.Releaser`), `deployer` (`core.release.deploy.Deployer`), `readiness` (`core.release.readiness`), `installer` (`core.scaffold.installer.Installer`), `scaffolder` (`core.scaffold.scaffolder.Scaffolder`). Disabling the plugin restores what it replaced.
- `overlays` points at a directory shaped like the templates repository: an `index.json` with `clouds` (`id`, `description`, `types`, `languages`, and optionally `excludes`: `{template, reason}` rows for templates the cloud cannot host) and one `cloud/<name>/` directory per cloud. A directory with a `cookiecutter.json` is rendered like the official overlays; without one it is copied as it is, file over file — enough for most plugins. Together with a `DeployTarget` of the same name, that is a complete cloud.
- `surface.options` is the plugin's key/value store — `get(key, default)`, `set(key, value)` (anything JSON carries), `delete(key)`, `all()`. A file per plugin on a machine, a table on the hosted platform; the plugin never cares which. On the hosted platform every job runs for one organization, and the store reads that organization's values, secrets opened — a hook or a tool never sees another organization's, nor the platform's unless it shares them.
- `options` declares the settings a user fills in: `Option(key, label, kind, help, required)` with `kind` one of `text`, `url`, `secret`, `bool`; `action_label` and `action_url` put a button beside the field that opens the URL, after copying `action_copy` (a command to paste there) when set, with `{issuer}` and `{organization}` filled in (the AWS Lambda plugin's **Connect AWS** is one); `default` names the value the plugin uses while the field is empty (`Option("url", "Sentry URL", "url", default="https://sentry.io")`), and the form shows it as the field's placeholder — the plugin still applies it itself, `surface.options.get(key) or default`. The hosted platform draws the form behind **Configure** on the plugin's card under **Connect** from this list and stores each value under `key`, per organization; the CLI reads the same keys from the file. A plugin with no `options` shows up as installed and nothing else. `name` is the title shown; the slug when empty.
- `after_release(ctx)`, `after_deploy(results)`, `after_pull_request(ref)` run after the real thing; an exception is logged and never undoes the action.
- `access(options)` brings access on the plugin's service — see [Access](#access).
- On a machine a plugin may fall back on the user's environment (`DOKPLOY_URL`); on the hosted platform the environment is the worker's and holds nothing for it. `action_platform.plugins.machine_env()` is the environment a plugin may read — empty on the platform, where `hosted()` is true —, `stored_options(slug, options)` the options its setting falls back on — the ones handed over, else its file on a machine and nothing on the platform — and `base_env(granted)` the environment of a tool it runs: the locale, `PATH`, `HOME`, the proxy and certificate variables, and the credentials it was granted, never the rest of the process's variables.

## Providers

| ABC | Entry-point group | Picked by |
|---|---|---|
| `abc.DeployTarget` — `preflight`, `create`, `deploy`, `switch_traffic`, `rollback`, `diagnose`, `delete` for a target the platform runs; `verify(version)`, `url(version)` for every kind; `readiness(ctx) -> list[Check]` for what the target can verify about a deploy of `ctx.next_version` to `ctx.stage` without building or changing anything — credentials, permissions, the destination's state — each a `Check(id, ok, detail, level, severity, fix)`; an `error` severity blocks the deploy, a `warning` informs, a raised `DeployError` becomes one failed check; `ctx.observed` is true when someone else deploys the target and the platform only records it, and its checks then never block. `lock_key(ctx) -> str | None` names what a deploy to `ctx.stage` changes that other apps or scopes may deploy to as well, such as a stack, read from the release the deploy ships through the same context `deploy(ctx)` gets: two deploys with the same key never run at once; None, the default, adds no lock. Read the repository through `ctx.files` (`exists`, `read_text`, `list` at the release): on the platform it reads through the code host, while touching `ctx.repo_root` downloads the release's archive first ([no clone](contribute_architecture.md#reading-a-repository-without-a-clone)) | `action_platform.deploy_target` | `[deploy] target`, `[[deploy.targets]] kind` |
| `abc.CIRunner` — `test`, `runs(job, limit)`, `run` (a `Run` with `parameters`, `causes`, `changes`), `start(job, ref)`, `cancel(job, number)`, `retry(job, number)`, `run_of`, `stages` (`Stage`: `id`, `name`, `status`, `started_at`, `duration_ms`, `parent_id`; `stage_tuples` gives the earlier `(name, status)`), `log(job, number, start, node)` (`LogChunk`: `text`, `next_start`, `more`, and `start` / `size` on a tail read), `checks(ref)` (`Check`: `name`, `status`, `url`, `run`, `job`), `log_size(job, number, node)` (the log's length; without it `log_tail` answers the first window), `log_tail` and `log_before` (built on `log` and `log_size`), `tests` (`TestReport` or None), `artifacts` / `artifact`, `queue` (`QueueItem`), `executors` (`Executor`), `pending_inputs` (`PendingInput`), and `trigger`, `wait`, `logs`; each raises `NotImplementedError` where the system cannot answer. The constructor takes `base_url`, `token`, `username` for a server of its own; on a machine the core's `pipelines_*` tools build it from `AP_<KIND>_URL`, `_USER`, `_TOKEN`, then the plugin's `url`, `user`, `token` options | `action_platform.ci_runner` | `[[deploy.targets]] run_by`; a CI host's `kind` on the hosted platform |
| `abc.SourceHost` — tags, releases, pull requests; a host may add `ReadsRepository` (`commits(repo, ref, limit, path)`, `compare(repo, base, head)`, `file(repo, ref, path)`, `tags(repo)`) to answer what a clone would, and `ReadsTree` (`tree(repo, ref)`, `archive(repo, ref, dest)`) to read a release without one | `action_platform.source_host` | `[source_host] kind` |
| `abc.ReleaseStrategy` — `next(current, level, prerelease, taken)`, `is_prerelease` | `action_platform.release_strategy` | `[release] strategy` |
| `abc.ChangelogRenderer` — `render(version, commits)` | `action_platform.changelog` | `[release] changelog` |
| `core.secrets.SecretBackend` — `put(ref, value)`, `get(ref)`, `delete(ref)`, `list(app, scope)`, `metadata(ref)` and an optional `check()` answering `BackendCheck(status, detail, steps)`; built from a connection's `settings` (`account`, `region`, `role` and the plugin's options) and `identity(audience)`, the platform's OIDC token for the organization; a `SecretRef` is `(app, scope, name)`; never log or raise a value ([Secrets](concept_secrets.md)) | `action_platform.secret_backend` | the organization's default secret connection (`plugin`) |

A disabled plugin's providers disappear from every lookup.

### Workload environment

Every `DeployTarget` implements `environment(ctx, variables)` or declares `no_workload = True`; there is no third choice. On each deploy the platform runs for an app with [platform secrets](concept_secrets.md#token-injected-on-deploy), it hands the target `AP_RUNTIME_TOKEN` and `AP_API_URL` through `environment`, after `preflight` and before `deploy`, and the target sets them in the deployed workload's environment with the mechanism it already uses for environment: the application's environment for Dokploy, the function's environment for Lambda, the service's for Cloud Run. The values reach the workload on every deploy, not only the first.

- A target that ships something that runs (a function, a container, a site with a server) implements `environment`. A variable it cannot set raises `DeployError`; the deploy then fails before `deploy` runs, never reporting success without the token.
- A target that ships nothing that runs (a package registry, a static artifact) declares `no_workload = True` on the class. The registries the core knows (`pypi`, `npm`, `docker`, `go`, `packagist`) do.
- A target with neither fails the deploy before any target is touched, with `<target> cannot receive the workload environment`: the base `environment` refuses rather than ignore the variables.
- A target run by a CI job (`run_by` other than `platform`) hands the variables to the provider of its kind; a kind with no provider installed fails the deploy.
- Never log, print, emit or put a value in an exception or a `DeployResult`: name the variables, never their values. The platform masks the values in a failure's message, but a value written elsewhere (a log line, a file, a parameter shown in the deploy's output) stays there.

`action_platform.core.release.workload.conforms(Target)` answers whether a class honours the contract; a plugin's tests assert it for each target it ships, and the core's tests assert it for every target installed next to it.

## Access

A plugin that owns a service can also own who has access to it. It returns an `AccessProvider` from `Plugin.access(options)`, and the platform's [service access](concept_service_access.md) — `access_audit`, `access_sync`, `access_grant`, `access_revoke`, `access_offboard`, `access_who` — runs over every installed plugin that does. GitHub is the platform's own service (`action_platform/providers/access/github/`, on the organization's GitHub connection): the slug `github` is reserved, and a provider a plugin returns under the name `github` is never used.

```python
from action_platform.abc import AccessProvider, Option, Plugin
from action_platform.core.service_access import AccessError, Grant, Http, Op


class VaultAccess(AccessProvider):
    name = "vault"
    levels = {"org": ("member", "admin"), "repo": ("read", "write")}

    def __init__(self, url: str, token: str) -> None:
        self.http = Http("vault", url, {"authorization": f"Bearer {token}"})

    def read(self) -> list[Grant]:
        return [
            Grant("vault", m["login"], "org", m["role"])
            for m in self.http.pages("members")
        ]

    def apply(self, op: Op) -> None:
        ...


class VaultPlugin(Plugin):
    slug = "vault"
    options = [Option("url", "URL", "url"), Option("token", "Token", "secret")]

    def access(self, options):
        if not options.get("url"):
            return None

        if not options.get("token"):
            raise AccessError("vault: set the token option")

        return VaultAccess(options.get("url"), options.get("token"))
```

| Member | Contract |
|---|---|
| `name` | the service, as tools and the mapping name it; one provider per service |
| `levels` | resource kind → levels, lowest first; a resource is `<kind>` or `<kind>/<name>` |
| `read()` | every grant the service holds today, `(service, account, resource, level)`; accounts compare without case |
| `apply(op)` | one `add`, `change` or `remove`; raise `AccessError` when the service refuses — the message names the service and the call, never a credential |
| `companions(resource)` | grants the service needs beside this one to be usable (a repository grant needs organization membership); `access_grant` adds the missing ones |
| `expand(grants)` | the grants the service implies alongside the wanted ones, so they are not reported as drift |
| `guard(ops, live)` | changes refused before anything is sent, with the reason — at least: never the last administrator; a refused `org`/`global` change holds every other change of that account |
| `order(op)` | the order changes are sent in; by default organization-wide adds first and removes last |

`Http(service, base, headers)` is the JSON client the bundled plugins share: `call(method, path, body=…, query=…, form=…, ok=…)` answers the decoded body and raises `AccessError` on any status of 400 or more that `ok` does not list; `pages(path)` follows `Link: rel="next"`; `text(path, tail_lines=None)` reads a plain-text body (a console log) as a stream, whole or only its last `tail_lines` lines. An error message names the service, the method and the path, never a header; an HTML error page shows up only as its `<title>`. The headers go only to the origin of `base`: an absolute path or a `next` link elsewhere raises `AccessError`, and a redirect elsewhere is followed without them (`action_platform/core/security/destination.py`).

### Connections instead of a token

A plugin should not make anyone paste a personal token. It declares the organization's connections it reads in `connections`, and takes a live token from `options.credential(kind)`:

```python
from action_platform.abc import Connection, Plugin


class VaultPlugin(Plugin):
    slug = "vault"
    connections = [
        Connection("github", scopes=("admin:org",), permissions=(("members", "write"),)),
        Connection("sentry", scopes=("member:admin", "team:write")),
    ]

    def access(self, options):
        found = options.credential("sentry")

        if found is None:
            raise AccessError("vault: connect Sentry")

        return VaultAccess(found.api_url or "https://sentry.io/api/0", found.token)
```

| Kind | The connection | What the declaration adds |
|---|---|---|
| `github`, `gitlab`, `bitbucket` | the code host the organization connected under **Connect → Git** — the OAuth host first, then one added with a token | its `scopes` join what connecting asks the provider for; a GitHub App created from the platform's manifest also carries its `permissions`, and **Connect → Git** names an installation that lacks one |
| `sentry` | an OAuth connection of its own, started through the platform's OAuth route (the web app has no page for it) | its `scopes` join what connecting asks Sentry for |

`credential(kind)` answers a `Credential` — `token`, `login`, `api_url` (None for the public service), `scopes` (what was granted, when the provider says), `app` (the GitHub App slug when the token comes from one) — or `None`: on a machine, for a kind the plugin did not declare, or while nothing is connected. The token is refreshed before it is handed over and is the caller's for that call only; never log it, never put it in an error. When it lacks a scope or a permission the plugin needs, raise an `AccessError` that names the missing one and the click that grants it (reconnect, accept the app's new permissions). A token option may stay for platforms without the connection; read it first and fall back to the connection.

`access(options)` reads **only** `options`: on the hosted platform they are the calling organization's values of the plugin (secrets opened for that call), so an environment variable would leak one organization's credential into another's. Return `None` while the options do not configure the service and raise `AccessError` naming the missing key when they half do; the audit shows it as a failed service. Keep it cheap — it runs on every access call. Test with `action_platform.testing.access` (`MemoryDirectory`, and `MemoryProvider` as a reference) and the core's `Access`: the first sync imports and changes nothing, a second one is a no-op.

Log through `self.logger` (the plugin's own logger, wired at load to the platform's job log) or `action_platform.runtime.logging.logger`; a logger of your own named after your package works too — every plugin's package is attached when it is discovered. Long commands should stream: run them through `action_platform.core.process.stream(args, cwd, env)` — every line reaches whoever follows the job (the web's run log, `action-platform admin jobs logs <job-id> --follow`) as it appears, and the tail comes back for the error — or `emit(line)` from `action_platform.runtime.logging` for lines of your own. Output the platform never sees is output nobody can debug.

`runtimes(language)` (a classmethod) lists the `[project] runtime` values the target runs, each a `RuntimeVersion(id, language, label, deprecates)` from `action_platform.core.language_runtime`; the default None means any, as for a container. Readiness then checks the setting against that list, against the version the repository declares (`.python-version`, `requires-python`, `.nvmrc`, `engines.node`, …) and warns 180 days before `deprecates`. `pin_runtime(root, runtime)` rewrites the target's own files (a SAM template's `Runtime:`) so a change of the setting reaches them; it answers the paths it changed.

`readiness` is optional — the default answers nothing and the release is checked statically only. Keep it read-only and cheap: it runs on the worker right after every release, for every scope, and again whenever someone asks. Name checks `<area>.<what>` (`aws.permissions`, `stack.state`, `destination.version`), put the way out in `fix`, and never let it build — that is what `deploy` is for. `apx-aws`'s `LambdaTarget.readiness` is the reference: tooling, template present, stack name, credentials, stack state, `iam:SimulatePrincipalPolicy` for the actions the template needs, `sam validate --lint`.

## Connection check

`check_connection(options, identity)` answers whether the organization's options really work, acting as a deploy would. `identity(audience)` signs the platform's OIDC token about the organization; it is None where nothing can sign. Answer a `ConnectionCheck` with a status — `connected`, `unauthorized` (the service refused the organization's identity or key), `error` (it could not be asked) or `not_configured` — a line of `detail` and the `facts` learned. The platform runs it after options are saved, on demand and daily, and shows the result on the Connect card. Change nothing, and return `unauthorized` or `error` instead of raising.

```python
def check_connection(self, options, identity=None):
    if not options.get("url"):
        return ConnectionCheck("not_configured", "set the url option")

    return ConnectionCheck("connected", "key accepted", {"version": "1.2"})
```

## Deployment strategies

The core owns the strategies (`recreate`, `rolling`, `blue_green`, `canary`, `shadow`) and their plans ([deployments](concept_deployments.md#strategies)). A deploy target takes part by returning a `TargetOperations` from `DeployTarget.operations()`; the default `None` keeps the target on `recreate`, its `deploy` as before.

```python
from action_platform.abc import DeployTarget, TargetOperations
from action_platform.core.rollout import OperationContext, OperationResult


class LambdaOperations(TargetOperations):
    name = "aws/lambda"

    def supports(self) -> set[str]:
        return {"deploy_new", "shift", "health", "retire_old", "rollback", "status"}

    def native_strategies(self) -> set[str]:
        return set()

    def shift(self, ctx: OperationContext) -> OperationResult:
        weight = ctx.params["weight"]
        ...
        return OperationResult(True, f"{weight}% on {ctx.version}", external_ref=alias)


class LambdaTarget(DeployTarget):
    def operations(self) -> TargetOperations:
        return LambdaOperations()
```

| Member | Contract |
|---|---|
| `supports()` | operation ids among `deploy_new`, `shift`, `mirror`, `replace`, `retire_old`, `rollback`, `health`, `status` |
| `native_strategies()` | strategy ids the target runs itself; the platform calls `run_native(ctx, strategy, config)` once and follows `status` |
| `deploy_new(ctx)` | start the release beside the running one; `ctx.params["weight"]` is the traffic it gets (0, or 100 for recreate) |
| `shift(ctx)` | send `ctx.params["weight"]` percent of traffic to the new version |
| `mirror(ctx)` | `ctx.params["on"]`: copy live traffic to the new version without serving its answers, or stop |
| `replace(ctx)` | replace the running version on `ctx.params["upto"]` percent of the instances, `batch_percent` at a time |
| `retire_old(ctx)` | remove the version that no longer serves; with `ctx.params["retire"] == "new"` (shadow) remove the new one instead |
| `rollback(ctx)` | put the previous version back on all traffic |
| `health(ctx)` | whether the new version is healthy; `ok=False` fails the step, and with `auto_rollback` rolls back |
| `status(ctx)` | how the operation `ctx.operation` of step `ctx.step` stands: `data["state"]` `running`, `succeeded` or `failed` |

Every call gets an `OperationContext` — `app` (`<org>/<project>/<app>`), `tag`, `version`, `scope`, `strategy`, `config` (the strategy's, validated), `params` (the step's), `operation`, `deployment_id`, `step`, `external_ref` and `data` (what earlier steps answered), and `deploy`, the `Context` a deploy receives, checked out at the tag, with `env` and `identity_token(audience)` — and answers an `OperationResult(ok, detail, external_ref=None, data={})`. Never raise for an expected refusal: answer `ok=False` with the reason; an unexpected exception is retried by the job, which then asks `status` first. An operation that only starts something answers `data={"state": "running"}` and is followed with `status`. Keep each operation idempotent: a call is repeated when `status` cannot answer. A `data["url"]` becomes the deployment's URL.

A strategy is supported when it is native or `supports()` covers every operation its plan needs. Test with `action_platform.testing.operations`: `MockOperations` and `MockTarget` for the platform side, and `contract_problems(ops, operation_context())` — empty when a target's operations keep the contract (it calls every operation, so point it at a sandbox).

## Rules for the official index

- No side effects at import; nothing outside `register` and the tools themselves.
- No assignment to `action_platform.*` attributes (monkey-patching): replace a slot or propose a hook in the core.
- `needs` says every host the plugin talks to and every environment variable it reads.
- Tests with `action_platform.testing.fixtures` (`TempCase`, `platform_repo`, `git`); the core's `tests/plugins/test_registry.py` shows how to drive a plugin through `Plugins([...])` without installing it.
- A pull request to `actionplatform/plugins-index` with the `<slug>.json`; `verified: true` is set by the reviewer.
