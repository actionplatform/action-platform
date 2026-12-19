# Quickstart

Create a project from a template, push it to GitHub, open a pull request through git-flow and cut its first release. All from the terminal, in a few minutes, with no server to run.

## Prerequisites

- Python 3.10 or newer and [pipx](https://pipx.pypa.io/).
- `git`, with `user.name` and `user.email` set.
- A GitHub account, with the [`gh` CLI](https://cli.github.com/) signed in (`gh auth login`), or a token in `ACTION_PLATFORM_GITHUB_TOKEN`. GitLab and Bitbucket work too: `ACTION_PLATFORM_GITLAB_TOKEN`, or `ACTION_PLATFORM_BITBUCKET_TOKEN` with `ACTION_PLATFORM_BITBUCKET_USERNAME`.

## 1. Install the CLI

```bash
pipx install action-platform
action-platform --help
```

The install includes the MCP server for AI agents: `action-platform mcp`.

### Windows

Install with any one of:

```powershell
uv tool install action-platform
pipx install action-platform
py -m pip install action-platform
```

Run the CLI as a module, so every command in this guide becomes `py -m action_platform <command>`:

```powershell
py -m action_platform --help
py -m action_platform init --list
```

Windows Smart App Control, and some antivirus and AppLocker policies, block the unsigned launcher `action-platform.exe` that pip, uv and pipx generate. `py -m action_platform ...` involves no `.exe`, so it is not blocked.

Git for Windows is required for git itself. `install` installs the git hooks; they run under the `sh` that ships with Git for Windows and call the same Python.

## 2. Create a project

List the templates, then create a FastAPI service with GitHub Actions:

```bash
action-platform init --list
action-platform init web python fastapi --name hello --ci github
cd hello
```

`init` asks for anything you leave out (the licence, the repository owner). It renders the template, creates a private repository on GitHub and pushes `main`. Add `--no-push` to keep it local, `--public` for a public repository. A GitHub repository of that name that already exists with no commits (created by hand) is adopted: nothing is created and the first push fills it; one with commits is refused, so pick another name or bring it in with `action-platform install`.

**Result:** a repository with the application, tests, lint config, CI workflows, `platform.toml`, `LAST_VERSION` and `AGENTS.md`.

## 3. Start a branch

```bash
action-platform branches start feature 1 hello
```

This installs the git hooks, picks the base branch (`develop`, or `main` when there is no `develop`), pulls it and creates `feature/1-hello`.

## 4. Commit through the hooks

Make a change, then commit with a message that is not a Conventional Commit:

```bash
git commit -am "say hello"
```

The `commit-msg` hook refuses it. Commit again with a valid message:

```bash
git commit -am "feat: say hello"
action-platform gitflow audit
```

`gitflow` audits the branch name and every commit since the branch left its base.

## 5. Open a pull request

```bash
action-platform pull-requests open --dry-run
action-platform pull-requests open
```

The dry run shows the target branch, the title and the body built from the commits. The second command opens the pull request. Merge it on GitHub; the CI checks `gitflow` and `conventional-commit` run on it.

## 6. Cut the first release

```bash
git checkout main && git pull
action-platform releases create minor
action-platform releases create minor --yes
```

Without `--yes` the command is a dry run: it prints the next version, `0.1.0` for a repository without tags, the changelog generated from the commits and the steps it would take. With `--yes` it commits `chore(release): 0.1.0` on a `release/0.1.0` branch, opens a pull request into `main`, merges it once its checks pass, tags the merge commit `v0.1.0`, pushes the tag and publishes the release on GitHub. The pull request carries `LAST_VERSION` and `CHANGELOG.md`. On any branch other than `main` or `master`, `releases create` cuts a candidate `X.Y.Z-rc.N` instead, committed on the branch itself.

**Result:** release `v0.1.0` on GitHub with its changelog.

The release publishes nothing by itself: a deploy starts only when the platform dispatches the target's workflow with `workflow_dispatch` (inputs `version` and `registry`) on that tag. A workflow triggered by `release: published` or `push: tags` starts a deploy by creating a release and breaks the rule ([deployments](concept_deployments.md#one-rule)).

## Next steps

- **Deploy it.** Add a cloud overlay and scopes, then deploy a release: [Deploy from the web](guide_first_deploy.md) on a hosted platform, or [Deploy to AWS Lambda](guide_aws_lambda.md) from the terminal.
- **Bring an existing repository.** Run `action-platform install` in it instead of `init`: [Adopting repositories](use_adopting.md).
- **Use an AI agent.** Run `action-platform mcp` and connect Claude Code, Codex or Cursor: [MCP](use_mcp.md).
- **Record the agent's work.** Claude Code's session hooks install themselves; other clients open a session by hand: [Agent sessions](concept_agent_sessions.md#clients-without-hooks).
- **Learn the model.** [Core concepts](start_concepts.md).
