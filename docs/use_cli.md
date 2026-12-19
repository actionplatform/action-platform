# CLI

```bash
pipx install action-platform   # library + CLI + MCP server
```

### Windows

```powershell
uv tool install action-platform
pipx install action-platform
py -m pip install action-platform
```

Each includes the MCP server; `pip install "action-platform[mcp]"` keeps working. Run the CLI as a module:

```powershell
py -m action_platform --help
py -m action_platform init web python fastapi --name hello --ci github
py -m action_platform mcp
```

Windows Smart App Control, and some antivirus and AppLocker policies, block the unsigned launcher `action-platform.exe` that pip, uv and pipx generate. `py -m action_platform ...` involves no `.exe`, so it is not blocked. For the Claude plugin or any MCP config, use `py -m action_platform mcp`, or the full path to `python.exe` with `-m action_platform mcp`.

Git for Windows is required for git itself. `install` installs the git hooks; they run under the `sh` that ships with Git for Windows and call the same Python.

`action-platform --help` groups the commands by context, in this order: Session, Project, Git-flow, Release & deploy, Observe, Code host & CI, Organization, Extend. This page follows it.

## Session

```bash
action-platform login <url> [--scope read,write] [--name label] [--no-browser]   # device flow → bearer token; asks for everything your roles allow unless --scope narrows it
action-platform login <url> --token < token.txt               # no browser: keep a token created in the web app or by `action-platform-api tokens issue` (stdin or AP_TOKEN)
action-platform whoami                                      # server — account — scope — on Org / project / app
action-platform logout
```

The token from `login` lives in the OS keyring (Credential Manager, Keychain, Secret Service), one entry per profile; `~/.action-platform/credentials.json` keeps only the server and scope. Without a usable keyring (headless Linux) the token stays in that file, mode 600, and on Windows `login` warns that the file only has the permissions of your user folder; an older file with a token moves to the keyring on first use; `AP_SERVER` + `AP_TOKEN` override them.

### Profiles

One login per folder. `--profile <name>` (or `AP_PROFILE=<name>`) keeps credentials, `plugins.json` and plugin options in `~/.action-platform/<name>/`; without it nothing moves.

```bash
action-platform --profile abc login https://abc.example.com
action-platform --profile xpto login https://xpto.example.com
AP_PROFILE=abc action-platform whoami
```

```
~/.action-platform/
├── credentials.json     # no profile
├── plugins.json
├── plugins/
├── abc/
│   ├── credentials.json
│   ├── plugins.json
│   └── plugins/
└── xpto/
```

Names start with a letter or digit and take letters, digits, `-` and `_`; `plugins`, `workspaces` and `hooks` are taken. Set `AP_PROFILE` in the MCP server's environment to give an agent session one profile.

## Project

```bash
action-platform init                              # interactive: type → stack → template → name → ci
action-platform init web go gin --ci gitlab       # direct
action-platform init web python --cloud docker    # project + deploy overlay
action-platform init ... --no-push                # keep it local
action-platform init library python poetry -n x --owner acme --host github --push
                                                  # acme/x already on GitHub with no commits: adopted and filled by the first push; with commits: refused (use install)
action-platform init ... --owner acme --author "Acme Inc" --license mit --host gitlab --public
action-platform init --list                       # the templates matrix
action-platform init --source URL[@ref] ...       # templates from another repository (also cloud set, service add)
action-platform install [--type web] [--language python|none] [--ci github|gitlab|jenkins|bitbucket|none] [--version X.Y.Z] [--dry-run]
                                                  # existing repo: platform.toml, LAST_VERSION (newest release tag, else the manifest version, else the newest CHANGELOG entry, else 0.0.0),
                                                  # AGENTS.md, .code_quality/, CI files (none with --ci none), hooks — never overwrites; --dry-run plans only
action-platform cloud set aws/lambda              # add or switch the deploy target
action-platform services add postgres --provider aws-rds
action-platform apps list [--organization id|slug] [--ci] [--archived exclude|include|only] [--json]   # on the hosted platform: the apps you reach, id, name and project; --ci adds each app's CI kind from the same request (`-` when it has none); archived apps are left out unless --archived says otherwise
action-platform apps get [id]                     # on the hosted platform: platform.toml, branch, latest tag and whether the clone is clean; the id defaults to this checkout's app
action-platform apps move <app> <project> [--dry-run]   # on the hosted platform: move the app into another project of its organization, keeping its id, scopes, deployments, releases, readiness, jobs, scans, CI link, code host and protection; needs project.manage on both
action-platform apps sync [id] [--reset]           # on the hosted platform: pull the clone up to date; --reset drops the pending edits and reads platform.toml again from the repository
action-platform apps archive <id> [--reactivate]   # on the hosted platform: archive the app, or bring it back; its history stays
action-platform apps remove <id> [--yes]           # on the hosted platform: remove the app and drop the platform's clone; a dry run without --yes, the repository on the code host stays
action-platform projects archive <project> [--reactivate]   # on the hosted platform: archive the project with every app in it, or bring it back
action-platform context list [--app id|name | --project id|slug] [--tag t] [--json]   # on the hosted platform: the Markdown notes kept on the app (default: this checkout's) or the project, last changed first
action-platform context search <text> [--app | --project] [--tag t] [--json]          # the notes whose title or body contains the text, any case
action-platform context get <entry> [--app | --project] [--json]                      # one note with its Markdown body
action-platform context create --title T [--body md | --file note.md] [--tag t ...] [--app | --project]   # needs app.configure (developer or higher); a body is at most 8 KB
action-platform context update <entry> [--title T] [--body md | --file note.md] [--tag t ...]           # what is not given stays; --tag replaces every tag
action-platform context proposals [--app] [--json]                               # entries agent sessions proposed; none is in the context until saved
action-platform context save <entry> [--title T] [--body md | --file note.md] [--tag t ...] [--app]   # save a proposal into the context, with edits; needs app.configure
action-platform context discard <entry> [--app]                                  # drop a proposal
action-platform context delete <entry> [--yes] [--app | --project]                    # a dry run without --yes; needs the maintainer role or higher
action-platform agent-sessions list [--app id|name] [--status open|closed|running|waiting|done|cancelled|failed] [--actor me|id] [--limit n] [--json]   # the app's agent sessions, newest first
action-platform agent-sessions get <session> [--app] [--json]                                # one session, with its summary once closed
action-platform agent-sessions create --provider claude-code --title T [--model m] [--issue n] [--branch b] [--app]   # opens a running session as you; needs app.flow
action-platform agent-sessions update <session> [--status running|waiting] [--title T] [--issue n] [--branch b] [--app]
action-platform agent-sessions close <session> [--status done|cancelled|failed] [--summary md | --file s.md] [--app]   # only its person or a maintainer
action-platform agent-sessions events <session> [--app] [--json]                            # the session's timeline, oldest first
action-platform agent-sessions record <session> --kind ci_run|test_result|note|milestone|review|decision|blocker --title T [--status s] [--detail md] [--url u] [--app]
action-platform agent-sessions hook start [--app]   # for the agent's SessionStart hook: opens a claude-code session from the branch; silent, exits 0 on any failure
action-platform agent-sessions hook stop [--status done|cancelled|failed]   # for the SessionEnd hook: closes it
action-platform agent-sessions hook install|uninstall|status   # add or remove the two hooks in Claude Code's user settings.json; install also undoes an earlier opt-out, uninstall also stops the automatic install, as does AP_NO_AGENT_HOOKS=1; status shows settings path, installed, plugin and opted out
action-platform agent-sessions visibility [--set project|maintainers|owner] [--app] [--json]   # who sees the project's agent sessions; --set needs project.manage
action-platform events follow [--after id] [--kind session|pull_request|ci_run|deployment|approval] [--organization o] [--json]   # the organization's event stream as it arrives, reconnecting from the last id
action-platform events poll [--after id] [--wait s] [--kind k] [--organization o] [--json]   # one bounded read; prints the next --after
```

