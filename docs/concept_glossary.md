# Glossary

- **app**: One git repository the platform manages.
- **approval**: A request the policy holds until the people it resolves to decide it. A tool answers `waiting for approval: <id>`.
- **candidate**: A release `-rc.N` cut from a branch other than `main` or `master`. It stops at `low` criticality.
- **criticality**: How much a deploy scope is protected: `test`, `low`, `medium`, `high` or `critical`. `test` and `low` take release candidates; `medium` and above take stable and hotfix releases only.
- **deploy scope**: A named destination of an app (`staging`, `prod`) with a kind and a criticality. A deploy always ships a release to a deploy scope.
- **dry run**: A call that checks and reports without changing anything. `releases_create`, `deployments_create`, `pull_requests_merge` and other writes default to one.
- **freeze**: A window in which changes to a destination are refused. A tool answers `frozen` and names it.
- **hotfix**: A release cut from a `hotfix/*` branch; it may go to any deploy scope.
- **hub**: The skills, plugins and assets an organization publishes, as versioned items with a quality score and the targets they declare. The dashboard labels it Registry. `hub_publish` and `hub_install` default to a dry run.
- **organization role**: `owner`, `admin` or `member`. A member reaches only the projects of their teams.
- **profile**: One platform and token a server can act on; with several, every tool takes `profile`.
- **project**: A group of apps owned by a team.
- **readiness**: Whether a release can reach a deploy scope: configuration, manifests, credentials, permissions and the state of the destination. Nothing is built.
- **release**: A tagged version of an app: `vX.Y.Z`, or `vX.Y.Z-rc.N` off the main branch. A deploy ships a release, never untagged code.
- **secret**: A named value of an app applied to one or several deploy scopes, kept in the organization's default secret backend. The platform keeps its name, version and per-scope state (`pending`, `applied`, `failed`); no tool returns the value.
- **stage**: The name of the deploy scope a tool takes as `stage`, such as `prod`.
- **team**: A group of organization members, each with a team role: `maintainer`, `deployer`, `developer` or `viewer`.
- **token scope**: What a login token may do: `read`, `write`, `release` or `admin`. `whoami` shows it. Not the same as a deploy scope.
