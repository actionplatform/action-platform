# The web app

Everything the CLI does, from a browser, for a team. The web app is a client of the API: every page reads through it, every action goes through it, and the API decides what you may do. One section per screen, grouped like the sidebar: Workspace (Dashboard, Projects, Live, Templates, Registry), Governance (Approvals, Policies, Calendar) and Organization (Team, Connect, Settings). On a phone a bottom bar replaces the sidebar and follows where you are: inside an app its Overview, Releases, Deployments and Pipelines; inside a project Overview, Apps, Settings (with `project.manage`) and Team; elsewhere Organization, Projects, Dashboard, Live, Templates and Registry. Forms keep their main buttons in a bar pinned to the bottom of the screen.

Every confirmation is an in-app dialog; the UI is monochrome, and colour appears only on status badges.

## The model

```mermaid
flowchart LR
    O[Organization] --> M[members]
    O --> T[Team]
    O --> H[source hosts]
    O --> P1[Project]
    O --> P2[Project]
    M -.-> T
    T -.->|owns| P1
    P1 --> A1[App · repo]
    P1 --> A2[App · repo]
    P2 --> A3[App · repo]
    H -.->|token| A1
```

| Level | What it is | Owns |
|---|---|---|
| **Organization** | the tenant; the sidebar switches between the ones you belong to | members, teams, source hosts, projects, plugin settings |
| **Team** | a group of members (`platform`, `payments`) | projects — at most one team per project |
| **Project** | the apps that ship together (`orders-platform`) | apps |
| **App** | one git repository on a code host; the platform clones it when it needs the files and keeps nothing of its own | branches, releases, deployments, configuration |

## Sign-in

`/login` offers what the API is configured for:

- **Email and password** — always. The first account comes from the setup wizard, every other one from an invitation; public sign-up is closed.
- **Continue with Google** — on the login and invitation pages when the API has `AP_GOOGLE_CLIENT_ID` and `AP_GOOGLE_CLIENT_SECRET`. Google signs in an existing account (matched by its Google account, or by the verified email the first time, then linked) and creates one only for an email with a pending invitation; anyone else gets `no account for <email>: an owner has to invite you`. Before the first account exists it is refused: create that one with a password. The OAuth client's authorized redirect URI is `${PUBLIC_URL}/api/sign-in/google/callback`.
- **Forgot your password?** — under the form when the API has an SMTP server (`AP_SMTP_HOST`). `/forgot-password` takes an email and answers the same whether or not an account exists; an account with a password gets a link to `/reset-password`, valid 30 minutes. Setting the new password signs out every session of that account and revokes its API tokens, so the CLI and MCP servers signed in as it have to log in again. An account that has only ever used Google has no password to reset.