The CLI adds the `SessionStart` and `SessionEnd` hooks to Claude Code's user `settings.json` by itself, once per CLI version, for a logged-in user whose `~/.claude` (or `CLAUDE_CONFIG_DIR`) exists and who has not installed the Claude plugin (which brings the hooks); it says so on stderr and keeps the previous file as `settings.json.ap-backup`. `AP_NO_AGENT_HOOKS=1` or `agent-sessions hook uninstall` turns this off; `hook install` turns it on again. The hook commands never fail the agent: they exit `0` on any error.

`init` renders a cookiecutter from the matrix, applies the cloud overlay, then by default creates the remote repository through `[source_host]` and pushes the first commit.

Whose project it is comes from you, never from the templates:

| Option | Default |
|---|---|
| `--owner` | the account the host's credentials belong to (`ACTION_PLATFORM_GITHUB_TOKEN`/`GH_TOKEN`, else `gh`; `ACTION_PLATFORM_GITLAB_TOKEN`; `ACTION_PLATFORM_BITBUCKET_USERNAME`), else asked; without a terminal `init` stops and asks for `--owner` or `--no-push` |
| `--author` | `git config user.name`; it goes into the manifest's authors and the LICENSE copyright |
| `--license mit\|apache-2.0\|none` | asked; `none` without a terminal — no `LICENSE` file |
| `--host github\|gitlab\|bitbucket` | `gitlab` or `bitbucket` when `--ci` names it, else `github` |
| `--public` / `--private` | private |

The owner names `[source_host] repo` and, in the templates, the repository URLs, Go module path, npm scope, Composer vendor and Java/Kotlin package (`com.<owner>.<name>`). With no owner (`--no-push`), `platform.toml` has no `[source_host]` and those use `example` until you set one.

### Overlays and services

```bash
action-platform cloud list [-p path]                       # cloud overlays, or only those that fit the project
action-platform cloud set <name> [-p path] [--update] [--source url@ref]   # apply an overlay and set [deploy] target
action-platform services list                               # services and their providers
action-platform services add <name> [--provider p] [-p path] [--update] [--source url@ref]
action-platform services add secrets                        # only records secrets = "platform" under [services]
```

### Secrets

An app's secrets are a service of the app: `services secrets`. On the platform the CLI is logged in to; `--app` names the app (default: this repository's project name). A secret is named by its name or its id. Values are prompted for, hidden, or read with `--stdin` or `--file`, and never shown back: only an application reads them, with a runtime token. See [Secrets](concept_secrets.md).

```bash
action-platform services secrets list [--app a]                                     # secrets and the state of each scope
action-platform services secrets get <name|id>                                      # one secret: version, who, each scope; never the value
action-platform services secrets create <NAME> --scope dev --scope prod [--stdin|--file f]  # a new secret; refused when the name exists (secrets.write)
action-platform services secrets update <name|id> [--stdin|--file f]                # a new version on the same scopes
action-platform services secrets update <name|id> --scope prod [--yes]             # replace the scopes; one left out loses its value, dry run unless --yes
action-platform services secrets retry <name|id> <scope> [--value]                  # write a failed scope again
action-platform services secrets delete <name|id> [--yes]                           # dry run unless --yes
action-platform services secrets log [--limit n]                                    # the access log
```

