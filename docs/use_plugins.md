# Plugins

A plugin — an *apx*, Action Platform extension; every package is named `apx-<slug>` — is a Python package installed next to the CLI. It can add MCP tools and CLI commands, ship cloud overlays and deploy targets, bring a release strategy or a changelog format, and replace any process of the core — git-flow rules, the releaser, the deployer, the installer, the scaffolder — with its own subclass. Everything runs in-process on the machine that installed it. The hosted platform installs nothing at runtime: its API and workers load only the plugins bundled in the image — `apx-aws-lambda`, `apx-dokploy`, `apx-jenkins` and `apx-sentry` today, see [On the hosted platform](#on-the-hosted-platform) — and the web app none.

```bash
action-platform plugin search aws-lambda
action-platform plugin install aws-lambda     # reads the index, pip-installs into the CLI's environment, enables
action-platform plugin list
action-platform plugin disable aws-lambda     # tools refuse, overlays and targets hide, replaced slots go back to the core
action-platform plugin enable aws-lambda
action-platform plugin remove aws-lambda      # pip uninstall; a running MCP server sees it on its next start
action-platform plugin install my-thing --package apx-my-thing   # straight from PyPI, no index
action-platform plugin index add https://raw.githubusercontent.com/me/my-index/main/plugins
```

State lives in `~/.action-platform/plugins.json` (`AP_HOME` moves it): which plugins are enabled, their version and package, the indexes to search. Installing is configuration — it is a CLI (and web) matter, never an MCP tool; the agent does not install code.

## What a plugin shows up as

| It brings | Where you see it |
|---|---|
| MCP tools | `action-platform mcp` lists them as `<slug>_<name>`, with input and output schemas like the core's; a disabled plugin's tool answers `plugin <slug> is disabled` |
| CLI commands | `action-platform <slug> …` |
| Cloud overlays | `list_matrix` / `action-platform cloud set <name>`; a plugin's cloud replaces the templates repository's of the same name, since the code that deploys it lives in the plugin |
| Deploy targets, CI runners | `[deploy] target = "<name>"` and `run_by = "<runner>"` in platform.toml find them; `action-platform deploy` says which package is missing otherwise. The core carries only the CIs that live in a code host (GitHub Actions, GitLab CI, Bitbucket Pipelines); a CI server of its own comes from its plugin (Jenkins from `apx-jenkins`), and the core's read-only `ci_runs`, `ci_run`, `ci_log`, `ci_queue` tools and `action-platform ci runs/run/log/queue` read it through the runner |
| Release strategy, changelog | `[release] strategy = "<name>"`, `[release] changelog = "<name>"` |
| Replaced core processes | declared by the plugin (`replaces`); `gitflow_rules`, `gitflow`, `releaser`, `deployer`, `installer`, `scaffolder` |
| Access on its service (`Plugin.access`) | the platform's `access_*` tools, `action-platform access …` and `/api/v1/access/*` cover the service once the plugin is bundled in the API image and its options are filled in — see [service access](concept_service_access.md); `plugin list` shows `access` |
| Lifecycle hooks | run after a real release, deploy or pull request — never on dry runs |

The git hooks the CLI installs run the core (`python -m action_platform hook <name>`), so a plugin that changed the git-flow rules is obeyed at commit time too. CI on the server keeps the shell rules: the repository's minimum, whatever a developer installed locally.

## On the hosted platform

The API image bundles the plugins the platform runs: `apx-aws-lambda`, `apx-dokploy`, `apx-jenkins` and `apx-sentry` are dependencies of the API, discovered through their entry points like any other. Bundling — not a marketplace — is the deliberate choice for the hosted platform: an image is reviewed and versioned as a whole, API and worker always run the same plugin code, and nothing installs or restarts at runtime. Adding a plugin to the platform is a dependency bump and a new image. `GET /api/v1/plugins` lists what the image carries (and what failed to load); a plugin's options are the only thing set at runtime, per organization. A bundled plugin that takes events (`routes`, `deliver`, see [contribute: plugins](contribute_plugins.md#the-class)) receives the organization's [approval events](concept_approvals.md#events-and-e-mail) on the worker, one queued delivery per destination its own options name. Events never use the platform's connection: an organization without options of its own for the plugin receives none, whatever `AP_PLATFORM_CONNECTIONS` grants.

GitHub access — organization members, teams, repository permissions, and the read-only branch protection and repository settings checks — is part of the platform, not a plugin: it runs on the organization's GitHub connection ([service access](concept_service_access.md)). The slug `github` is reserved for it: an `apx-github` still installed next to the core is not loaded, and `GET /api/v1/plugins` lists it with the reason; uninstall it.

A self-hosted platform that needs a plugin the official image does not carry builds its own `api` image on top of it — in the compose, for example:

```yaml
  api:
    image: my-ap-api:0.41.0-plugins
    pull_policy: build
    build:
      dockerfile_inline: |
        FROM actionplatformio/action-platform-api:0.41.0
        USER root
        RUN pip install --no-cache-dir apx-example==0.3.0
        USER app
```

Write the base tag literally in `FROM` and keep it equal to the `worker` and `migrate` images. A plugin's `secret` options are sealed only by an API that carries the plugin, so build the image before filling them in.

## Options

A plugin keeps what it needs to remember in its own options store, WordPress-style: `surface.options.get("channel")`, `set`, `delete`, `all` — a JSON file per plugin on a machine (`~/.action-platform/plugins/<slug>.json`; `AP_HOME` moves it), the `plugin_option` table on the hosted platform, one set per organization: `GET/PUT /api/v1/plugins/{slug}/options` reads and replaces the caller's organization's values (`org.manage`; `Remote.plugin_options` and `Remote.set_plugin_options` from the CLI side; a slug the image does not run is refused). Rows with an empty organization are the platform's own.

A plugin's options are one connection: an organization reads one owner's set whole, never a mix of two. An organization that keeps any option of the plugin reads its own set and nothing of the platform's; one that keeps none reads the platform's set only when `AP_PLATFORM_CONNECTIONS` (on the API and the workers) names its slug or is `*`, and nothing otherwise. A deploy job carries that one set as `AP_<SLUG>_<KEY>`, and only for an app of the organization it runs for. A `url` option written under the target in `platform.toml` must point at the same endpoint (scheme, host, port and path) as the connection's, or the deploy, readiness check, diagnosis or tear-down is refused before the target runs; when the connection has no `url` to compare, it is refused while the connection holds a `secret` the target does not carry itself. A `url` or `secret` value the target would otherwise take from the API's or worker's own environment (`AP_<SLUG>_<KEY>`) is refused the same way unless the policy grants the organization the platform's connection.

## Index

The web app lists the plugins the platform runs under **Admin → Plugins**, and each kind's page under **Connect** (Cloud, CI, Observability…) shows the cards of its plugins — the settings a plugin declares behind **Configure**. The index stays a CLI matter (`action-platform plugin search`, `plugin index list`, `plugin index add`).

An index is a directory of `<slug>.json` files served over HTTPS — the official one is `actionplatform/plugins-index` on GitHub raw. Each file names the PyPI package, the latest version, the repository, `min_core`, a `verified` flag (someone read the code) and what the plugin `needs` (hosts it talks to, environment variables it reads — shown before you accept). Anyone can publish another index and add it with `plugin index add`.

## Trust

In-process means no sandbox: an installed plugin can do whatever the CLI's user can. The barriers are the index review (`verified`), the `needs` you read before installing, and the rule that the hosted platform runs only the plugins reviewed into its image. Write your own for anything company-specific; see [contribute: plugins](contribute_plugins.md).