The variables are in [self-hosting › environment](start_self_hosting.md#environment), the errors in [troubleshooting › self-hosting](start_troubleshooting.md#self-hosting).

## First run: the setup wizard

`/setup` creates the first account and organization. Until an account exists it is open; afterwards it only serves the signed-in owner finishing the organization and source host steps, sends everyone else to `/login`, and sends a finished instance to `/projects`.

1. **API** — checks the API is reachable and configured.
2. **Admin** — the first account, after the **setup token** that proves you run the instance: `install.sh` prints it, and `action-platform-api setup token` in the API container prints it again ([self-hosting › first run](start_self_hosting.md#first-run)). Public sign-up stays closed afterwards.
3. **Organization** — name, slug, and the commit author name and email the platform uses for its own commits.
4. **Source hosts** — connect GitHub / GitLab / Bitbucket, or skip ([Connect → Git](#git)).

Running by hand instead of the compose files: the wizard prints the values the API must start with. Migrations and readiness are in [self-hosting](start_self_hosting.md).

## People

A person of the platform shows as their display name wherever they acted — who deployed, who cut a release, who invited; the email only when the account has none (Members lists both on purpose). An account on a code host — the author of a pull request or of a release published there — shows as its login on that host.

## Dashboard

Four tabs in the header: **Today**, **Overview**, **Delivery** and **Risk**; on a phone they scroll sideways. The tab, the period and the page of a table live in the URL (`/dashboard?tab=delivery&period=90`), so a link opens the same view. Owners, admins and maintainers open on Overview; a member whose highest team role is viewer, developer or deployer opens on Today. Anyone switches. Overview, Delivery and Risk have a **7 / 30 / 90 days** period in the header and compare it with the same number of days before.

Every figure covers only the projects you see: an owner or admin every project, a member the projects of their teams; a project without a team only an owner or admin. No figure is about one person.

### Today

The home of an organization: four counters — apps, deployments today (and how many verified or failed), CI runs today (and how many failed), releases this week; **Deployments in progress**, every deployment still `queued` or `running` with its environment, status and the time since it started, refreshed every few seconds while one is active; the latest events across every app — releases, deployments, CI runs, pull requests — each linking to its tab; **Needs attention**, the deployment and CI failures of the day; and **CI coverage**, how many apps read a CI. "Today" starts at the viewer's local midnight (the browser's time zone, kept in the `viewer_tz` cookie). Counters and events are read from the database and cached thirty seconds on the API; the deployments in progress are read on every request. A deploy the platform's worker runs itself (`run_by = "platform"`) writes its row when it ends, so it is not listed while it runs; one run by a CI shows once its run is synced.


### Overview

- Six figures, each with the change against the previous period: **Production deploys**; **Change failure rate**, failed or rolled-back deploys over every deploy; **Lead time (median)**, from the first commit of a release to its first deploy to prod; **Time to restore**, from a failed prod deploy to the next good one on the same scope; **Open critical and high vulns**, runtime dependencies in what prod runs; **Apps on the platform**, those with `platform.toml` out of all of them (no history yet, so no change shown).
- **Production deploys per week**, the last 12 weeks: succeeded against failed or rolled back.
- **Needs attention**: the oldest critical vulnerabilities past their deadline, releases stalled (the last stable tag older than 7 days with commits after it), apps without CI and apps not on the platform. Each links where it is fixed.
- **Project scorecard**, sorted by risk: health, apps, deploys, change failure rate, lead time, critical / high vulnerabilities and git-flow (the merged pull requests of the period whose branch follows git-flow and merged where the rules allow). *At risk*: a critical vulnerability past its deadline or more than 30% of changes failing. *Attention*: any critical or high open, more than 15% failing, a stalled release, or an app without CI or off the platform. *Healthy* otherwise.

### Delivery

- The four DORA metrics with their tier and the last 12 weeks: deploy frequency (Elite at least once a day, High at least once a week, Medium at least once a month), lead time for changes (Elite under a day, High under a week, Medium under 30 days), change failure rate (Elite up to 15%, High up to 30%, Medium up to 45%) and time to restore (Elite under an hour, High under a day, Medium under a week); anything else is Low.
- **Where lead time goes**: the median of each stage over the pull requests of the releases deployed to prod in the period — code to PR opened, PR waiting for review (none when merged without a review), CI and merge, merge to prod deploy.
- **Release cadence**: a dot per stable release of each project in the last 12 weeks.
- **CI health** per app: success rate and median duration of the finished runs in the period, how many times the default branch turned red, and the open pull requests.

### Risk

- Vulnerabilities open in prod by severity (runtime dependencies of the release each production scope runs).
- **Fix deadline (SLA)**: critical in 7 days, high in 30. Fixed means the tag with the fix is deployed to prod, as on the project's [Security](#the-project-page) tab. How many fixed in the period met it, how many are open and how many are past it; the age of the open ones in 0–7, 8–30, 31–90 and 90+ days.
- **Critical and high in prod**: app, package and version, severity, days open and state — *Fix with AI running*, *PR open*, *Fixed on master, awaiting release* or *Overdue*. Package and version show for developers and above on the project's team; a viewer sees the counts and the deadlines without them.
- **Process and governance**: apps on the platform, protected default branch, conventional commits, apps with CI, prod deploys made from a release tag, and merged pull requests with an approval. Owners and admins also get **Governance by team**, the same figures per team.

Lead time, its stages and the pull requests with review come from the review data each sync reads from the code host (GitHub, GitLab, Bitbucket): when each pull request's first commit was written, when someone other than its author first reviewed it and whether anyone approved it. Until a pull request merged in the period has been read, those figures say *Collecting since* and the date the platform started collecting, never a number.
## Projects

The organization's projects: search, sort, **Import** ([Import](#import)) and **New project**. A card shows the project's apps and team, with a menu to open the project, assign a team, move its apps, archive or reactivate it, or delete it; the list holds only the projects you can see. **New project** picks the team that owns it: an owner or admin picks any team or none, a member only a team they maintain. A member in no team sees *You are not in a team yet* instead of the list. A project being torn down on the cloud says *Tearing down* until it is gone.

### The project page

Tabs: **Apps**, **Security**, **Context** (the project's Markdown notes: the entries agents and people keep about the project, with search and tags, as on an app's [Context](#context) tab) and the [Dashboard](#dashboard)'s **Overview**, **Delivery** and **Risk** over this project alone (`/projects/<id>/insights?tab=risk&period=30`).

*Owned by team X* names the team that owns the project; a project with no team tells an owner or admin to assign one. A table of the project's apps: name, type, language, branch, version and repository, with a remove action per row for who may manage the project. Buttons follow your permissions on this project, which come from your role in its team. The header has **Adoption**, which opens the install pull requests for many apps at once ([Adoption](#adoption)), **Settings** and **New app**, which opens the wizard; the New app page also takes a git URL under *Add an existing repository*.

**Move apps…** in a card's menu shows when the project has apps, you may manage it and at least one other project you manage exists. The dialog, *Move apps out of <project>*, lists the project's apps as checkboxes and a **Target project** select; **Move app** (**Move N apps** for several) moves them all or none ([Moving an app](#moving-an-app)), shows a refusal in the dialog and refreshes the list.

**Settings** (`project.manage`) has the **Owning team** panel (**Assign to team** or **Change team**), the project's **Live** sharing ([Live](#live)) and **Agent sessions** visibility ([Sessions](#sessions) of the app page) panels, and **Danger zone**, with **Delete project** ([Deleting](#deleting)). A project's menu on the list also archives it with every app inside, or reactivates it; the list filters **Active and archived** and **Archived**. An archived app or project leaves the dashboard figures, security counts, scans, scheduled jobs and CI-driven actions; its history stays.

### Creating an app

```mermaid
flowchart LR
    C[Catalog card] -->|type · stack · template| S4
    N[New app] --> S1[Type] --> S2[Stack] --> S3[Template] --> S4[Configure] --> S5[Review] --> G["generate → push"]
    G -->|push on| R[remote repo]
    G --> Page[app page]
```

1. **Type** — every type the catalog's templates use (web, static, worker, job, automation, library, cli, mobile, desktop, docs, plugin, empty), each with its description
2. **Stack** — filtered by type
3. **Template** — `Default` marks the stack's default; custom templates carry their source name
4. **Configure** — name, description, project, source host and repository owner, licence (None by default: no `LICENSE`; MIT or Apache 2.0) and visibility (Private by default); CI provider, Docker overlay
5. **Review** — summary, visibility and licence, plus the equivalent `action-platform init …` command

The author in the manifest and the licence is the organization's commit identity (Settings → General), left empty while the organization has not set one.

*Create project* generates the app, creates the repository on the code host, pushes `main` and registers it — an app always lives on a code host, so the wizard needs a connected one. A template card under **Templates** opens the wizard at *Configure* with the first three steps filled in.

### Adding an existing repository

A git URL. With a `platform.toml` the app is registered as it is. Without one, the platform offers to install it: pick the type and the CI — **Detect from the repository** (the default) takes the CI the repository already runs, the same rules as [`install`](use_adopting.md), and a repository with two of them asks for one. When the installer found a CI in the repository or has a warning (a second CI next to an existing one), it shows them before anything else, with the stages to paste into a kept `Jenkinsfile`; **Open configuration** goes on. The app opens on **Settings › Deploy** with `platform.toml`, the quality config, the CI files and the hooks as **pending edits** — nothing pushed yet. **Commit changes** puts them on a `chore/<code>` branch with a pull request; **Discard changes** drops them. Pending edits live on the platform, not in a clone: they survive restarts and are applied on top of a fresh clone whenever the app's files are needed. Each edit remembers the version of the file it was made on: when the branch has changed that file since, the edit is merged into the new version instead of overwriting it, and a change that touches the same lines is refused with the files named — discard the pending edits and apply the change again. Starting a branch keeps the pending edits: the branch starts from the latest base and the edits stay pending on it.

### Adoption

**Adoption** on the project page lists every app with where it stands — *not checked*, *no platform.toml*, *install PR #N open* with a link to it, *installed*, or *failed* with the reason — and the language, CI and version the last run found. Pick the apps (the ones not installed and without an open install pull request are picked already), the type, the CI (detected by default) and the language (detected by default, fixtures and tests not counted; *shell* and *No language* install without the quality config), then **Install selected**. A job on the worker clones each repository and shows its plan: the files it creates and the ones it keeps, the CI it detected, the version `LAST_VERSION` starts at and where it comes from (a release tag, a manifest, the CHANGELOG, or an existing `LAST_VERSION`), and the branch it would use. **Open N pull requests** asks to confirm, then commits the files on `chore/platform` from the base branch (`develop` when the repository has one, else the default branch) and opens one pull request per repository; each app moves to that branch, as after **Commit changes**.

Each app runs on its own: one that fails — archived, no permission to push, a language the platform cannot detect, a `chore/platform` branch that already exists with no install pull request — is reported with the reason and the others go on. Running it again opens nothing twice: an app whose base branch has `platform.toml` is *installed*, one with its install pull request still open is skipped. An installed app sits under **Already on the platform** with the type, language and CI its `platform.toml` declares; select it to change them: a setting that differs makes its plan a *settings change*, listing each change (old → new) and the CI and quality files the new settings add, and its pull request commits `chore(platform): update the platform settings`, rewriting only those keys of `[project]` and never overwriting a file. An install pull request the code host reports merged reads as *installed* once the app's activity is imported; a closed one reads as *no platform.toml* again (*installed*, for a settings pull request). Any member sees the list; previewing and opening pull requests need `project.manage`.

## Live

What Action Studio does on your team's machines, as it happens: **Tasks**, **Routines** and **Machines**, with a project picker when you reach several. A badge shows whether the page follows the live stream or polls. Studio publishes with `action-platform live push` ([CLI](use_cli.md#live)); nothing here starts a task.

- **Tasks**: a list filtered **All**, **Running**, **Done** or **Failed**, and the selected task beside it with its stages, its **steps** and its log. A step is one action the agent plans or takes — its title, status (*Pending*, *Needs approval*, *Running*, *Done*, *Failed*, *Refused*), its effect (*Read*, *Local*, *External reversible*; an irreversible external one is marked) and, expanded, its tool, output, error and log lines. Steps change as the task runs.
- **Routines**: the scheduled autonomous tasks, created and edited in Studio, with the runs of each.
- **Machines**: the computers running Studio with Live on; a routine only runs while its machine is online.

A project shares its Live activity only when it is switched on in the project's **Settings**, with who sees it (the person who published, the team, the project or the whole organization) and how much (status only, or the log lines too). With sharing off the pages say that nothing is shared and, for `project.manage`, link to the setting. The rules are under [Live visibility](use_api.md#live-visibility).

## Registry

The Registry page lists the skills, plugins and assets the organization publishes ([the hub](concept_hub.md)). Tabs split them by kind with a count each; the toolbar filters by scope and target, searches by text and sorts. A card shows the item, its newest version, its quality score and the targets it declares.

An item opens to its versions, each with its score, size and whether it was yanked, and to the install panel: pick a target and the platform shows the plan before anything is written. **Publish** takes a kind, a package and a changelog, runs the quality rules the platform applies on upload and shows the report; a package under the minimum score is refused with each finding and its fix. **Lint** checks a package the same way without publishing, and its guide lists the rules.

## The app page

The header carries the name, the branch, **Last synced** and **Sync** (or **Push to remote** while there is none). Tabs: Overview, Releases, Scopes, Deployments, Pipelines, Services, Sessions, Context, Settings — the path of a change, from its branch to where it runs. The old CI address redirects to Pipelines and the old Activity address to Overview. The header's **More actions** menu moves the app to another project, archives or reactivates it (`project.manage`) and opens its repository.

### Overview

Branch, version, latest tag and deploy target on top; below, the operational column — **Repository health** (git-flow health of the branch and its commits; when the audit finds problems, **Copy fix prompt** hands any coding agent a brief to fix them and audit again), the **current branch** card and **Recent activity** — and a side column with **Readiness**, **Ownership**, **Dependencies** and source and automation. One column on a phone.

- **Recent activity** merges the app's latest deployment events (starts, approvals, rollbacks, results) and releases, newest first, three at most; **Deployments** links to the full history.
- **Readiness** says whether the code host enforces git-flow for the app — **Active**, **Partly active**, **Drifted**, **Pending**, **Not active** with the host's reason, or **Not enforced** — with a link to Settings; the deploy actions the project's approval policy holds and how many approvals each needs, or **Not required**; and the enabled freezes that reach the app and have not ended, in the organization's time zone; one on now reads **On now**, and people who may deploy get **Request approval**, which opens the deploy page (only a hotfix release passes a freeze, after an approval).
- **Ownership** names the project's team, or says none owns it, with **Assign a team** for `project.manage`.
- **Dependencies** lists the services `platform.toml` declares, with their provider.

A section whose source cannot be read is left out rather than shown empty.

The current branch card shows the latest imported CI run on the branch the app is on, with its status and a link to the run on the CI server (or **Connect CI** when the app reads none), **Run CI** to start the job on a branch or tag — a `workflow_dispatch`, a GitLab pipeline, a Bitbucket pipeline or a Jenkins build; the run shows after the next sync — and **Open pull request**. That button is enabled only when your role can work on the branch (`app.flow`), the app has a remote, the branch is a `<kind>/<code>` one with commits beyond its base, the tree is clean and no pull request from it is open; otherwise the card says which of these stops it, or links the open pull request. **Change branch** opens the same page to switch branch or start a new one.

**Open pull request** opens its own page: the branch the app is on (switch, or **New branch** for a `<kind>/<code>` one), **Prepare** audits git-flow and drafts the title and body from the commits, **Open pull request** confirms and opens it on the host; Overview then shows a banner with the link to review and merge.

When the app has a change run (an overlay or pending changes applied from Settings → Deploy), Overview shows the latest one: its title, Automatic or Manual, the branch and base, its status, and the timeline Issue → Branch → Commit → Pull request → CI → Merged, then Release and Deploy when the run asked for them, each step done, current, skipped or where it stopped with the reason; links to the issue and the pull request. The card refreshes every ten seconds while the run goes on. A run whose pull request is open (Manual) or was left open by a gate (Automatic) shows **Merge**: it reads the merge plan first, lists its problems and stays disabled until the plan is ok, and needs `app.release` (otherwise it says so). Once a run without a release is merged, **Release** and **Deploy** link to those pages.

With a `develop` branch, the git-flow health card also says **develop behind main: N commits** with their subjects (or that `develop` holds every commit of the stable branch), and, for a role with `app.release`, **Sync develop**: it lists what the code host's compare shows on the stable branch and not on `develop`, then queues the job that opens the `chore/sync-…` pull request into `develop`; it cannot be confirmed while nothing is missing or a back-merge is already open. While a back-merge is open, Overview shows a banner — **back-merge waiting on CI · PR #N** or **back-merge pending: <reason> · PR #N** — with a link to the pull request. See [Keeping develop in sync](concept_git_flow.md#keeping-develop-in-sync).

### Sync

Reads the app again from its code host, without a clone. Without host access it reads only the branches and tags (`git ls-remote`). A branch deleted on the remote (its pull request merged) sends the app back to the default branch. Releases and pull requests are then copied from the code host in the background, so they may take a moment to appear.

### Releases

The tab lists the app's releases — version, tag, CI, author, commit, published — ten per page, paged on the API, with the page size to choose (10, 25, 50, 100); a row's menu opens **Timeline & readiness** — the readiness checks per stage with what failed and how to fix it, a **Re-check** button and, on a blocked stage, **Copy prompt** (a brief for any coding agent: the failed checks with their fixes, how to apply them through the platform's tools and how to re-check), then the pull requests merged since the previous tag, the release, the CI runs on the tag and the deployments that shipped it —, opens the release on the host, copies the tag or the SHA, shows the changelog. The CI column is the newest imported run on the tag, the version or the release commit, among the app's latest hundred runs; a release with none shows a dash. Readiness runs on the worker right after the release is cut; it looks at configuration, manifests, credentials, permissions and the destination's state and builds nothing — see [deployments › readiness](concept_deployments.md#readiness). **New release** opens its own page: Branch and Version (Patch / Minor / Major as a switch, the resulting version under each), Name and Markdown notes (they go into `CHANGELOG.md` and the release on the code host); a strip shows current → next, tag and kind. **Preview changelog** is the dry run; **Create X.Y.Z** asks to confirm (a Major asks twice) and shows the **release log** while the worker bumps, tags, pushes and publishes.

Refused when the tag exists, the branch is not on the remote, the tree is dirty or the branch policy fails. Off `main`/`master` it is an `-rc.N` pre-release. The model: [releases](concept_releases.md).

### Deployments

The tab lists the platform's deploys and tear-downs — status, stage, type, version, duration, who, when — ten per page, paged on the API. A row (or *View details* in its menu) opens the deployment's own page, `…/deployments/<id>`: status, stage, type, version linked to its release, who, started, finished, duration, attempts; the failure with its log; the endpoint with copy and open; each target's result and error; the **CI run** the deploy dispatched, found by the link in the result or by the version it shipped for that stage within the deploy's time — the same view as a [pipeline](#pipelines) run: stage graph, per-stage log, live console; the **platform log**, following the worker line by line while it runs; the deployment output as JSON — and **Redeploy** for who may deploy (`app.release`). *Deployments* above the page goes back to the list. What arrived at every target of the app, whoever shipped it, is in `GET /api/v1/projects/{p}/apps/{a}/deployments`, `action-platform deployments` and the `list_deployments` tool.

**New deployment** opens its own page: Release (with its shape — candidate, stable, hotfix) and Scope (with its criticality and what it accepts), a strip with target · release · scope · version, and the **readiness** of that release for that scope — *ready*, *blocked* with the failing checks and their fixes, or *not checked yet* — then **Run preflight** (checks only) → **Deploy to `<scope>`**. A blocked release does not deploy until *Deploy anyway* is ticked with a reason — shown only to a maintainer, an admin or an owner, and kept on the deployment's page; the API refuses it the same way (`409`) without `force`. The job runs on the worker and the row lands in the list at once; the form shows the **deploy log** as the worker writes it — `sam build`, `sam deploy`, the core's steps, or for a dispatched Jenkins target the queue item, the build number, each pipeline stage and the result — and keeps it after the run ends. One deploy at a time per scope: the button waits while one is live. A failure shows a compact alert with *View logs* and *Copy error*. Every deployment ships a release — a tag, never a branch. The model: [deployments](concept_deployments.md).

### Pipelines

Every pipeline of the app, read live from its CI with the platform's own credential — no member needs an account on the CI server. The jobs are the app's CI job (the app's Settings → CI) and each job or workflow a deploy target runs on the same CI (`job` or `workflow` on a `[[deploy.targets]]` entry); their latest runs are listed together, newest first — status, run, job (CI or CD), ref, trigger, started, duration — filtered by **Job** and **Status** in the URL (`?job=&status=`). A row opens the run page:

- the header: status, ref, commit, start, duration, who or what started it, the queue's reason while it waits, and the input it waits on, if any (shown only: the platform does not answer it);
- **Stages**, parallel branches stacked under the stage they run in; selecting one scopes the log to it;
- **Log**: the console with its colours, followed live while the run goes (read by offset every two seconds), with search (*Only matching*), *Timestamps* when the CI writes them, *Follow* and **Download** of the whole console. One read answers at most 256 KB, the newest end kept; the download streams the rest;
- **Tests**: totals and the failures, each with its message and stack trace;
- **Artifacts**: the files the run archived, downloaded through the platform;
- **Parameters and changes**: the run's parameters and the commits it built, linked to the repository.

A part the CI cannot answer is not shown. Logs, tests and artifacts are passed through, never stored; known secret shapes (tokens, keys, `Authorization` headers) are masked on the way, on top of what the CI masks.

A failed run carries **Copy prompt** and, when the organization enabled AI (Settings → AI) and you have `app.flow`, **Fix with AI**, or why it is unavailable: see [Fix with AI](#fix-with-ai).

### Fix with AI

The organization's AI agent works on what the platform cannot fix by itself: a failed pipeline run, and on the project's Security tab every open finding of an app with a branch, next to **Open fix PR**. When the app already has an open fix pull request the button reads **Fix with AI on PR #N** and the run goes on that pull request's branch (CI mode only: it commits there, opens no issue, branch or pull request, and that pull request's CI decides); otherwise it works on the app's vulnerabilities and opens its own pull request. Where it cannot run, the panel says why: the risk is accepted, the finding sits in a scope with no branch, or AI is off. The button needs `app.flow` and AI on with a key under Settings → AI; when it cannot be offered, its place says why (AI off, no key, the settings could not be read, or sandbox mode with no ready sandbox) with a link to Settings → AI.

Settings → AI → **Fix with AI mode** decides how it runs:

- **CI** (default): the agent starts from the same brief **Copy prompt** gives and reads and writes the app's files through the code host; nothing runs on the platform. The platform opens an issue, commits on `bugfix/<issue>-<slug>` and opens a draft pull request labelled `ai-fix`. The app's CI tests it: green marks it ready for review; red gives the agent the failed checks' log and its change for another attempt on the same branch, 3 in all, after which the run fails and the pull request stays a draft; no CI check reported in time, or an app without CI, leaves it **Unverified**, a draft that says it was not tested. A security fix that needs a lockfile regenerated is refused and pointed to **Open fix PR**, unless it runs on the app's open fix pull request, which already holds the lockfile change. In sandbox mode a run on an existing pull request is refused, since sandbox mode opens its own.
- **Sandbox** (offered only while a worker's sandbox is ready; Settings → AI shows its status, why it is unavailable, and what its commands reach: in a container, build, test and lint run with no network while install and relock reach the open network — the platform ships no egress allowlist; in process isolation nothing is network-isolated): the agent edits the app's files and runs only the app's own install, build, test and lint commands and its package manager's relock in a sandbox on the platform's worker; the platform runs the app's tests itself and opens a pull request on a `bugfix/<date>-ai-…` branch only when they pass, otherwise the dialog says why, with the test output.

The dialog shows the run's timeline — Analyzing → PR #N opened (Working on PR #N when it runs on an existing one) → CI running → Attempt N → Ready for review / Failed / Unverified — follows the agent's log live and has **Stop** (a run waiting on CI ends at once, its draft kept). Starting again on the same finding or run while one is active opens that run. **Transcript** opens `…/apps/<app>/ai-fix/<job>`: the mode, model, branch, issue, timeline, turns and tokens, and every model turn and tool call with secrets masked. The platform never merges or deploys what it opens, and the tokens count against the organization's monthly AI limit.

### Sessions

The coding agents registered on the app, as [agent sessions](concept_agent_sessions.md): a list on the left (open ones first), the selected session on the right with its status, provider, model, issue, branch, summary and a timeline of what it recorded — branches, commits, pull requests, CI runs, test results and notes — kept live while the session runs. Notes the session proposed from its closing summary show above its timeline, each with **Review** (edit, then save into the context) and **Discard**. The project's **Settings** panel decides who sees the sessions: everyone who sees the project, its maintainers, or the person who opened each one plus maintainers. Sessions are opened by the CLI hooks and the MCP tools (`action-platform agent-sessions`), not from this page.

### Context

The Markdown notes kept on the app — what a person or an agent should know before touching it. Search by text, filter by tag, open, create, edit and delete an entry (a body is at most 8 KB; tags are up to ten lowercase words). Entries are in the briefs the platform hands to coding agents under *Team context*. Reading takes access to the app; creating and editing take `app.configure`, deleting also the maintainer role. Notes proposed by agent sessions wait in **Proposed entries** above the list until someone reviews and saves them or discards them.

### Settings

One page with four tabs at the top — **Git** (`?tab=git`), **Deploy** (`?tab=deploy`), **CI** (`?tab=ci`) and **Danger zone** (`?tab=danger`) — and no sub-menu in the sidebar.

- **Git**: **Repository** (the remote repository, how releases are named, the source host whose token pushes and opens pull requests; only `project.manage` changes it), **Branch protection** (whether the code host enforces git-flow — **Default** follows the organization, **On**, **Off**; `app.configure` turns it on, and turning it off — **Off**, or **Default** when the organization's default is off — takes `project.manage`, so for anyone else those options are disabled — the protected branches, the required checks, who may still push, and each rule as *Enforced by the host*, *Required check* or *Not active* with the reason; **Apply now** queues a job that applies the rules and shows the result when it finishes, **Check host** reads them again; when nothing can be applied, the reason comes with the action that fixes it — connect or create the GitHub App, install it on the repository's owner, or review its permissions on GitHub; see [git-flow on the code host](concept_git_flow.md#enforced-on-the-code-host)).
- **Deploy**: **Runtime** shows the app's language, its current runtime (`[project] runtime` in platform.toml), the version the repository declares (`.python-version`, `requires-python`, `.nvmrc`, `engines.node`, …) and a status — OK, Not set, Mismatch (the repository needs a newer version), Unsupported (a deploy target does not run it) or Deprecating (within 180 days of the runtime's deprecation date) — with what failed and how to fix it. With `app.configure`, pick another runtime (the deploy targets' runtimes with their deprecation dates, or any value when no target lists them) and Automatic or Manual: a change run takes platform.toml and the files the targets pin it in (a SAM template's `Runtime:`, amplify.yml's `nvm use`) to the repository through a pull request. **Deploy targets** lists every target of the app — name, kind, the scopes it serves (all of them when none is chosen), how it runs (the platform, or a CI workflow such as `GitHub Actions · deploy.yml`) and the state of its overlay (applied, pending changes, not applied, none). **Add target** takes a kind from the plugins the organization connected (one that is not connected is disabled and says where to connect it), a name, scopes and a runner, and applies the kind's overlay when it has one; **Edit** reuses the dialog and **Remove** asks first. The first extra target turns `[deploy] target` into `[[deploy.targets]]` with the same behaviour; the change is saved to the platform's configuration and reaches the repository through **Export to repository** and the commit bar. Two platform targets of one kind cannot serve the same scope. **Deploy target** (shown while the app has at most one target) picks a cloud overlay for the app's type and language and applies it — the files become pending changes and `[deploy] target` is recorded; it is a form with a summary strip and a confirmation. **Services** lists the app's services (`action-platform service add` adds one on the CLI). **Configuration** edits `platform.toml` as the platform keeps it; **Export** writes the mirror into the repository. Pending changes are committed from the bar on top to a `chore/<code>` branch with a pull request (**Commit changes**), applied as a change run (**Apply changes**), or discarded (**Discard changes**). **Apply overlay** on a target whose overlay is not applied, and **Apply changes**, open the same dialog with an **Automatic** / **Manual** switch that starts on the organization's default (Settings → Git rules). Both start a run that opens an issue, commits on `chore/<issue>-<slug>` from the git-flow base through the code host's API (with `platform.toml` when the repository's copy differs), audits git-flow and opens the pull request. **Manual** (**Commit and open PR**) stops there; merge it from Overview. **Automatic** (**Apply and merge**) waits on the pull request's CI and merges it once CI is green, the reviews are in and git-flow passes, and with **Then release (patch)** cuts a patch release from the base and, when a scope is picked, deploys it there once its readiness passes; a gate that refuses stops the run at that step with the reason and leaves the pull request open. Starting needs `app.configure` and `app.flow`; Automatic and the release also need `app.release`, and the button is disabled with the reason otherwise. Pending deletions cannot go through a run (the code host's API writes files but deletes none): use **Commit changes**.
- **CI**: the runner — a **CI server** the organization connected under Connect → Pipelines (Jenkins), or the one embedded in the source host (GitHub Actions, GitLab CI, Bitbucket Pipelines, with the host's own token) — and the **job**: the path in the Jenkins URL (`team/app`, `team/app/main` for a multibranch branch), a workflow file such as `ci.yml` for GitHub Actions (empty means every workflow), nothing for GitLab and Bitbucket. Only `app.configure` saves it.
- **Danger zone**: deleting the app, for who may manage the project ([Deleting](#deleting)).

### Scopes

A deploy always lands on a **scope**: a named destination of the app with a kind (`web`, `job`, `worker`, `static`, `library`) and a criticality (`test`, `low`, `medium`, `high`, `critical`). No scope, no deploy — an app starts with none. The page lists the app's scopes — name, kind, criticality, what each accepts; **New scope** opens its own page: Name, Kind, Criticality (a switch with the definition of each level). A scope's menu edits or deletes it (refused while a deploy to it is running). Criticality decides which releases a scope takes: `test` and `low` take candidates, stable and hotfix releases; `medium` and above take stable and hotfix. Where the release goes — target, region, credentials — stays in Settings › Deploy. A scope can declare a **health check**: an `http(s)` URL (`PUT .../scopes/{name}/health-check`, needs `project.manage`) the platform probes every five minutes. 5xx or no answer is *down*, a 4xx or an answer slower than 3 seconds is *degraded*, any other answer is *healthy*; a scope without a check is *unknown*, never inferred from its deployments. The Overview shows each scope's state and the time of its last check in **Live health**. The model: [scopes](concept_scopes.md).

### Services

What the platform runs for the app. Each service the platform offers has a switch (`app.configure`); enabling one records it under `[services]` in platform.toml. Disabling **Secrets** is refused while the app still has a secret.

With Secrets on, three tabs:

- **Secrets**: the name of each secret, its version and its state in every scope (`applied`, `pending`, `failed`; a failure shows the backend's reason). The value is never shown. **New secret** takes a name, a write-only value and one or several of the app's scopes; the value goes straight to the organization's default connection (Connect > Secrets). **Update value** writes a new version and sets the scopes again (a scope left out loses its value); **Retry** writes a failed scope again; **Delete** removes the value from every scope, and a scope the backend refuses keeps the secret until it is deleted again.
- **Runtime tokens**: each reads the app's secrets in one scope, read-only. **New token** takes the scope, an optional name, an optional expiry in days and optional allowed networks (CIDRs); the token is shown once, with `AP_RUNTIME_TOKEN` and `AP_API_URL` ready to copy. The list shows the state, when and from which address each was last used, and the expiry; **Revoke** ends one for good.
- **Access log**: every write, newest first (`secrets.audit` only).

The tabs take `secrets.view` (a viewer does not see them); **New secret**, **Update value** and **Retry** take `secrets.write`, plus `app.release` for a scope of criticality `medium` or above; **Delete** takes `secrets.delete`; **New token** and **Revoke** take `secrets.token`.

### Moving an app

**Move to project…** in the app header's **More actions** (…) menu moves the app into another project of the same organization. It shows with `project.manage` on the app's project when at least one other project qualifies: the organization's other projects where you have `project.manage`, not being torn down. The dialog, *Move <app> to another project*, has a **Target project** select; **Move app** stays disabled until one is picked, says *Moving…* while it runs, shows the platform's refusal in the dialog, and on success opens the app under its new project (`/projects/<target>/apps/<app>`).

Only the project changes: the app keeps its id, registry id, scopes, deployments, releases, readiness, jobs and logs, vulnerability scans, CI link, code host, protection, adoption state and pending edits. Nothing is cloned and `platform.toml` is not checked. It needs `project.manage` on both projects — an owner or admin anywhere, a maintainer only between projects owned by teams they maintain — and both in one organization. The move shows in the app's activity (`GET …/activity`: *Moved from X to Y*, with who moved it). The app follows the target project's team: whoever cannot see that project no longer sees the app.

### Deleting

Deleting an app or a project removes it from the platform. The app's dialog first lists, under *Removing this app loses:*, what goes with it — its scopes, deployments, readiness checks, vulnerability scans, jobs and logs, CI link, code host, protection settings, adoption state and pending edits, each that it has — and warns, when the repository has no `platform.toml`, that *this app can't be registered again without installing the platform on the repository*; to reorganize without losing any of it, [move the app](#moving-an-app). The dialog asks for the name and offers:

- **Delete repository on GitHub** (GitLab, Bitbucket) — deleted on the host first; when the host refuses, nothing is removed and the dialog says why. Branches, tags, releases and pull requests go with it; it cannot be undone.
- **Also tear down `<target>`** (app) / **Delete stacks on the cloud** (project) — the stacks are deleted through the target first, then the app or project leaves the platform; a failure leaves it in place with the error on Deployments.

Which hosts can delete, and what a tear down does: [troubleshooting](start_troubleshooting.md#git-hosts) · [deployments](concept_deployments.md#leaving-the-cloud).

## Templates

The catalog: the official repository plus the ones the organization added under **Template repositories** (owners and admins; any git repository is one template, or a whole catalog with an `index.json`). A project card opens the wizard; a cloud card opens *Apply to app*. Sources and overlays: [templates](concept_templates.md).

## Import

**Import** (admins, from Projects) brings a GitHub organization, a GitLab group or a Bitbucket workspace — or the connected account's own repositories — in through a connected code host of that kind (a self-hosted GitLab through the host's base URL). Pick the host and the organization, group or workspace; the page lists what the token sees:

- **Projects** become projects and their repositories become the apps: GitHub Projects, GitLab subgroups (one project per subgroup, with the repositories directly in it) and Bitbucket projects.
- **Repositories** become one project each, or all go into one existing project.
- **Teams** become teams — GitHub teams and GitLab subgroups (their direct members) — their members already on the platform join them, and the ones invited join on accepting. Bitbucket Cloud's API does not list a workspace's groups, so a Bitbucket import offers no teams.
- **People** join at once when an account with their public email exists. Otherwise they are invited: by email when the host shows one — and when the API has `AP_SMTP_HOST` set, that email is sent, the same one an invitation from Members sends — else by their login on the host (never emailed: it has no address). Bitbucket never shows emails, and GitLab only a public one, so on those hosts most people are invited by login. A login invitation is accepted on its invitation page by signing in (or creating an account with any email) and then **Verify @login** on the host — the platform's OAuth app for that host proves the account is theirs. On GitHub, GitLab and Bitbucket the invitation is bound to the account's immutable id (GitHub and GitLab numeric id, Bitbucket uuid), not to the displayed name: someone who renames themselves to the invitee's name does not get in. Without that OAuth app on the platform there is nothing to verify with, so those people are listed as *No email* for you to invite by hand.
- **Roles** come from the host: each person shows their role there — GitHub organization owner, team maintainer or member; GitLab owner, maintainer or below; Bitbucket workspace owner or member — and the role they will get. The mapping above the list sets the platform role for each: `admin`, or a team role (`maintainer`, `deployer`, `developer`, `viewer`; all `developer` until you change it) that the person holds in the General team and in each imported team they are in; the selector on a person overrides it for them. People already in the organization keep their role. Imported projects no team took go to General.

Invitations carry the teams: a person invited by the import who accepts later — a day or a week after — joins the imported teams the host had them in. **Team → Members** lists each pending invitation with its email or `@login`, whether the email went out, its role and the teams waiting for it. Without `AP_SMTP_HOST` no email is sent and the link there is the way in.

The preview starts with what the host cannot provide (the emails, the teams) so nothing missing comes as a surprise.

Repositories already on the platform cannot be picked twice. On GitHub, teams and people need the GitHub App permission *Organization › Members (read)* or the `read:org` scope; the page says so when GitHub refuses. The import runs in the background and ends with what was created: projects, apps, teams, who joined, who was invited by email and by login, the teams waiting for each invitee, and what was skipped with the reason. When the repositories went into one project, **Open install pull requests for N repositories** leads to that project's [Adoption](#adoption); otherwise each imported project has its own.

## Approvals

Under **Governance** in the sidebar, with a badge counting the pending requests you may decide now, read from `GET /api/v1/approvals/counts` rather than the whole list. Two tabs, each with its count: **Pending** and **History** (approved, rejected, expired, cancelled). The list holds the requests you may decide and the ones you made, on projects you reach, plus team changes on no project; each row shows the title, the kind (Deploy, Rollback, Release, Merge, Team membership, App settings), a one-line summary of what it holds (a release's versions and branch, a pull request's number and branches, the kind of team or settings change), who asked (an agent session is named after the person who owns it), when, and how many approvals it has.

A request opens on its own page, `/approvals/<id>` — the link the approval e-mails carry. Every request shows its project and the project's team (a team change on no project shows the team instead), the app, who asked and when, when it expires, whether the e-mail went out, the policy it opened with, each approver with the rule that made them one and their answer, and every decision with its note. Then what the approvers were shown, by kind:

- **Deploy** and **rollback**: the scope and its criticality, the version, tag and commit, what runs on the scope now, the readiness checks and the dry run.
- **Release**: the current and next version, stable or pre-release, the branch, the commit it is at, and the dry run's changelog and steps.
- **Merge**: the pull request's number (linking to the code host), its head and base branches, the head commit, the merge method, and the problems the dry run found.
- **Team membership**: the member and the team, or the project, with the team role or the owning team before and after.
- **App settings**: the app and the scope or deploy target, with the value before and after key by key and the changed keys highlighted; branch protection reads on, off or the organization default.

Once an approved release, merge, team or settings change has run, an **Outcome** panel says whether it is running, ran (the version released, the merge commit, applied as shown) or failed, with the error. **Approve** and **Reject** take an optional note; they show only to someone who may decide the request, and anyone else reads why not (not an approver, the requester while another approver exists, already decided). A decided, expired or cancelled request shows its outcome and reason. See [approvals](concept_approvals.md).

A deploy that waits for an approval opens its deployment page with **Waiting for approval** and a link to the request. A change the policy holds shows **Waiting for approval** with **Open the request** in place of a success message, and nothing changes until it is approved: adding a member to a team, changing their team role or removing them, assigning or unassigning a project's team, creating, editing or deleting a scope, adding, editing or removing a deploy target, setting branch protection, and creating a release (its dry run runs first, for the approvers).

## Policies

Under **Governance**. **Applies to** picks the organization's policy (every project without its own) or one project. A project that follows the organization's policy gets its own on its first save; **Delete override** (confirmed on the page) sends it back to the organization's. A project's policy can only make the organization's stricter: on a project, an action or rule the organization's policy holds stays on with **Set by the organization policy**, **Fewer approvals** stops at the organization's number, **Add approver** offers only the roles and members the organization's row reaches, and the fields of a stored override that would relax it are listed as not applied.

One row per action — deploy to critical, to high and medium, and to test and low scopes, rollback, release, merge to the default branch, team membership changes, app settings changes — each with a switch, its approvers as chips (the team roles `maintainer`, `deployer`, `developer` and named members, added from **Add approver** and removed with the cross), the approvals it needs (1 to 3), how long a request stays open, and who it resolves to on each project that follows the policy, with the warnings: no approver selected, a role nobody in the team holds, a named member outside the team, more approvals needed than people, a project with no team escalating to the owners and admins. The platform holds every one of these actions for an approval when its row is on.

**Rules**: e-mail the approvers when a request opens, and the requester cannot approve their own request unless they are its only approver; the escalation rule is stated below them. A change shows **Unsaved changes** and its preview is recomputed on the page from the team and the escalation the preview returned; **Save** applies it to new requests (open ones keep the policy they opened with), **Discard** goes back. Without the right to change the policy (owners and admins for the organization's, managing the project for a project's) the page is read only. See [approvals](concept_approvals.md).

## Calendar

Under **Governance** in the sidebar. A month, Monday first, in the organization's time zone (Settings → General → **Time zone**), with previous, next and **Today**:

- **Deploys**: a bar per app on each day with the number of production deploys that day (scopes of criticality high or critical), from the deployment records of the projects you reach; the **App** selector above the grid (search by name) filters to one app, **All apps** shows them all.
- **Freezes**: a red band per freeze on each day it covers — `from 18:00`, `all day`, `until 08:00`. A day whose deploys ran inside a freeze that is on now carries an alert icon.
- **Day panel**: click a day for the freezes on it, how many of its deploys a freeze would have held, and the deploys per app with the count and the last version.
- **Freezes list**: each freeze with when it holds and what it reaches, and a switch to turn it on or off. **New freeze** opens the form in place of the day panel, beside the month (under it on a small screen) (name, from, to, once or every week, scope criticalities, apps, and every project or one project). An organization-wide freeze takes owner or admin; a project's freeze takes owner, admin or the maintainer of the team that owns it; everyone else reads. See [freezes](concept_freezes.md).

## Team

Four pages — on a phone, four tabs: Members, Teams, Access, Sessions.

### Teams

Members (organization members only) and the projects the team owns that you can see; a project belongs to at most one team, assigned here or from the project card. A member's permissions on a project are their role in the team that owns it; a project outside their teams, or with no team, does not exist for a member (404 on every surface) — owners and admins see every project. Deleting a team leaves its projects without one, so only owners and admins see them until one is assigned. Each member of a team holds a team role (`maintainer`, `deployer`, `developer` or `viewer`); the team page lists each member with a role select that owners, admins and the team's maintainers can change (`team.manage`), as they can add and remove members (also `PUT /api/v1/teams/{id}/members/{user}` or the MCP tool `teams_members_update`); creating, renaming and deleting teams is `org.manage`.

### Members

People, organization roles (`owner`, `admin`, `member`), each person's teams with their role in each, and invitations. E-mail addresses show for owners and admins, for your own row, and for the members of a team you maintain; anyone else's reads *Hidden*, and the column is left out when no one else's is shown. An invitation carries the organization role and, for a `member`, at least one team with a role in each (the invite dialog asks for them), which the person is seated in on accepting; one made with only a team role joins the General team with it. **Add member** creates the account with a password you hand over; for an e-mail that already has an account it creates an invitation instead (emailed when SMTP is set up, otherwise the dialog shows its link), and the person joins only by accepting it; **Copy invite link** produces a link (valid 7 days, bound to the email). When the API has `AP_SMTP_HOST` set it also emails the person: the organization, who invited them, the role, the expiry and the link to `/invite/<id>`, plus a line that they can accept with Google when *Continue with Google* is configured; the dialog says whether the email went out, and still shows the link to share by hand. Without `AP_SMTP_HOST` nothing is sent and the link is all there is. Pending invitations show the email as *Sent* or *Not sent* with the reason (a failed send never fails the invitation), and **Resend** sends it again — same invitation and link, expiry renewed to 7 days from now. Login invitations are not emailed. The roles table is on this page; the rules in [access control](concept_access_control.md).

### Access

The **Access** page of Team (`org.manage` only; a member without it lands on Members) manages what members may do on the organization's GitHub (through the GitHub connection under Connect → Git) and on the services the plugins own, through [service access](concept_service_access.md). Read from each service on every load:

- **Per service** — readable or not (a failure shows the plugin's error as it came; when it asks to connect something, a link opens Connect, where Git is connected), whether it is imported, the grants it holds against the grants the mapping wants, the drift a sync would close, members without an account, accounts that belong to no member, and the levels of each resource kind.
- **Who has access** — by person (email: accounts, teams, live grants, drift) or by service (every account and the member it belongs to).
- **Change access** — sync, grant, revoke and offboard (optionally removing the person from the organization too). Each first runs as a dry run and shows the plan, a change per row with its status, refused ones highlighted with the reason; **Apply** asks for a confirmation and runs it for real, then shows what was applied or failed. A sync of a service not yet imported only imports it and changes nothing there. Linking members to accounts that are not their email (`links`) is not on the page.

### Sessions

Everything signed in as you (also the key icon next to your name): API tokens across organizations — scope, reach, the programs using them, last used, expiry — and browser sessions, each revocable at once. **New token** creates a bearer token for a machine with no browser to approve a login: a name, the scopes your role allows and the reach (one organization or all, optionally one project or app); it is shown once, valid 90 days (30 with Admin), and goes to `action-platform login <url> --token` or `AP_TOKEN`.

The **Password** card changes your own password: the current one and a new one of at least 8 characters, typed twice. A wrong current password changes nothing. This browser stays signed in; every other browser session ends and every API token of yours is revoked, so the CLI and the MCP servers signed in as you have to log in again. An account that has only ever used Google has no current password to give: use *Forgot your password?* or ask an operator ([operations](start_operations.md#users-and-tokens)).

## Connect

What the organization works with outside the platform, one page per kind: Git, Pipelines, Cloud, Secrets. Each page also shows the cards of the plugins of that kind.

Connect sits in the **Organization** group of the sidebar, between Team and Settings, and shows only to callers with `org.manage` (owner and admin by default). A member without it does not see the item; the pages keep gating each action on `org.manage`.

### Git

GitHub, GitLab and Bitbucket, connected per organization — organization A can connect a personal account, organization B the company's; nothing is shared. The OAuth apps and the GitHub App are the organization's own too: its owners and admins (`org.manage`) set them up, change, remove and read them, and the webhook secret of its GitHub App; another organization never sees or uses them, and anyone else in the organization reads *Owners and admins connect the organization's code hosts and set up its OAuth apps.* An organization with none uses the ones the deployment sets in the environment (`GITHUB_CLIENT_ID`…), if any.

**GitHub in two clicks**: *Create GitHub App* opens GitHub with the manifest pre-filled, named `AP <organization> (<host>)` so each organization creates an app of its own; confirm, then *Install the app* on the account or organization whose repositories it should manage, and *Connect with GitHub*. **Install on another organization** adds more accounts later; each one becomes selectable as the repository owner in the wizard. The GitHub App is public, so it installs on any account you administer. The platform keeps the app's id and private key, encrypted, from the manifest: [branch protection](concept_git_flow.md#enforced-on-the-code-host) acts as the app on the repositories it is installed on. For an app the platform holds no key for — one entered with *I already have one*, or created before the platform kept the key — the GitHub card says so and offers *Create GitHub App again*: GitHub creates a new app, install it on the organization (installing signs your account in with the new app; any other connected account connects again), then delete the old one on GitHub.

Otherwise register an OAuth app once (*Set up OAuth app* shows the callback URL to paste):

| Provider | Where |
|---|---|
| GitHub | Settings → Developer settings → OAuth Apps (*I already have one*) |
| GitLab | Preferences → Applications, scopes `api write_repository read_user` |
| Bitbucket | Workspace settings → OAuth consumers: account; repositories write/admin; pull requests write |

Then **Connect with …** signs the organization in with your account; the wizard offers your user plus every group (GitLab) or workspace (Bitbucket) you can create in. *Add with a token* is the manual path (kind, base URL for self-hosted instances, token, default owner); *Other* is any git server over HTTPS — push and tag only.

GitHub access under **Access** runs on this connection, never on a pasted token: the connection's default owner is the GitHub organization it manages, and the connected account must be an owner of it. Connecting GitHub asks for `admin:org` among the platform's scopes, and a GitHub App created from the manifest carries Organization *Members: Read and write* and Repository *Administration: Read and write*. For an app created without them, the account's line names the missing permission: add it in the app's *Permissions & events*, then accept the new permissions on the installation. The app also carries Repository *Issues: Read and write* (opening issues) and *Checks: Read* (GitHub Actions check runs). An installation made before those were added lists them under **Connect → Git** as *Permissions missing*, with the app's permissions page on GitHub; the organization owner must accept the new permissions on the installation. A call GitHub refuses with *Resource not accessible by integration* answers with the missing permission and the same page. A plugin that manages access on another code host reads the connection the same way, and connecting asks for the scopes it declares on top of the platform's own.

Tokens are encrypted by the API and never leave it; expiring tokens are refreshed before use. The list shows each account, where the app is installed and the default owner the wizard pre-selects; apps remember which host they use. *Webhook…* shows the payload URL and generates the secret (shown once) to paste on the host — GitHub: pushes, pull requests, releases, workflow runs; GitLab: push, tag, merge request, release, pipeline; Bitbucket: push, pull requests — after which every event syncs the app within seconds. A GitHub App the setup wizard creates needs none of this: its webhook is part of the App, pointing at `/api/webhooks/github-app` with a secret GitHub generated, so every installation delivers from the start. An App created before that gets them from *Webhook…* on the GitHub card, which shows the URL and generates the secret (shown once) to set in the App's settings on GitHub. *Remove host* disconnects an account.

### Pipelines

Two tabs: **Servers** and **Activity**.

Build servers of their own, per organization: name, base URL, username and API token (Jenkins → your user → Security → API Token). *Test* reaches the server with the sealed token; like adding and removing a server, it is shown only to owners and admins. GitHub Actions needs nothing here. Apps pick a server and a job under their Settings › CI; removing a server leaves the imported runs and disconnects the apps that pointed at it. The same server is what a deploy uses to start a dispatched Jenkins target (`observe = false`, [deployments](concept_deployments.md#dispatched-jenkins-jobs)): give its user *Overall/Read* plus *Job/Read* and *Job/Build* on the deploy jobs only — nothing more is called.

**Activity**: what the organization's CI servers are doing now, one panel per server: the **Queue** (since when each run waits, and why) and the **Executors** (busy or idle, and the run each one executes). A run of one of your apps links to its pipeline; any other job on the same server shows as *Another job on this server*, without its name.

### Cloud

One card per plugin the platform runs, with its version, on its kind's page under Connect (Cloud, Pipelines); one that fits none of them shows under **Other plugins** on Connect → Git. **Configure** opens the settings the plugin declares, kept per organization; a plugin that failed to load shows the error. A plugin of the observability or notifications kind has no page in the web app: set its options with `GET/PUT /api/v1/plugins/{slug}/options` ([API](use_api.md)). There is no marketplace: a plugin ships inside the platform's image ([plugins](use_plugins.md)).

**AWS Lambda** asks for the account ID of the connected AWS account's IAM-only stack (the deploy role's ARN works too); every deploy of the organization assumes it. Connecting the account: the [apx-aws](https://github.com/actionplatform/apx-aws) README; how it works: [identity](concept_identity.md).

### Secrets

Where the apps' secret values live. One card per secret backend: every backend a plugin adds, such as **AWS SSM Parameter Store** (`aws-ssm`) from `apx-aws`. **Configure** opens the form the backend declares; a connection never asks for a scope, and takes the backend's name.

**AWS SSM Parameter Store** works like the AWS Lambda card: press **Connect AWS**, paste the copied command in AWS CloudShell, and put the account ID it prints in **AWS account ID**. The command deploys the stack `action-platform-secrets`, its own role `ActionPlatformSecrets`, separate from the AWS Lambda connection even in the same account. Parameters live in `us-east-1` on the standard tier, and the organization's first connection is the default ([secrets](concept_secrets.md)).

Saving checks the connection; **Test** checks it again. The card shows each step of the check (assume role, write, read back, delete) with its result, and the backend's reason when one fails. The platform keeps only the names of the secrets; the values stay in the backend.

## Settings

Three tabs, **General**, **Git rules** and **AI**, plus **Status** for owners; `settings.manage` opens the page.

### General

The organization's name, slug and your role, the commit identity, the leave card and the delete card.

**Time zone**: the zone freeze windows and the Calendar are read in (`UTC` until set; owners and admins change it). Freezes keep their wall-clock hours when it changes.

Name and email the platform commits with on its clone (releases, configuration), chosen in Setup and editable here. Stored per organization; every commit the platform makes carries it.

**Leave organization**, for every member: the button asks for a confirmation in place, then takes you out of the organization and its teams and opens the projects of your next organization, or the page to create one when none is left. The last owner cannot leave (the button is disabled and says so); make someone else an owner first.

At the bottom of Settings → General, an **owner** can delete the organization: type its slug, choose whether the repositories on the code hosts go too and whether the deploy stacks are torn down first (a job on the worker; the organization leaves when every stack is gone), confirm. Projects, apps, members, teams, invitations, connected hosts, CI servers, template sources, plugin options, tokens and history go with it; sessions pointing at it move to your next organization. `DELETE /api/v1/organizations/{id}?confirm=<slug>&repositories&cloud` is the API.

### AI

Whether the organization's AI is on, the provider and model, the monthly token limit and this month's use, the API key (kept sealed; only a hint is shown) and the **Fix with AI mode** — **CI** or **Sandbox** — with the sandbox's status ([Fix with AI](#fix-with-ai)). It also serves the app pages' release notes and install suggestions (`apps_suggest`). `settings.manage` changes it; every member reads whether it is on.

### Git rules

The git-flow rules the platform enforces, the **branch protection default** (On or Off for apps whose own setting is Default; On until changed; `org.manage` changes it): [git-flow](concept_git_flow.md), and **Applying changes** — the flow the Apply dialog of Settings → Deploy starts with, **Automatic** or **Manual** (Manual until changed; `org.manage` changes it, and each run can still pick the other).

**Back-merge into develop**: **Auto** (the default) merges each sync pull request into `develop` once CI, reviews and git-flow pass; **Manual** only opens it and flags it pending. `org.manage` changes it: [automatic back-merge](concept_git_flow.md#automatic-back-merge).

## Admin

Members with `org.manage`: the plugins the platform runs.

**Settings → Status** (owners only; hidden from others) answers "can the platform run my jobs?": database and migrations, whether a worker runs for each kind of job, the queue of your organization per kind with the age of the oldest waiting job, whether the platform sends email, and whether each of your organization's OAuth apps is set up. It refreshes every ten seconds. **Send test email** sends a message to you and shows the SMTP server's error text when it fails. A job that waits with no worker taking its kind shows "No worker running" in the deployments table and in its log; see [observability](concept_observability.md#instance-health). The deployment's own settings (workers by name, mail server, Google sign-in, error reporting) are not shown to any organization.

## CLI and MCP against a hosted instance

```bash
action-platform login https://platform.example.com   # device flow: approve a code at /device
action-platform whoami
action-platform mcp --remote
```

The approval page (`/device`) names the client, shows the code to compare with the terminal, lists the scopes asked for — read, write, release, admin, cut to what your role may grant — and where the token may act: one organization or all of them, optionally one project or one app. An expired code (ten minutes) cannot be approved. What you approve becomes the token's scope and reach; every call then needs both your role and that scope — [access control](concept_access_control.md).

## Old paths

`/settings/people`, `/settings/members` → `/organization/members` · `/settings/people/teams`, `/teams` → `/organization/teams` · `/settings/access` → `/organization/access` · `/settings/instance`, `/admin?tab=instance` → `/settings?tab=status` · `/admin`, `/plugins` → `/connect/git` · `/settings/hosts`, `/settings/integrations` → `/connect/git` · `/integrations`, `/integrations/hosts`, `/settings/gitflow` → `/settings` · `/integrations/cloud` → `/connect/cloud` · `/settings/api`, `/settings/developers`, `/account` → `/organization/sessions` · `/organization/ci` → `/connect/ci?tab=activity` · `/connect/deploy` → `/connect/cloud`.

Inside an app: `…/settings/ci` and `…/ci/connect` → `…/settings?tab=ci` · `…/settings/scopes`, `…/settings/scopes/new`, `…/settings/scopes/<name>` → `…/scopes/…` · `…/settings/configuration` and `…/configuration` → `…/settings?tab=deploy` · `…/activity` → the app's Overview · `…/activity/new` → `…/pull-requests/new`.

## Hardening

Security headers on every response (CSP, HSTS, no framing), no cross-origin cookie-authenticated writes, rate limits on sign-in and device polling, OAuth state bound to the signed-in user, only same-origin redirects, timeouts on every call to a code host and to the API.