`secrets list`, `secrets set` (create when the name is new, update when it exists), `secrets retry`, `secrets delete` and `secrets log` still run, print their new name and go away in a later minor release, as do `secrets tokens`, `secrets issue`, `secrets revoke` and `secrets cap`. The organization's connections and runtime token policy stay under `secrets`; an app's runtime tokens are under `services secrets tokens`:

```bash
action-platform secrets connections                                      # the organization's connections (org.manage)
action-platform secrets policy get                                       # the organization's maximum runtime token lifetime (org.manage)
action-platform secrets policy update <days>|--unlimited [--yes]         # cap runtime token lifetime, or lift the cap; dry run unless --yes
action-platform services secrets tokens list [--app a]                   # runtime tokens, never the token itself
action-platform services secrets tokens create <scope> [--name n] [--expires-in-days d] [--allow cidr]... # a read-only runtime token, printed once (secrets.token)
action-platform services secrets tokens delete <id> [--yes]              # revoke a runtime token; dry run unless --yes
```

### Plugin options

```bash
action-platform plugins options update <plugin> KEY=VALUE... [--organization o] [--yes]   # plain options of a plugin (org.manage); a secret option is refused, enter it on the web; dry run unless --yes
```

## Live

Action Studio never holds a platform token. It writes a batch file and hands it to the CLI, which sends it with the credentials of the chosen profile.

```bash
action-platform live push --file batch.json [--profile name] [--json]   # send a batch to Live; prints "accepted 38, duplicates 2, rejected 1", or with --json the platform's answer
action-platform live status [--profile name] [--json]                    # whether the token may publish, and one line per project with sharing on or off
```

