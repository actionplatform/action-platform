## v0.65.0 — 2026-11-29

### Features
- **api:** copy-prompt briefs on a shared builder: git-flow fix (#1057, #1076), template (#1062, #1077), adoption (#1060, #1078), project context (#1059, #1074), failed deploy (#1053, #1081), rollback per deploy target (#1063, #1082), plugin connection fix (#1058, #1083), app context (#1055, #1075) and blocked readiness fix (#1056, #1080) (#1049, #1052)
- **security:** mark each finding runtime or dev, and fix a dev-only finding once the default branch is clean (#1040, #1051, #1044, #1088)
- **security:** the fix brief states the package manager CI uses, offers the fix inside each installed major line first and flags fixes whose engines drop a Node the app runs (#1041, #1067, #1043, #1084, #1042, #1073)
- **flow:** merge a pull request through the platform, gated and audited (#1037, #1050)
- **flow:** create an issue on the app's code host through the platform (#1038, #1066)
- **flow:** `pr` pushes new commits to the open pull request and `--body` updates it (#1061)
- **flow:** push a bundled branch with the platform's credentials as an app.flow job (#1069)
- **flow:** start a branch from origin/<base> or in a new worktree (#1035)
- **ci:** read GitHub Actions jobs, logs and checks through the platform (#1034, #1046)
- **ci:** read a finished run's log from its tail and load earlier lines on demand (#683, #1026)
- **api:** audit record for issues, pull requests and commits opened through the platform (#1071, #1072)
- **api:** deploy, destroy and diagnose without the app's clone; orphaned workspaces removed (#993, #1045)
- **api:** no persistent clones: every edit works on a checkout made for it and deleted after, adoption checks a temporary clone, sync is metadata only, the registry has no workspace path and the worker removes the clones older versions kept (#993)
- **insights:** count the dashboard's today from the viewer's local midnight (#629, #1031)

### Bug Fixes
- **release:** a release lands through a pull request, never a direct push to a protected branch (#1047, #1070)
- **release:** a resumed release continues from its release branch and pull request (#1086, #1091)
- **security:** the fix PR bumps each installed major line to its own fix (#1093, #1096)
- **source:** GitHub REST calls on the CLI use the gh login when no token is set (#1085, #1089)
- **source:** GitLab's rebase refusal names `[gitflow.merge]` (#1065)
- **api:** refuse a push without a branch or bundle before it is queued (#1069)
- **mcp:** keep worktree off the model the hosted API shares (#1035)

## v0.64.0 — 2026-11-28

### Features
- **security:** lockfile parsers for Go, Cargo, Composer, Bundler, Maven, NuGet, Hex and SwiftPM (#912, #1016)
- **install:** borrow the WordPress code quality for a WordPress plugin or theme (#878, #1022)
- **mcp:** `get_ci_run_log` reads a CI run's log from the code host's CI (#880, #1024)

### Bug Fixes
- **jobs:** a dispatched deploy survives the worker that follows it (#1011, #1021)
- **deploy:** the cloud runs the compose of the api release it deploys; a release attaches its compose only once its commands parse on the pinned images (#879, #1023)
- **api:** install onto the imported app instead of registering it twice (#900, #1018)
- **api:** `commit_changes` refuses `chore(platform)` on a protected branch unless direct (#902, #1020)
- **api:** remove the app push route that always answered 409 (#616, #1017)

## v0.63.0 — 2026-11-28

### Features
- **api:** release readiness and deploy read the release tag through the code host (RepoView, `ctx.files`), so neither needs the app's clone (#1005, #1010)

### Bug Fixes
- **ci:** a Jenkins run's ref comes from the target's version parameter or the app repository (#1007)

### Dependencies
- **deps:** lock apx-jenkins 0.2.2 (#1009)
- **deps:** lock apx-aws-lambda 1.6.0 and apx-dokploy 0.7.2 (#1013)

## v0.62.0 — 2026-11-28

### Features
- **api:** a vulnerability is open, fix_merged, released or fixed, and is fixed only once a release containing the fix is deployed (#986, #997)

## v0.61.0 — 2026-11-28

### Features
- **api:** a project install takes the type, language and CI of each app (#975, #980)
- **api:** a `security_fix` job opens the fix pull request on the app's code host (#963, #982)

## v0.60.0 — 2026-11-28

### Features
- **install:** kotlin is detected and listed as its own language (#968)

### Bug Fixes
- **api:** release readiness and deploy evaluate and ship the release tag from an isolated checkout, so the working tree no longer decides what a release contains (#977, #981)

## v0.59.1 — 2026-11-28

### Features
- **api:** an app is scanned after a push that changes its dependencies (#961)

### Bug Fixes
- **api:** deploy dry runs, previews, scope strategies and release previews sign identity tokens about the app, so a `role_arn` target no longer asks for a CLI login (#972)

## v0.59.0 — 2026-11-28

### Features
- **api:** `GET /api/v1/projects/{project_id}/security/prompt` answers a self-contained Markdown brief for any coding agent to fix the project's vulnerabilities, as `text/markdown` or `{markdown}` (#955)

## v0.58.2 — 2026-11-28

### Features
- **plugins:** the catalog carries each plugin's `latest` version from the plugins index and whether an update is available (#922)

### Bug Fixes
- **deps:** the image ships apx-dokploy 0.7.0, which checks the organization's saved url and key (#922)

## v0.58.1 — 2026-11-28

### Bug Fixes
- **deps:** the image ships apx-aws-lambda 1.5.1 (it was pinned at 1.3.1 by the lock), whose resource names follow the session prefix the issuer tags (#924, #937)

## v0.58.0 — 2026-11-28

### Features
- **api:** tables for vulnerability findings, scans and accepted risks (#904)
- **api:** a `security_scan` job per app and a daily `security_sweep` (#904)
- **api:** project security: summary, apps, trend, scan and accepted risks under `/api/v1/projects/{project_id}/security` (#905)
- **mcp:** `project_security` and `scan_project_security` tools (#905)
- **api:** a deploy target's connection is checked per organization (#932)

### Bug Fixes
- **identity:** the AWS session prefix fits within Lambda's name limits (#924)

## v0.57.2 — 2026-11-28

### Bug Fixes
- **api:** adding an already registered repository with an install no longer removes its registry entry when the install fails, and an entry whose clone this process lacks is cloned before installing; an imported app stays in `list_apps` (#895)

## v0.57.1 — 2026-11-28

### Changes
- **api:** installing a repository detects `csharp`, `elixir`, `swift` and `scala`, and a `package.json` that holds build scripts no longer outweighs `composer.json` or the sources of another language (#877, #887)

## v0.57.0 — 2026-11-28

### Features
- **api:** a scope created without a kind takes the default of the app's project type, an update without one keeps the scope's kind, and the scopes answer carries `default_kind`; matrix types carry `scope_kind` (#881)

## v0.56.2 — 2026-11-28

### Changes
- **api:** imports the library's new module paths (`action_platform.runtime`, `core.security`, `core.flow.local`/`hosted`) (#802)
- **api:** code style follows ruff I, B, UP and SIM (#799)

## v0.56.1 — 2026-11-28

### Fixes
- **api:** the deploy gates a request runs — preflight, readiness, diagnose, deployments, scope strategies — authenticate with the app's source host token, as the worker does; a dry run of a `github_actions` target on a private repository no longer answers 404 (#868)
- **deploy:** a workflow deploys a kind with no provider on its run's result (#861)
- **mcp:** `create_scope` sends the app's organization (#849)

### Changes
- **api:** release strategies are renamed policies (#869)
- **api:** the migrations have a single head, checked in the tests; code quality runs on master (#855)
- **api:** jobs hold per-resource locks declared with their kind (#832) and carry a priority under a per-organization cap (#857), as listed under v0.56.0

## v0.56.0 — 2026-11-28

### Features
- **api:** each job kind declares the locks it holds — `workspace:<app>` for release, push, install and destroy, `protection:<app>`, `deploy:<app>:<scope>` for deploy and rollout steps — instead of one lock per app; a sync that reads the code host holds none and takes the clone's lock only when it falls back to the clone (#821)
- **api:** a second deploy to a scope is queued behind the running one, or behind a rollout still running there, instead of answering 409; a paused rollout or one waiting for approval still refuses it (#821)
- **api:** jobs carry a priority (migration 0037): user work first, scheduled work next, the sync sweep and its syncs last; a request joining a queued job raises its priority (#833)
- **api:** one organization runs at most `AP_WORKER_ORG_CAP` jobs at once across every worker (`--org-cap`, default 4, 0 for none) (#833)
- **api:** `action-platform-api worker --exclude-kinds`; a worker without `--kinds` or `--exclude-kinds` takes every kind and names unknown ones on start (#836)
- **deploy:** the compose files run `worker` (every kind but sync and the sweeps) and `worker-sync` (sync, sync_sweep, protection_sweep) in place of `worker` and `worker-deploy`; `AP_SYNC_CONCURRENCY` replaces `AP_DEPLOY_CONCURRENCY` (#836)

### Fixes
- **api:** applying branch protection queues the protection job and answers 202 with its id instead of "the app is busy with another job" (#815)

## v0.55.2 — 2026-11-28

### Fixes
- **api:** branch protection reads the branches and the CI files from the code host instead of a clone; a repository the host does not answer is the state's error, not "no checks" (#818)
- **api:** an app without a snapshot is read from its host with the call's credentials; the imports report why the tags could not be read instead of importing none (#842)
- **api:** `projects/-/apps/{id}` takes the platform app id as well as the registry id; the checkout route answers the branch it checked out (#831)
- **api:** a deploy no longer hides a failed checkout behind the version asked for (#850)

## v0.55.1 — 2026-11-28

### Features
- **api:** password reset, invitation and test emails share one professional layout, HTML and plain text, in the web app's look (#840)
- **api:** `action-platform-api email-preview <reset|invitation|test>` prints a sample email without sending it (#840)

### Fixes
- **api:** the host budget migration follows the organization slug one, so the database has a single head (#843)

# Changelog

## v0.55.0 — 2026-11-28

### Features
- **api:** an organization can be renamed with `PATCH /api/v1/organization` (#822)
- **api:** an organization's slug can be changed through the same route; the previous slugs keep resolving to it (#827)

## v0.54.0 — 2026-11-28

### Features
- **deploy:** each rollout step records the job that ran it and the steps response returns its `job_id`, so the step's log can be read (#811)

### Bug Fixes
- **gitlab:** a repository already pending deletion is removed for good (#805)

### Refactors
- **core:** providers register their builders with the core wiring (#797)
- **core:** importing `action_platform` does no work (#798)

## v0.53.0 — 2026-11-28

### Features
- **deploy:** blue-green takes `block_size`, `swap_interval_seconds`, `monitored` and `max_failures`; a failed health check within `max_failures` is recorded as a `health_tolerated` event and the rollout goes on (#785)

## v0.52.1 — 2026-11-28

### Bug Fixes
- **api:** deleting a project or an app with its repositories no longer clones them first, and the delete routes answer with what was removed (#780)

## v0.52.0 — 2026-11-28

### Features
- **deploy:** deployment strategies (recreate, rolling, blue-green, canary, shadow) with safety (manual approval, bake time, automatic rollback), run step by step on the job queue, with promote, pause, resume and abort (#760)
- **deploy:** deploy targets declare the operations they support; a strategy the target cannot run is refused at readiness (#760)

### Bug Fixes
- **auth:** a device login approved for all organizations spans every organization (#766)

## v0.51.1 — 2026-11-28

### Bug Fixes
- **github:** a GitHub App deleted on GitHub is forgotten, so it can be created again (#753)

## v0.51.0 — 2026-11-28

### Features
- **api:** resource routes for access, members, teams, project team and cloud; the old paths stay as hidden aliases (#718)
- **api:** list endpoints take page and per (#717)
- **api:** every app route lives under its project in /api/v1; /api/apps is deprecated and answers Deprecation: true (#720)
- **api:** X-Organization is the one way to pick the organization; one route to mint tokens and one jobs collection (#719)

### Bug Fixes
- **api:** status codes match the call: 204 on delete, 201 on create (#716)
- **invitations:** GitHub login invitations are bound to the numeric user id (#621)
- **cli:** the platform token stays on its origin across redirects (#618)
- **deploy:** the compose worker runs sync_sweep, so scheduled syncs happen (#741)
- **cli:** scopes help names only [[scopes]] (#744)

## v0.50.0 — 2026-11-28

### Features
- **sync:** sync runs on its own, more often for active apps (#707)
- **source:** pull requests stop at the first one not updated since the last sync (#708)

### Bug Fixes
- **sync:** a scheduled sync that moved no ref imports nothing (#707)

## v0.49.0 — 2026-11-28

### Features
- **sync:** build the snapshot from the host instead of a clone (#705)
- **flow:** the git-flow audit from the host, without a clone (#704)
- **source:** tags with their dates, and commits touching a path (#702)
- **source:** read a repository from its host without a clone (#698)

## v0.48.0 — 2026-11-28

### Features
- **github:** set the webhook secret of an existing GitHub App (#695)
- **github:** the platform's GitHub App delivers webhooks from the start (#693)
- **github:** the App returns to the platform when an installation changes (#692)

## v0.47.1 — 2026-11-28

### Chores
- **api:** require apx-aws-lambda 1.3.1 (#690)

## v0.47.0 — 2026-11-27

### Breaking Changes
- **ci:** move the Jenkins runner to apx-jenkins; extend the CIRunner contract; ci_* tools (#678)

### Features
- **ci:** find the CI run a deploy dispatched (#675)
- **ci:** read every pipeline of an app live from its CI runner (#675)

### Bug Fixes
- **ci:** stream the log download window by window (#675)
- **api:** keep a streamed response open through the gate (#675)
- **api:** ask GitHub for organization projects so the import can read them (#667)

### Refactoring
- **ci:** read logs through the contract's limit and log_stream (#675)

## v0.46.1 — 2026-11-26

### Bug Fixes
- **api:** timestamps carry a UTC offset
- **api:** the GitHub App manifest asks for commit statuses read
- **api:** required checks include the app's configured checks

## v0.46.0 — 2026-11-25

### Features
- **api:** keep the GitHub App's id and private key from the manifest

### Bug Fixes
- **api:** keep the GitHub App private key out of reprs
- **api:** allow creating the GitHub App again when no key is held
- **api:** branch protection acts through the organization's GitHub App

## v0.45.0 — 2026-11-25

### Features
- **api:** apply and reconcile branch protection on the code host

### Bug Fixes
- protection keeps release pushes, never widens GitLab access, needs CI for merge checks

## v0.44.0 — 2026-11-25

### Features
- **api:** activity of one app, filtered by kind

### Bug Fixes
- **api:** name where CI runs live now in the GitHub permission hint

## v0.43.1 — 2026-11-25

### Bug Fixes
- **api:** a failing app lock puts the job back instead of stopping the worker
- **api:** a readiness the worker will retry stays pending
- **api:** jobs of one app take turns on its clone

## v0.43.0 — 2026-11-24

### Features
- **api:** connecting GitHub asks for what GitHub access needs
- **api:** GitHub access from the organization's GitHub connection, winning over any plugin

## v0.42.2 — 2026-11-24

### Bug Fixes
- **api:** an app whose host was removed takes the reconnected host for its credentials

## v0.42.1 — 2026-11-24

### Bug Fixes
- **api:** a run the platform recorded drops its observed copy on sync
- **api:** a release fetches its clone with the source host's credentials

### Docs
- **changelog:** drop the features #598 reverted from the latest releases

## v0.42.0 — 2026-11-24

### Breaking Changes
- **api:** sync, push, release and deploy always run as jobs

### Features
- **api:** import GitLab groups and Bitbucket workspaces through neutral routes
- **api:** setup token required by the first sign-up
- **api:** worker heartbeat, /api/health, owner instance health and test email
- **api:** email invitations when SMTP is configured, with resend and import support
- **api:** change your own password while signed in
- **api:** organization import invites by login, maps host roles and keeps team memberships
- **api:** invitations bound to a code-host login, carrying the teams joined on accepting
- **api:** users and tokens operator commands, disabled accounts
- **web:** dashboard redesign with deployments in progress, needs attention and CI coverage (#597)
- **core:** a generated project's owner, author, licence and host come from its user (#589)
- **api:** db backup and db restore operator commands
- bulk adoption — open install pull requests for many apps at once (#584)
- **web:** the install step shows the detected CI and warnings (#581)
- **api:** Connect Sentry and the organization's connections handed to plugins
- **core:** a default value on plugin options (#571)

### Bug Fixes
- **api:** record a deploy without a version as the release at HEAD
- **api:** resolve plugin endpoint and credential as one connection
- **api:** read dry_run as the request model does
- **api:** record a deploy as running before the worker follows it
- **api:** invitation host user migration is 0028 after the worker heartbeat
- **api:** refuse integration requests to internal networks unless allowed
- **core:** credential headers stay on the approved origin across redirects and pages
- **api:** invitation host user migration follows 0026
- **api:** bind Bitbucket and GitLab login invitations to the immutable account id
- **api:** guard the worker heartbeat downgrade like its upgrade
- **api:** scope the instance health queue to the caller's organization
- **api:** worker heartbeat migration follows the invitation one as 0026
- **api:** worker heartbeat migration follows 0024_user_disabled
- **api:** track the instance service and web modules a Flask ignore rule hid
- **api:** invitation email migration follows 0025 as 0026
- **api:** match a repository URL to its host by origin, not substring
- **api:** git offers a connection's token only to its origin
- **api:** delete an organization's template clones when its access is revoked
- **api:** read a template source only as the organization that added it
- **api:** invitation migration follows user.disabled_at as 0025
- **api:** migration 0024 adopts an invitation table the web already created
- **api:** only an owner invites an owner, with team_ids too
- **api:** record an observed run only on the target serving its stage
- **api:** disabled_at migration tolerates a schema the web created
- **api:** latest activity picks each kind by the event's own time (#592)
- **api:** adding a repository that is already an app answers it, not a 500 (#573)
- **api:** commit a token's bookkeeping before the gate queues a job
- **api:** one refresh at a time per service connection
- **api:** only an owner invites someone as owner
- **api:** refuse plugin options for a slug the image does not run

### Docs
- **api:** shorten the worker heartbeat docstrings

### Style
- **api:** sort the worker imports

## v0.41.2 — 2026-11-24

### Bug Fixes
- **api:** link an observed deployment only to the CI run of the same build

## v0.41.1 — 2026-11-24

### Bug Fixes
- **api:** a deploy run on the request reaches Jenkins with the app's connected server too

## v0.41.0 — 2026-11-24

### Features
- **api:** deploys and readiness reach Jenkins with the app's connected server
- **deploy:** a Jenkins target with `observe = false` is dispatched: the job starts with the release parameter, the build is followed through the queue and its stages
- **deploy:** targets on one Jenkins job share its build and are recorded per scope

### Bug Fixes
- **worker:** keep a running job's lock fresh so a long deploy is not reaped
- **manifest:** render arrays of tables such as `[[deploy.targets]]`
- **deploy:** a build cancelled in the queue fails its target, not the whole deploy

## v0.40.0 — 2026-11-24

### Features
- **api:** access routes over the bundled plugins, gated by org.manage
- **api:** observed deployments take version and scope from build parameters
- **api:** sign in with Google over OIDC with PKCE
- **api:** password recovery by emailed single-use link
- **api:** SMTP mailer configured by AP_SMTP_*

### Bug Fixes
- **api:** restore platform files with the repository's own CI
- **core:** mixed-case accounts are diffed, and an offboarding the platform would refuse changes nothing

## v0.39.4 — 2026-11-08

## v0.39.3 — 2026-11-08

## v0.39.2 — 2026-09-27

### Bug Fixes
- **api:** reseal plugin secrets only once the schema is current
- **plugins:** seal plugin secrets at rest and never send them back

## v0.39.1 — 2026-09-27

## v0.39.0 — 2026-09-27

## v0.38.0 — 2026-09-27

## v0.37.2 — 2026-09-27

## v0.37.1 — 2026-09-27

## v0.37.0 — 2026-09-27

## v0.36.0 — 2026-09-27

## v0.35.3 — 2026-09-27

## v0.35.2 — 2026-09-27

## v0.35.1 — 2026-09-27

## v0.35.0 — 2026-09-27

### Features
- **plugins:** an option's action may copy a command before opening its page
- **plugins:** an option may carry a button that opens a setup page

## v0.34.0 — 2026-09-26

### Features
- **identity:** tokens for AWS carry the app's prefix as a session tag

### Refactoring
- **api:** deploy tokens no longer carry org.manage
- **api:** start the api cli and uvicorn factory through the bootstrap
- **api:** take fixed file names from core.files, not settings
- **core:** pass observability config to observe explicitly
- **core:** split settings into per-concern config slices
- **core:** load .env in the entry points, not on settings import
- **core:** return typed rows from source host releases and pull requests
- **core:** split source host capabilities into protocols
- **api:** projects route delegates row assembly to ProjectView
- **api:** inject host providers through a dependency, not a module singleton
- **core:** name scaffold modules by role
- **api:** host provider supplies the username stored with its token
- **api:** each HostProvider answers its connection owner
- **api:** HostConnector raises HostConnectError instead of returning it
- **api:** HostProvider.access answers a typed AccessReport
- **api:** name the access dispatcher JobDispatcher
- **core:** rename core/action_platform.py to core/facade.py

## v0.33.10 — 2026-09-21

### Bug Fixes
- **api:** applying a deploy target records it again

## v0.33.9 — 2026-09-21

### Bug Fixes
- **api:** a plugin's slug as a cloud's source names the official catalog

## v0.33.8 — 2026-09-21

### Bug Fixes
- **api:** the matrix from the published index carries the plugins' clouds

## v0.33.7 — 2026-09-21

## v0.33.6 — 2026-09-19

### Bug Fixes
- **github:** the app asks for Actions write — a deploy dispatches the publish workflow

## v0.33.5 — 2026-09-19

### Bug Fixes
- **scopes:** nothing is called dev or prod any more

## v0.33.4 — 2026-09-19

### Bug Fixes
- **config:** sync imports platform.toml when the file changed in the repository

## v0.33.3 — 2026-09-19

### Style
- **api:** format manifest.py

## v0.33.2 — 2026-09-19

### Features
- **releases:** release a component from the web

## v0.33.1 — 2026-09-19

## v0.33.0 — 2026-09-19

### Features
- **deploy:** CI-run targets are dispatched — the deploy starts the workflow on the tag and follows the run

## v0.32.1 — 2026-09-19

### Bug Fixes
- **jobs:** deploy, readiness and tear-down clone with the source host credentials

## v0.32.0 — 2026-09-19

## v0.31.3 — 2026-09-19

### Bug Fixes
- **web:** deleting an app from the project page offers the cloud tear-down too

## v0.31.2 — 2026-09-19

### Bug Fixes
- **security:** the medium findings of the audit
- **security:** the high findings of the audit
- **security:** the critical findings of the audit

## v0.31.1 — 2026-09-19

### Chores
- **scopes:** the columns an earlier build wrote leave the scope table

## v0.31.0 — 2026-09-19

### Features
- **scopes:** a scope is a name, a kind and a criticality — and no scope, no deploy

## v0.30.0 — 2026-09-18

### Features
- **api:** scopes — where an app's releases are deployed, and what each accepts

## v0.29.0 — 2026-09-18

### Features
- **organization:** an owner can delete the organization

### Bug Fixes
- **api:** the app list reads the snapshot, not the clone

## v0.28.2 — 2026-09-18

### Features
- **plugins:** every plugin's logger reaches the job log

## v0.28.1 — 2026-09-18

## v0.28.0 — 2026-09-18

### Features
- **logs:** every line a job writes is stored as it happens and can be followed live

## v0.27.0 — 2026-09-18

### Features
- **readiness:** a release knows whether it can reach a stage before anyone deploys it

## v0.26.2 — 2026-09-18

### Bug Fixes
- one label for a person — the display name, the email only when there is none

## v0.26.1 — 2026-09-18

## v0.26.0 — 2026-09-18

### Features
- a timeline per release and a dashboard for the organization
- **ci:** GitLab CI and Bitbucket Pipelines as embedded runners; Run from the CI tab
- webhooks from the code host trigger the sync

### Performance
- **api:** reads come from a snapshot; GET routes never touch git
- **api:** the queue wakes workers with LISTEN/NOTIFY

### Chores
- merge master
- merge master

## v0.25.0 — 2026-09-18

### Performance
- **api:** indexes on every listing, a worker that runs jobs side by side, an API with several processes

## v0.24.1 — 2026-09-18

### Refactoring
- releases and pull requests are read by the library's SourceHost providers
- **api:** code hosts are a repository; the token refresh is a service
- **api:** ProjectService keeps to projects and apps; CI and deployments answer their own routes

## v0.24.0 — 2026-09-18

### Features
- **web:** one DataTable for Activity, CI, Releases and Deployments, paged on the API

## v0.23.0 — 2026-09-18

### Features
- **web:** Releases and Deployments list only, paginated; New release and New deployment pages
- **api:** release as the platform's table — one row per tag, any source, referenced by deployments

### Refactoring
- **api:** ReleaseStore lives in repositories — the releases and deployments contexts stay independent

### Chores
- merge master

## v0.22.0 — 2026-09-17

### Features
- **api:** deployment records from the worker, observed pipelines and people; verified at the destination

## v0.21.2 — 2026-09-17

### Bug Fixes
- **api:** ci_run.number as a big integer — GitHub Actions run ids overflow int32

## v0.21.1 — 2026-09-17

### Bug Fixes
- **api:** the GitHub App asks to read Actions, and the access check says when it cannot

## v0.21.0 — 2026-09-17

### Features
- **api:** CI servers, the app's job and its imported runs

## v0.20.23 — 2026-09-17

### Bug Fixes
- **api:** clone and fetch with the organization's credentials on GET routes

## v0.20.22 — 2026-09-16

## v0.20.21 — 2026-09-15

## v0.20.20 — 2026-09-15

### Features
- **api:** one deploy at a time per environment — a second deploy to a stage with one queued or running is refused with 409
- **api:** DELETE a project with ?cloud=true queues destroy_project — every app's stacks down, then the project off; project rows say tearing_down

### Chores
- merge master

## v0.20.19 — 2026-09-15

## v0.20.18 — 2026-09-15

### Features
- **api:** DELETE an app with ?cloud=true queues a destroy job — every stage's stack down through the target, then the app off the platform

## v0.20.17 — 2026-09-15

## v0.20.16 — 2026-09-15

## v0.20.15 — 2026-09-15

### Features
- **api:** a deploy queued by an organization manager signs identity tokens with org.manage — the target may register the app where it deploys

## v0.20.14 — 2026-09-15

## v0.20.13 — 2026-09-15

### Features
- **api:** GET /api/v1/plugins carries each plugin's name and declared options

## v0.20.12 — 2026-09-15

## v0.20.11 — 2026-09-15

### Breaking Changes
- **api:** plugins are bundled in the image — no runtime install, remove, switch or restart; GET /api/v1/plugins lists what the image carries, options stay per organization

## v0.20.10 — 2026-09-15

### Refactoring
- **api:** DirectoryService dissolved — OrganizationRepository, ProjectsRepository, IntegrationsDirectory, and the two compositions that span them (AccessDirectory, ImportDirectory)
- **api:** repositories by context — the directory's query mixins become repositories/{organization,projects,integrations}; workspace and configuration folders
- **api:** schemas and models named by context; routes import from the owning module
- **api:** services/integrations (hosts, plugins), services/organization (sessions), services/auth out of core
- **api:** services/projects (service, apps, organization_import) and services/templates
- **api:** services by context — activity, releases, deployments, configuration
- **api:** job kinds registered through services/jobs/registry; the worker lives in services/jobs
- **api:** routers become api/routes — one file per context, deployments apart from releases

### CI
- contracts for the layout by context — routes → services → repositories → schemas → core; independent app contexts; git_auth leaves core

## v0.20.9 — 2026-09-15

### Features
- **api:** domain errors with a status — ServiceError family — mapped at the API boundary
- **api:** migrations move to the deploy — AP_DATABASE_AUTO_MIGRATE, advisory lock, readiness on /api/version
- **api:** platform admins (AP_PLATFORM_ADMINS) — the role that changes the platform itself

### Bug Fixes
- **api:** plugin options belong to an organization over platform defaults; plugin lifecycle needs a platform admin

### Performance
- **api:** request bodies capped at 2 MB; app listings filtered in the service instead of re-parsing the response
- **api:** the gate's database work runs off the event loop and the host import becomes a worker job

### Refactoring
- **api:** routers import schemas from the module that owns them
- **api:** hosts split into reads and writes; catalog sources apart from the service
- **api:** GitHubAppManifestRequest and AppConfigBody — one name per meaning
- **api:** the CLI entry points move out of core — core imports no services
- **api:** PluginsCatalog leaves the templates catalog
- **api:** the gate keeps ASGI; Planner, Authorizer and Dispatcher decide the call
- **api:** Worker claims and dispatches; JobHandlers, JobContext, DeployEnv and AppIdentity own the rest; the registry is injected
- **api:** CommitService — committing, branching and the pull request leave ConfigurationService
- **api:** ConfigStore injected into the services that read the app's configuration
- **api:** Registry keeps rows; Workspaces.adopt validates, clones and registers
- **api:** services raise domain errors, never HTTPException

### Chores
- merge master
- merge master
- merge master
- merge master
- merge master

## v0.20.8 — 2026-09-15

### Features
- **api:** services read the app's configuration from the platform; manifest edits save there and export writes the mirror
- **api:** app_config table and ConfigStore — the platform keeps the configuration, seeded from the clone's platform.toml

## v0.20.7 — 2026-09-15

### Features
- **api:** branches carry their latest commit sha
- **api:** name, notes and latest on ReleaseRequest
- **api:** jobs carry version and started_at
- **api:** version on DeployRequest
- **api:** deploy jobs carry AP_APP and every plugin option as AP_<SLUG>_<KEY>

### Chores
- merge master

## v0.20.6 — 2026-09-15

### Features
- **api:** jobs list filters by kind and says stage, dry run and who asked

## v0.20.5 — 2026-09-15

## v0.20.4 — 2026-09-15

### Features
- **api:** identity tokens carry the caller's scopes

## v0.20.3 — 2026-09-15

### Bug Fixes
- **api:** plugin removal marks the row removed and the catalog reports it

## v0.20.2 — 2026-09-15

### Bug Fixes
- **plugins:** a plugin that failed to load still shows as installed with its error and can be removed

## v0.20.1 — 2026-09-15

### Bug Fixes
- **plugins:** a plugin loads on an install without the mcp extra — action_platform.mcp imports without the SDK; a load failure names its cause

## v0.20.0 — 2026-09-15

### Features
- **api:** the platform as an OIDC issuer — discovery, JWKS, tokens per deploy from the worker and for logged-in callers
- **api:** plugins the Jenkins way — install verified plugins into the volume without a restart, enable/disable, update and remove with a restart, options table

## v0.19.0 — 2026-09-15

### Features
- **api:** GET /api/plugins — the plugins index plus which plugins this platform runs
- **core:** every process is a class in a wiring slot — gitflow_rules, gitflow, releaser, deployer, installer, scaffolder — so a plugin can replace it with a subclass

## v0.18.5 — 2026-09-15

## v0.18.4 — 2026-09-14

### Features
- **env:** a .env in the working directory fills in unset variables for the CLI, the API and the worker; api errors print one line

## v0.18.3 — 2026-09-14

### Refactoring
- **api:** TokenMinter, ImportGateway and HostConnector.create_github_app take the last orchestration out of the routers; import schemas in schemas/imports

## v0.18.2 — 2026-09-14

### Refactoring
- **api:** routes only translate HTTP — ProjectService (add, init, delete, sync activity) and HostConnector (OAuth finish) hold the orchestration
- **api:** routes declare their dependencies as Annotated types (CallerDep, OrgDep, WritesDep, …)

## v0.18.1 — 2026-09-14

### Refactoring
- **api:** routers and schemas by domain — auth, organizations, hosts, projects, apps, catalog, jobs

## v0.18.0 — 2026-09-14

### Refactoring
- **api:** routers by context (workspace, management, auth packages) over api/dependencies; AuthService and the models split by context; delete_through_host on AppRemote

## v0.17.1 — 2026-09-14

### Refactoring
- **api:** core never imports services (caller and enrich live in services/access), core/auth is a real package, one ruff config for the whole repository

## v0.17.0 — 2026-09-14

### Refactoring
- **api:** the package is app

## v0.16.0 — 2026-09-14

### Refactoring
- **api:** services as structured classes — HostProvider per code host (OAuth, refresh, access), import steps as classes, MatrixView, TemplateRepos, AppManifest, GitUrl, HttpClient, Clones; every __init__ only re-exports

## v0.15.1 — 2026-09-14

### Refactoring
- **api:** every service in a package — workspace, catalog, jobs, shared; ImportSource and HostDirectory ABCs behind imports and github_import

## v0.15.0 — 2026-09-14

### Features
- **api:** app detail and next-version report 0.0.0 for untagged repositories

### Refactoring
- **api:** services split into packages — directory (one module per domain), hosts (oauth and providers), imports (per provider), apps (inventory, generate, remote); common and credentials helpers

## v0.14.1 — 2026-09-14

### Features
- **api:** projects answer created_at and updated_at (latest of the project and its apps)

## v0.14.0 — 2026-09-14

### Features
- **import:** a GitHub Project can land in an existing platform project

## v0.13.2 — 2026-09-14

### Bug Fixes
- **workspace:** refresh origin/HEAD and check the branch exists before falling back to it

## v0.13.1 — 2026-09-14

## v0.13.0 — 2026-09-14

### Features
- **api:** import request takes projects and a target project
- **import:** GitHub Projects become projects with their linked repositories as apps; repositories can go into one chosen project

## v0.12.1 — 2026-09-14

### Bug Fixes
- **import:** a refused repository listing is reported with the fix instead of failing the preview

## v0.12.0 — 2026-09-14

### Features
- **api:** nothing local survives: init pushes at once, commits and branches push, checkout is a registry field, edits are drafts
- **api:** disposable clones: rebuilt from the remote when missing, leveled with it before use, drafts written on top
- **db:** checked-out branch per app and pending edits (draft table); workspaces under the temp dir

## v0.11.3 — 2026-09-14

### Bug Fixes
- **import:** ask GitHub Apps for the members permission; preview reports what GitHub refused instead of failing

## v0.11.2 — 2026-09-14

### Bug Fixes
- **import:** list organizations from memberships, /user/orgs and GitHub App installations; answer the app's install url

## v0.11.1 — 2026-09-14

### Bug Fixes
- **db:** pool of 10 with 20 overflow by default, both configurable

### Performance
- **registry:** look one app up by id instead of loading every row

## v0.11.0 — 2026-09-14

### Features
- **api:** /import/github preview endpoints and the import_github job
- **api:** github import service: organizations, repositories, teams and people from a connected host

## v0.10.0 — 2026-09-14

### Features
- **api:** deleting an app or a project can also delete its repositories on the host

## v0.9.0 — 2026-09-14

### Features
- **catalog:** revalidate the templates index with its ETag every minute instead of caching it ten

## v0.8.1 — 2026-09-14

## v0.8.0 — 2026-09-14

### Features
- **api:** GET /api/matrix answers the catalog from the templates repository's raw index.json (cached, clone as fallback), icons as absolute URLs, types and stacks included

## v0.7.0 — 2026-09-14

### Features
- **api:** GET /api/v1/access, /apps/{id}/next-version, /apps/{id}/branches/plan; branches carry stable

## v0.6.3 — 2026-09-14

### Refactoring
- **api:** the registry lives only in the database — apps.json imported once and renamed, no file fallback; the API refuses to start without AP_DATABASE_URL

## v0.6.2 — 2026-09-13

### Bug Fixes
- **api:** apps still only in apps.json are adopted into the registry table on boot

## v0.6.1 — 2026-09-13

### Bug Fixes
- **api:** a host whose token cannot be refreshed answers ok=false on access instead of failing the request

## v0.6.0 — 2026-09-13

### Features
- **api:** /api/v1 management routes, OAuth start/callback/manifest/install, public invitation routes; X-Organization honored for members
- **api:** every write the web pages did — projects, apps, teams, members, invitations, hosts, OAuth apps, settings, template sources — plus the OAuth dance and host access checks in Python
- **api:** oauth_app table (0004) — OAuth apps used to connect code hosts live in the database
- **api:** job queue with SKIP LOCKED claims, retries and reaping; Prefer: respond-async on sync, release, deploy and push answers 202; GET /api/v1/jobs; worker runs jobs with the same services
- **api:** registry in the database (0003) shared by every instance; a missing workspace is cloned again on demand
- **api:** /api/v1 gate — caller from JWT, session or cookie; role ∩ scope ∩ reach per route; credentials and template sources filled in; apps cut to reach; imports after mutations; me, organizations, projects, teams, members, tokens and management routes
- **api:** directory, credentials and imports in Python — projects, apps, teams, members, source-host tokens decrypted (and refreshed) from the web app's ciphertext, commit identity, template sources, releases and pull requests copied from the host
- **api:** auth owned by the API — sign-up/sign-in with better-auth-compatible scrypt hashes and signed cookies, sessions, organizations and members, RFC 8628 device flow, scoped JWT tokens, per-IP rate limits

### Style
- **api:** blank lines between the steps inside functions

## v0.5.15 — 2026-09-13

### Features
- **api:** own the database — SQLAlchemy models for every web table plus job, Alembic migrations run on boot, an existing web schema is adopted, AP_DATABASE_URL and get_db

## v0.5.14 — 2026-09-13

### Bug Fixes
- **api:** refuse to start without AP_API_TOKEN unless AP_ALLOW_UNAUTHENTICATED=1; tighter CORS; proxy headers; credentials file created 0600; bearer tokens redacted from remote errors

## v0.5.13 — 2026-09-13

### Features
- Bitbucket Pipelines as a CI provider — install, wizard, import, auto-heal default to it for Bitbucket remotes

## v0.5.12 — 2026-09-13

## v0.5.11 — 2026-09-13

## v0.5.10 — 2026-09-13

### Refactoring
- **api:** services, CLI and MCP tools call Repository, GitFlow, Installer and Manifest

## v0.5.9 — 2026-09-13

### Bug Fixes
- **api:** configuration commits are made with the identity sent in the request, not only the push
- **api:** one SourceCredentials model where the token and the commit identity are each optional

## v0.5.8 — 2026-09-13

### Features
- **api:** sync moves a branch with leftover local commits to its remote, keeping uncommitted work
- **api:** put the platform files back whenever a clone is opened without platform.toml

## v0.5.7 — 2026-09-13

### Features
- **api:** report the api component version in /api/version and Sentry; sidebar shows web, api and lib versions
- **api:** sync leaves merged branches, follows rewritten remotes and accepts reset=true to match the remote

### Bug Fixes
- **core:** fast-forward before a release and roll the commit and tag back when the push is refused

## v0.5.6 — 2026-09-13

### Features
- **api:** optional Sentry reporting for the API and the CLI via AP_SENTRY_DSN

### Bug Fixes
- **api:** sync stashes local changes around the pull instead of refusing
- **api:** answer 400 instead of 500 when a clone has no platform.toml, and add POST /apps/{id}/install to write it again

## v0.5.5 — 2026-09-13

## v0.5.4 — 2026-09-13

### Bug Fixes
- **api:** commits on the platform are authored by the signed-in user, with a platform default identity

## v0.5.3 — 2026-09-13

### Bug Fixes
- list and discard uncommitted changes in the workspace, undo release writes when the commit fails, show the sync error

## v0.5.2 — 2026-09-13

## v0.5.1 — 2026-09-13

## v0.5.0 — 2026-09-13

## v0.4.3 — 2026-09-13

## v0.4.2 — 2026-09-13

### Bug Fixes
- **api:** refuse repositories whose symlinks escape the workspace; resolve paths before removing

## v0.4.1 — 2026-09-13

## v0.4.0 — 2026-09-13

### Features
- **api:** optional shared token — every route but /api/version requires Authorization: Bearer AP_API_TOKEN

### Bug Fixes
- **git:** validate branch and tag names before they reach git argv and terminate options explicitly
- **api:** clone only https urls, optionally from ACTION_PLATFORM_GIT_HOSTS; git protocol policy per subprocess
- **api:** scope git credentials to the request with a context variable instead of mutating the process environment

### Chores
- merge master into git url policy

## v0.3.0 — 2026-09-13

### Features
- import a repository without platform.toml — install on add from the web, CLI/MCP, then commit on a branch with a pull request
- **api:** template sources — merged matrix, init/cloud/service from a custom repository, remote flow and configuration tools

### Bug Fixes
- **install:** name platform.toml after the repository; skip the code-quality workflow when there is no language
- **templates:** plain repositories get a Repositories category and resolve without a stack

## v0.2.1 — 2026-09-13

### Bug Fixes
- **api:** clone and sync private repositories with the source host credentials

## v0.2.0 — 2026-09-13

### Features
- **api:** modular api/v1 with configuration, flow, branch-aware release and resilient sync

### Style
- ruff format api services and tests

### Chores
- strip comments from source, configs and workflows; nextCookies last

## v0.1.2 — 2026-09-12

## v0.1.1 — 2026-09-12

### Features
- **release:** --component on the CLI, MCP and API
- **api:** apps by git url in workspaces, init from templates, push, per-request source credentials, --reload
- **api:** JSON API over the core — projects registry, git-flow, commits, branches, tags, release and deploy

### Chores
- **platform:** declare web and api release components