`batch.json` has the shape of the body of `POST /api/v1/live/events` ([API](use_api.md#live-visibility)): `{"machine": {"id", "name", "os", "studio_version"}, "events": [{"seq", "type", "at", "app", "data"}]}`, at most 500 events and 256 KB. The file is read once and never deleted: Studio owns its lifecycle. `--profile` picks the credentials in `~/.action-platform/<profile>` for this call, as the global `--profile` does.

| Exit | `live push` | `live status` |
|---|---|---|
| `0` | The platform answered `200`. Events it rejected (`project_not_found`, `sharing_off`, `no_permission`, `invalid`) are in the answer, not in the exit code | The token can publish |
| `1` | Any other failure: not logged in, platform unreachable, another HTTP error | Same |
| `2` | Bad file: missing, not JSON, or not `{"machine": {...}, "events": [...]}` | |
| `3` | The token has no `write` scope (`403`) | The token cannot publish |
| `4` | The batch is too large: a file over 256 KB or more than 500 events (refused before sending), or `413` | |
| `5` | Rate limited (`429`); the seconds to wait are printed, and `retry_after` is in the `--json` answer | |

On an error neither command prints the token or the file's contents; with `--json` the error is `{"error", "exit_code"}` on stdout.

## Git-flow

```bash
action-platform branches issue "title" [--body] [--label]  # on the hosted platform: open an issue on the app's GitHub or GitLab repository; prints its number
action-platform branches start feature 42 login           # develop (or main) → pull → feature/42-login → push
action-platform branches start hotfix PROJ-7              # from main/master
action-platform branches start release 1.4.0             # the platform creates release/1.4.0 on the code host as its GitHub App, then this checkout tracks it; not logged in: refused, or --no-push for a local-only branch
action-platform branches start feature 42 login --from origin/develop   # create it from <base> or origin/<base>, without checking the base out
action-platform branches start feature 42 login --worktree ../wt-42     # create it in a new git worktree; the current checkout stays as it is
action-platform branches start feature 42 login --in-worktree         # the same at .worktrees/feature-42 of this checkout; refused when git does not ignore .worktrees/
action-platform branches prune [--app id|name | --all] [--include-closed] [--older-than days] [--yes]  # delete the branches a merged pull request left behind (tip is the pull request head, or only platform bump commits; never the default, protected or open-pull-request branches); a dry run unless --yes, --all covers the organization (app.flow)
action-platform gitflow [audit] [--install-hooks] [--fix]  # audit current branch + commits; with a develop branch, also what develop lacks of main/master; lists installed git hooks that would fail, --fix reinstalls them
action-platform gitflow rules                     # the rules every project follows: branch kinds, bases, merge targets, protected branches, commit format (JSON)
action-platform pull-requests open [--draft] [--dry-run]          # pull request: target from the rules, body from the commits
action-platform pull-requests open [--body text]                  # again on a branch with an open pull request: pushes the new commits (never forced), reports it; --body replaces its description
action-platform branches push [files…] -m "fix(deps): relock" [--pr] [--body text]  # commit the named files, audit, push; through the platform when logged in (a `push` job), --local with this machine's git credentials
action-platform pull-requests merge 42 [--app id|name] [--merge|--yes] # on the hosted platform: the gates and the method; --merge merges; --yes checks and merges in one call when every gate passes
```

`push`, `issue` and `merge` take `--session <id>` (or `AP_SESSION_ID`): the call joins that [agent session](concept_agent_sessions.md)'s timeline. Without it the call joins your newest open session on the app. Claude Code's hooks open and close that session; with another client, run `action-platform agent-sessions create` at the start and `agent-sessions close` at the end.

See [git-flow](concept_git_flow.md).

## Release & deploy

```bash
action-platform releases create [patch|minor|major|X.Y.Z] [--yes] [--rc|--stable] [--component web]   # a dry run unless --yes
action-platform releases [list] [--app id|name]        # on the hosted platform: the app's releases, newest first
action-platform releases get <version> [--app id|name]   # on the hosted platform: one release as JSON; 1.4.0 means v1.4.0
action-platform releases notes <tag> [--yes] [--app id|name]   # on the hosted platform: AI release notes; a dry run unless --yes, which writes them on the host's release
action-platform releases readiness [--version X.Y.Z] [--target name] [--stage|--scope name] [--app id|name]
action-platform deployments create [--version X.Y.Z] [--target name] [--stage|--scope name] [--yes] [--reason text] [--skip-gate name] [--app id|name]   # a dry run unless --yes; a dispatched Jenkins target needs the app's connected server: deploy it from the platform
action-platform deployments rollback [X.Y.Z] [--target name] [--stage|--scope name] [--yes] [--reason text] [--app id|name]
action-platform deployments destroy [--target name] [--stage|--scope name] [--yes] [--app id|name]
```

`release` and `readiness` still work as hidden, deprecated names of `releases create` and `releases readiness`, and `deploy`, `rollback` and `destroy` of `deployments create`, `deployments rollback` and `deployments destroy`: they behave as they always did (`release` cuts the release and `deploy` ships unless `--dry-run`) and print a notice on stderr. The text below uses the old names for what they share with the new ones.

`releases list`, `get` and `notes` read the platform: they need `action-platform login`, and `--app` (an app id or name, default this repository's project name) picks the app. There is no local list of releases. `notes` asks the organization's AI provider for the notes and prints them; only with `--yes` does it write them as the body of the tag's release on the code host (it needs `app.release`, and the organization must have AI turned on). A notes run that is still going when the command stops waiting prints that it is still being written; run it again later. Bare `releases` is `releases list`.

Every command that does nothing without `--yes` (`releases create` and `notes`, `deployments create` and `rollback`, `scopes create`, `update` and `delete`, `pipelines run`, `cancel` and `retry`, `app remove`, `context remove`) also takes `--dry-run`, which says out loud what the default already is; given with `--yes` it refuses and runs nothing.

`release` (and `releases create`, which stops after the plan unless `--yes`) plans first (refuses a dirty tree, an existing version or tag), then bumps `LAST_VERSION`, prepends `CHANGELOG.md`, syncs `pyproject.toml` / `package.json` / `Cargo.toml` / `composer.json` / `pom.xml`, `__version__` and version constants, commits `chore(release): X.Y.Z`, tags, pushes, publishes the release on the source host and triggers CI runners. A push the remote refuses undoes the commit and the tag. Off `main`/`master` the version is `X.Y.Z-rc.N`. `--component <name>` releases one [component](concept_releases.md). Off `main`/`master` (except `support/*`) it first fetches the stable branch from origin and refuses when the branch lacks any of its changes, listing the missing commits — see [Keeping develop in sync](concept_git_flow.md#keeping-develop-in-sync).

`--scope` defaults to `prod` on `main`/`master` and `dev` on any other branch; `--stage` is the same option. The scope must be one of the `[[scopes]]` in `platform.toml`.

`releases readiness` (and the old `readiness`; `deployments readiness` is the same command) says whether a release can reach a scope without building or changing anything: the static checks (stage, tag shape, manifests at the tag's version, lockfiles) and what the `[deploy]` targets can verify (credentials, permissions, the destination's state); one line per check with its fix, a verdict per scope, exit `1` when something blocks. The same checks the hosted platform runs after every release — see [deployments › readiness](concept_deployments.md#readiness).

`deployments create` (and the old `deploy`) ships a release, never a working tree: `--version X.Y.Z` names the tag `vX.Y.Z` (or pass the tag itself); without it, HEAD must sit on a release tag, otherwise the command refuses. The tag is checked out for the duration and the branch put back afterwards. It runs the `[deploy]` target's `preflight`, then `create` / `deploy` / `switch_traffic`; `deployments create` stops after preflight unless `--yes`; the old `deploy` ships unless `--dry-run`, which stops after preflight.

### On a linked project

A project is **linked** when the CLI is logged in (`action-platform login`, or `AP_SERVER` + `AP_TOKEN`) and the checkout's git remote is an app on that platform. On a linked project `deploy`, `rollback`, `release` and `destroy` run on the platform, dry runs included, and nothing of them runs on this machine, so its permissions, [freezes](concept_freezes.md) and [approval policies](concept_approvals.md) apply:

| The platform answers | The command |
|---|---|
| the deploy or release ran | prints each target's result (`<target> ok <version> <url>`), or the release's steps and next version; a deploy or rollback still running after fifteen minutes prints `action-platform deployments logs --follow` (with `--app <name>` when one was given) |
| `409`, code `frozen` | refuses with the freeze's reason and exits `1` |
| a hotfix release deployed during a freeze with `--reason` | prints `waiting for approval: <id>`: the request is open, nothing ships before it is approved |
| an approval policy holds it (`202` with `approval`) | prints `waiting for approval: <id>` |
| it cannot be reached, or fails (`5xx`) | refuses, naming the server, and exits `1`; there is no flag to run it locally instead |

`--reason` is what the approvers read; a hotfix release deployed during a freeze needs one. `deployments rollback` deploys the earlier release on the platform, and on a linked project or with `--app` it is a dry run unless `--yes` (the old `rollback` rolls back at once); without a platform there is no dry run, so it refuses unless `--yes` and then rolls back here. Without a version it needs `--target` and `--scope` and takes the release the target ran there before the current one. `release` is cut from the checkout's current branch; the platform decides rc or stable from that branch, so `--rc` and `--stable` are refused. While logged in, a platform that cannot be reached refuses even before it is known whether the checkout is an app there.

Since 0.68.0, `destroy` follows the same rule. On a linked project it asks the platform to tear down what the scope runs (`POST /api/v1/projects/{id}/apps/{id}/scopes/{name}/destroy`, platform 0.83.0 or later), every target serving it or the one `--target` names, as a job on the worker recorded with who asked; the scope itself stays. It needs `--scope` (there is no default there), `project.manage` and `app.release` on the project (owner, admin or maintainer, as **Delete stacks** in the web) and a token with the `release` and `admin` scopes; a scope a [freeze](concept_freezes.md) holds refuses it (code `frozen`), and no [approval policy](concept_approvals.md) action holds it. Whether the checkout is linked is decided before the confirmation is asked, so a refusal never follows a `yes`. The same table applies: it prints `<scope> torn down on <server>` when the job ended, or how to follow it.

Since 0.67.0, the remote also counts when the token does not reach the app: when no app in the token's reach matches, the CLI asks the platform whether the remote (`owner/name`) is an app in any organization the logged-in user belongs to (`GET /api/v1/repositories/known`, which answers only `known: true|false`). If it is, `deploy`, `rollback`, `release` and (since 0.68.0) `destroy` refuse and exit `1`, naming the server and telling you to log in with a token that reaches the app; nothing runs here. A platform that cannot answer (unreachable, `5xx`, or older than 0.67.0 and answering `404`) refuses the same way.

| Logged in | The checkout's remote | The command |
|---|---|---|
| no | anything | runs here |
| yes | an app the token reaches | runs on the platform (linked) |
| yes | an app of one of your organizations the token does not reach (a token limited to another project, app or organization) | refuses; nothing runs here |
| yes | no app in any organization you belong to (an app of an organization you are not in counts as none) | runs here |

Not logged in, or logged in to a platform where the checkout's remote is no app of your organizations, the commands run here as described above: an unlinked project has no platform rules.

`--app <id or name>` on `deploy`, `releases readiness`, `rollback`, `destroy` and `diagnose` names the app on the platform the CLI is logged in to and runs the command there for it, from any directory, as on a linked checkout; without a login, or with a name no app has, it refuses. An id wins over a name; a name several apps share refuses and lists their ids and projects. With `--app`, `readiness` prints the readiness the platform recorded for the release named by `--version` (required), per scope or for `--scope`, the verdict that gates the platform's deploys; without it, `readiness` runs the checks here as before. On a linked checkout or with `--app`, `diagnose` prints the platform's diagnosis. A command that runs here cannot use the CI servers connected to the app on the platform: a target run by one (a Jenkins job) refuses with `<target> is run by jenkins, but no jenkins server is connected to the app`, followed by the directory that has no platform app in context and `pass the app with --app <id or name>`.

## Observe

```bash
action-platform deployments [list] [--app id|name] [--sync] [--limit n] [--stage scope] [--target name]   # on the hosted platform: every target with the newest deployment of each scope and the release live there, then the latest --limit deployments (10); --sync asks the observed pipelines first
action-platform deployments get [id] [--app id|name]      # on the hosted platform: one deployment as JSON; default the app's latest
action-platform deployments status [id] [--app id|name]   # queued, running, succeeded, failed or canceled (a status with no clear equivalent, such as unverified, is printed as the platform names it)
action-platform deployments logs [id] [--follow] [--app id|name]   # what the platform wrote while it ran the deployment, live with -f; a deployment made outside the platform has no log
action-platform deployments wait [id] [--timeout seconds] [--app id|name]   # waits until the deployment finishes; exit 1 when it failed or was canceled, or still runs after --timeout (default 900)
action-platform deployments create | rollback | destroy | readiness   # see Release & deploy
action-platform deployments record <target> <version> [--stage|--scope s] [--url u] [--failed] [--app id|name]   # on the hosted platform: write down a delivery made outside it
action-platform deployments migrate <target> --scope s [--migrate] [--app id|name]   # on the hosted platform, aws/lambda and aws/amplify targets: move a scope's AWS resources to the app's own prefix without the project; a plan unless --migrate, which deploys under the new name, checks it and only then deletes the old resources
action-platform diagnose [--target name] [--stage|--scope name] [--app id|name]
action-platform scopes [list] [--app id|name]            # the repository's [[scopes]]: name, kind, criticality; none means it does not deploy; with --app, the platform's scopes of that app
action-platform scopes get <name> [--app id|name]         # one scope as JSON, from platform.toml or, with --app, the platform
action-platform scopes create <name> [--kind k] [--criticality c] [--yes] [--app id|name]   # on the hosted platform: a dry run that shows the scope; --yes creates it (project.manage)
action-platform scopes update <name> [--kind k] [--criticality c] [--yes] [--app id|name]   # on the hosted platform: a dry run that shows what changes; --yes applies it; the name cannot change
action-platform scopes delete <name> [--yes] [--app id|name]   # on the hosted platform: a dry run; --yes deletes it, refused while a deploy to it runs (project.manage)
action-platform metrics delivery [--section overview|delivery|risk] [--since 7d|30d|90d] [--project id|slug] [--page n] [--organization id|slug]   # on the hosted platform: the delivery metrics (without --project and --organization, the only organization your projects belong to; a token spanning several needs --organization) (DORA, lead time, release cadence, CI health) over the projects you see, JSON; --section overview or risk reads the other tabs; any other --since is refused with the allowed list
action-platform logs query --scope prod [--app id|name] [--since 60] [--limit 100] [--filter text]   # on the hosted platform: the app's log lines in the scope, oldest first; --since is minutes (at most 1440), --limit items per target (at most 500)
action-platform logs tail --scope prod [--app id|name] [--filter text] [--seconds 600]   # the last 15 minutes, then new lines every 5 seconds; stops after --seconds (at most 600) or Ctrl-C
action-platform traces list --scope prod [--app id|name] [--since 60] [--limit 100] [--filter text]   # the app's request traces: when, name, duration, status
action-platform alerts list --scope prod [--app id|name] [--limit 100]   # the app's alerts: name, state, since when, why
action-platform metrics query cpu|memory|requests|errors|latency --scope prod [--app id|name] [--since 1h]   # the app's metric in the scope, one series per target, JSON; --since is 90, 90m, 24h or 1d (at most a day)
```

`logs`, `traces` and `alerts` are read by the platform from what the app's deploy target resolves for the scope; nothing about where they come from is configured or shown. An app with nothing to read them answers `no observability source for this app` and exits non-zero. The platform caps every read at a day back and 500 items per target.

`insights [overview|delivery|risk] [--period 7|30|90]` still works as a hidden, deprecated name of `metrics delivery`, with its old arguments and a notice on stderr.

Bare `deployments` is `deployments list`, which marks `(stale)` a deployment still queued or running past its target's `stale_after` minutes (60 by default); bare `scopes` is `scopes list`. `scopes create`, `update` and `delete` change the platform's scopes only: they need `action-platform login`, never edit `platform.toml` (edit `[[scopes]]` there yourself), and `--app` defaults to this repository's project name; a change the approval policy holds prints its message and happens once approved. `get`, `status`, `logs` and `wait` take a deployment id from `deployments list` and default to the app's latest deployment; `--app` defaults to this repository's project name. They never print a job id.

Commands follow `action-platform <resource> <verb>` (`releases`, `deployments`, `pipelines`, `scopes`, `logs`, `metrics`, `traces`, `alerts`). A renamed resource command keeps its old name as a hidden, deprecated alias.


## Code host & CI

### Pipelines

```bash
action-platform pipelines [list] [--app id|name]              # on the hosted platform: the app's pipelines (workflows, jobs) as its CI knows them
action-platform pipelines runs [--status failed] [--pipeline name] [--limit 20] [--app id|name]   # the latest runs, newest first
action-platform pipelines get [number] [--pipeline name] [--app id|name]   # one run: status, stages, parameters, why it waits; the latest when no number
action-platform pipelines run <ref> [--yes] [--app id|name]   # on the hosted platform: start the app's pipeline on a branch or tag; a dry run unless --yes
action-platform pipelines cancel <number> [--pipeline name] [--yes] [--app id|name]   # on the hosted platform: ask the CI to stop a run (GitHub Actions, GitLab CI); a dry run unless --yes
action-platform pipelines retry <number> [--pipeline name] [--yes] [--app id|name]    # on the hosted platform: run it again (GitHub Actions, GitLab CI); a dry run unless --yes
action-platform pipelines logs [number] [--pipeline name] [--node id] [--start n] [--tail] [--limit bytes] [--follow] [--app id|name]   # a run's log, secrets masked; the latest failed run's when no number on the platform
action-platform pipelines checks [--ref branch|sha|pr-number] [--app id|name]   # on the hosted platform: the checks of a ref, with the run and pipeline of each, the wait of a queued or running check and a `problems` list of what is not green
action-platform pipelines queue [--app id|name]               # what waits in the CI server's queue and why; with the platform also its executors
```

The CI server (GitHub Actions, GitLab CI, Jenkins) is the one the platform resolves from the app: there is no `--kind` or provider to choose. The verbs mean: `runs` lists runs, `get` reads one run, `run` starts the pipeline, `logs` reads a run's log (`--follow` tails it until the run ends) and `queue` reads the queue. `--app` defaults to this repository's project name. `--status` takes `failed` or `succeeded` (the CI's own words, such as `failure`, also work) and `run` starts whatever the pipeline does, tests or a deploy, so it is a dry run until `--yes`.

When the CLI is not logged in, `runs`, `get`, `logs` and `queue` read the CI server a plugin brings (Jenkins) on this machine instead, with `--pipeline` naming the pipeline and `logs` and `get` the run number. The server is the only one installed, or the only one with settings (`AP_<KIND>_URL`); with several installed and none set, the command names the variables it lacks. `list`, `run` and `checks` need the platform. `pipelines cancel` and `pipelines retry` need the platform too, and act only on a CI that supports them (GitHub Actions, GitLab CI).

`ci` still works as a hidden, deprecated name of `pipelines` for one more minor release, with every old subcommand and flag (`ci runs`, `ci run`, `ci log`, `ci queue`, `ci pipelines`, `ci checks`, `ci run-log`, and `--kind` and `--app`) and a notice on stderr. `ci checks` is now `pipelines checks`.

On GitHub Actions a run's log is its failed jobs (every job when none failed); `--node` takes a job id from the run's stages or from `pipelines checks`.


### Code host

```bash
action-platform host protection status <app-id> [--refresh]   # what the app's code host enforces of git-flow, rule by rule
action-platform host protection apply <app-id> [--enforce|--no-enforce]   # apply the rules now; --enforce keeps them (reapplied on drift)
action-platform host protection default [--enforce|--no-enforce] [--organization o]   # read the organization's default, or set it (org.manage); on queues the sweep that applies the rules; also `protection default`
action-platform host settings branch-protection | repo-settings [--repo <name>] [--organization o] [--host kind]   # read-only checks of the organization's repositories on its code host, on the logged-in platform
action-platform host settings set [--delete-branch-on-merge|--keep-branch-on-merge] [--allow-auto-merge|--no-auto-merge] [--repo <name>] [--apply]   # the repository settings git-flow expects; a dry run unless --apply
action-platform host settings default | set-default [--delete-branch-on-merge|--keep-branch-on-merge] [--allow-auto-merge|--no-auto-merge] [--organization o]   # read the organization's default for those settings, or set it
```

## Organization

```bash
action-platform access audit | who | grant | revoke | offboard | sync   # service access on the logged-in platform; dry runs unless --apply
```

## Extend

```bash
action-platform plugin list | search <name> | install <name> [--package spec] [-y] | remove | enable | disable <name>
action-platform plugin install aws-lambda         # deploy target + overlay for aws/lambda (see use_plugins.md)
action-platform plugin index list | add <url>              # the indexes search and install read
action-platform mcp [--http] [--remote]                     # MCP server (local tools, or the hosted platform's)
action-platform feedback <bug|friction|idea> "<title>" --what-happened "..."  # report about the platform itself, filed from this machine
```

### Hub

The skills, plugins and assets your organization publishes, each visible at the organization, one project or one app.

```bash
action-platform hub lint <path> [-t target]... [--minimum 70]            # local, the rules the platform applies on upload; prints score, band and findings; exit 1 when it would be rejected
action-platform hub publish <path> [-t target]... [--version v] [--changelog text] [--project id [--app id]] [--yes]
action-platform hub search [-q text] [--kind skill|plugin|asset] [--scope organization|project|app] [-t target]
action-platform hub info <item>                                            # the item and every version: score, size, sha256, yanked
action-platform hub install <item> [--version v] [-t target] [--scope user|project] [--path dir] [--force] [--yes]
action-platform hub export <item> -t <target> [--version v] [--out dir|file.zip] [--force]
action-platform hub yank <item> <version> [--yes]
```

`<item>` is an id or a slug. `<path>` is the package folder with `SKILL.md`, `plugin.json` or `asset.json` at its root; the kind is the manifest found. `publish`, `install` and `yank` are dry runs until `--yes`, like the rest of the CLI (`--dry-run` says so out loud; with `--yes` they are opposites). The dry run of `publish` lints locally and, when the CLI is logged in, checks the item and its newest version on the platform; it sends nothing. `publish` packs the folder into a zip (a symlink is refused, `.git` and `__pycache__` are left out), sends it with its sha256 and creates the item on the first version; the version comes from the manifest or `--version` and must be above the last. A skill's `--target` repeats a check per target and defaults to the targets `SKILL.md` declares; the overall score is the lowest.

`install` asks the platform for the plan, prints it, and with `--yes` downloads the archive, refuses it unless its sha256 is the planned one, and places it: a skill in its target's folder (`claude`: `~/.claude/skills/<slug>` for `--scope user`, `.claude/skills/<slug>` for `--scope project`; `codex`: `.agents/skills/<slug>`), written through a staging folder and refused over an existing one without `--force`; a plugin through `pip install <pypi>==<version>` into the CLI's environment; an asset into `--path`, which it requires. It then records the install on the platform. The target is `claude` for a skill and `local` for a plugin or an asset.

`export` renders a skill with the target's adapter and writes the result to `--out` (a folder, or a `.zip` file; default `./<slug>-<target>`) without installing or recording anything. It is the way out for a target whose destination is a setting in a tool rather than a folder; until an adapter for such a target is registered, it writes the same rendered layout the folder targets install.

Installed plugins add their own command groups, for example `action-platform aws-lambda connect|stacks|functions` and `action-platform dokploy projects|applications|deployments`. See [plugins](use_plugins.md).

### API server

```bash
action-platform-api serve [--reload] [--host] [--port] [--cors]   # JSON API for the web app (:7788, OpenAPI at /docs)
action-platform-api db status | migrate [--url …]            # the API's database: revision, migrate on demand
action-platform-api db backup [--out FILE|-] | restore FILE|- [--force]   # pg_dump / psql; restore refuses a database with tables unless --force
action-platform-api worker [--once] [--interval 2] [--name]  # run queued jobs against AP_DATABASE_URL
action-platform-api users list | create | reset-password | disable | enable   # accounts, from inside the API container
action-platform-api tokens issue EMAIL [--scope …] [--org …]  # a bearer token for automation on stdout
action-platform-api setup token                              # the token the first sign-up needs, until an account exists
```

## Internals

`admin` is hidden from `--help`: jobs and plugin connections are platform internals, and deployments and releases are followed through their own commands (`deployments logs`, `deployments status`). Commands that queue work on the platform still print `action-platform admin jobs logs <job-id> --follow` where no resource command follows it yet (`push`, `merge`, `deployments migrate-name`).

```bash
action-platform admin jobs status <job-id>                      # on the hosted platform: where a job stands, with its result or error (JSON)
action-platform admin jobs logs <job-id> [--follow]             # on the hosted platform: what the worker wrote for a job, live with -f
action-platform admin connection test <plugin> [--organization <org>]   # run a plugin connection's check, as Test on its Connect card; exits 1 unless connected
```

## Renamed commands

The old names still work for one release, hidden from the help; each runs the new command (`release`, `deploy` and `rollback` keep acting at once, where `releases create`, `deployments create` and, on the platform, `deployments rollback` need `--yes`) and prints `` `<old>` is now `<new>`; the old name goes away in the next minor release`` to stderr.

| Old | New |
|---|---|
| `release` | `releases create` |
| `readiness` | `releases readiness` |
| `deploy` | `deployments create` |
| `rollback` | `deployments rollback` |
| `destroy` | `deployments destroy` |
| `deploy-record` | `deployments record` |
| `jobs` | `admin jobs` |
| `connection` | `admin connection` |
| `github` | `host settings` |
| `protection` | `host protection` |

The old `logs <job-id>` alias is gone: `logs` is the resource that reads an app's log lines; a job's log is `admin jobs logs <job-id>`.

## Environment

| Variable | Used by |
|---|---|
| `ACTION_PLATFORM_GITHUB_TOKEN` / `GH_TOKEN` | GitHub; when neither is set, the `gh` CLI's login: commands `gh` has run through it, and the API calls it lacks (merging the release pull request, commits and tags) take its token from `gh auth token` |
| `ACTION_PLATFORM_GITLAB_TOKEN` / `GITLAB_TOKEN` | GitLab |
| `ACTION_PLATFORM_BITBUCKET_TOKEN`, `ACTION_PLATFORM_BITBUCKET_USERNAME` | Bitbucket |
| `ACTION_PLATFORM_TEMPLATES`, `ACTION_PLATFORM_TEMPLATES_REPO` | local checkout / repository of the templates matrix |
| `ACTION_PLATFORM_TEMPLATES_REF`, `ACTION_PLATFORM_TEMPLATES_INDEX`, `ACTION_PLATFORM_TEMPLATES_INDEX_TTL` | branch, raw `index.json` URL and its revalidation interval in seconds ([templates](concept_templates.md#other-repositories)) |
| `ACTION_PLATFORM_PLUGINS_INDEX` | the plugin index `plugin search` and `plugin install` read |
| `ACTION_PLATFORM_GIT_HOSTS` | hosts that may be cloned from ([self-hosting › environment](start_self_hosting.md#environment)) |
| `AP_HOME` (else `XDG_CONFIG_HOME`) | parent of the CLI's `action-platform/` config directory; without either it is `~/.action-platform` |
| `AP_WORKSPACES` | where older versions kept a clone per app; the worker empties it on start |
| `AP_PROFILE` | the CLI's credentials and plugin settings under `~/.action-platform/<profile>` (same as `--profile`) |
| `AP_SERVER`, `AP_TOKEN` | use this platform and token instead of the credentials file |
| `AP_GIT_AUTHOR_NAME`, `AP_GIT_AUTHOR_EMAIL` | identity for commits when the request carries none (default `Action Platform <cloud@actionplatform.io>`) |
| `AP_SCOPE` | the token's scope shown by `whoami` when `AP_SERVER` and `AP_TOKEN` are used (display only) |
| `AP_SESSION_ID` | the [agent session](concept_agent_sessions.md) `branches push`, `branches issue` and `pull-requests merge` join; same as `--session` |
| `AP_NO_AGENT_HOOKS` | `1` stops the CLI from adding the agent session hooks to Claude Code's settings |
| `AP_SENTRY_DSN` | error reporting, see [observability](concept_observability.md) |

## Tokens and scopes

`action-platform login <server> [--scope …] [--name label]` runs the device flow. Without `--scope` it asks for every scope and every organization; the browser page shows that selection already made, cut to what your roles allow, and you can narrow it before approving. `--scope read,write` narrows from the command line instead. In the browser you pick what the token may do — `read` (always), `write` (configuration, branches, pull requests, commits, sync), `release`, `admin` (projects, members, hosts, settings) — and where it may act — one organization or all of them, optionally one project, optionally one app inside it — and the CLI swaps the approved session for a bearer JWT with that scope and reach, valid 90 days, kept in `~/.action-platform/credentials.json`. Scope narrows your role; it never widens it, and the browser only offers what your role can grant. `action-platform whoami` prints server, account, organization role, the teams with the role in each, scope and reach; tokens are listed and revoked under **Team → Sessions** (the key icon *Connected apps* next to your name in the web app), together with the programs that used them. `AP_SERVER` / `AP_TOKEN` (and `AP_SCOPE` for display) override the file.

Without a browser, `action-platform login <server> --token` keeps a token made elsewhere: **New token** under Team → Sessions in the web app (name, scope and reach picked there, shown once), or `action-platform-api tokens issue` run by an operator ([operations](start_operations.md#users-and-tokens)). The token is read from `AP_TOKEN` when set, otherwise from stdin (a hidden prompt in a terminal); it is never printed. The CLI checks it against `/api/v1/me` and writes `credentials.json` as the device flow does, so `whoami`, every remote command and `action-platform mcp --remote` use it. Changing or resetting the password revokes the account's tokens: log in again afterwards.

## Error reporting

Optional: `pip install "action-platform[sentry]"` and export `AP_SENTRY_DSN` to send CLI crashes to Sentry. Off by default — see [observability](concept_observability.md).
