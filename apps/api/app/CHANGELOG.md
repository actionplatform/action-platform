# Changelog

## v0.129.0 — 2026-12-19

## v0.128.1 — 2026-12-19

## v0.128.0 — 2026-12-19

### Bug Fixes
- **deploy:** refuse a deploy whose target cannot receive the workload environment (#2457) (#2458)

## v0.127.1 — 2026-12-19

## v0.127.0 — 2026-12-19

### Features
- **api:** count what each enabled service keeps (#2440) (#2442)

### Bug Fixes
- **api:** skip release writes when nothing changed (#2448)

## v0.126.0 — 2026-12-19

### Features
- **api:** close idle agent sessions as done after 10 minutes (#2439)

## v0.125.1 — 2026-12-19

## v0.125.0 — 2026-12-19

### Features
- **agents:** record milestone, review, decision and blocker events on sessions (#2419) (#2425)
- **api:** agent sessions of the organization and idle expiry (#2378) (#2379)

### Bug Fixes
- **agents:** keep agent sessions usable after their app is removed (#2418) (#2424)
- **api:** follow a renamed or transferred repository on sync (#2415) (#2422)
- **api:** answer a typed error when installing on apps add fails (#2408) (#2413)
- **flow:** branches_start answers a git failure instead of a 500 (#2386) (#2406)
- **secrets:** send checked_at with its UTC offset and read legacy values as none (#2387) (#2405)
- resolve a dash project on app routes; organization on branches_sync (#2381, #2384) (#2394)

## v0.124.0 — 2026-12-17

### Bug Fixes
- **api:** write release rows in tag order to avoid sync deadlock (#2354) (#2355)

## v0.123.0 — 2026-12-17

## v0.122.0 — 2026-12-17

### Features
- **live:** dynamic task steps (#2343) (#2349)

### Bug Fixes
- **api:** upsert CI runs with one conflict-safe insert (#2347)

## v0.121.0 — 2026-12-17

### Features
- agent sessions visibility setting per project (#2312) (#2320)
- agent sessions open, record and close on their own (#2311) (#2317)

## v0.120.0 — 2026-12-17

## v0.119.0 — 2026-12-16

### Features
- **api:** live module, tasks and routines from Action Studio in real time (#2273)

## v0.118.0 — 2026-12-16

### Features
- **access:** permission registry with owner-only connect.manage and settings.manage (#2257)

### Bug Fixes
- **hub:** yank follows hub.admin at the item's level (#2260) (#2263)
- **hub:** label the instance's official plugins with an official scope (#2251) (#2254)

## v0.117.0 — 2026-12-16

### Features
- live health per scope on the app Overview (#2239)
- operational links (runbook, logs, metrics, docs) per app on the Overview (#2238)
- team on-call contact and support channel on the app Overview (#2237)

### Bug Fixes
- **api:** prove GitHub App webhook routing per organization (#2235)

## v0.115.2 — 2026-12-16

### Features
- **platform:** teach that a deploy is dispatched, never started by a release or a tag (#2221)

### Bug Fixes
- **api:** keep the [[scopes]] block when exporting the manifest into the clone (#2218)
- **api:** name the cause of nothing to commit and of a missing MCP argument (#2207)
- **api:** return the repository's platform.toml and name what the manifest omits (#2200)
- **feedback:** say the limit, the count used and the retry time when feedback is rate limited (#2208)
- **api:** list the declared deploy targets and the latest release tag of an app (#2202)

## v0.115.1 — 2026-12-16

### Bug Fixes
- **api:** join the queued job when ensure loses the dedupe race (#2194) (#2198)
- **api:** return the request connection to the pool before a pipeline calls its CI (#2195) (#2196)

### Performance
- **api:** read the app snapshots of a listing in one query (#2193) (#2197)

## v0.115.0 — 2026-12-16

### Features
- **deploy:** end a job deploy with its build's result and log tail (#2188)
- **ci:** list every Jenkins job and the code host's runs in the app's CI (#2187)

### Bug Fixes
- **ci:** find an app's pipeline by the last part of its path (#2186)

## v0.114.0 — 2026-12-15

### Bug Fixes
- **api:** let organizations that share a GitHub App rotate its webhook secret (#2183)
- **api:** invite existing accounts on organization import (#2181)

### Refactoring
- **core:** compare repository identity in one helper (#1664) (#2180)
- **plugins:** remove unused event delivery (#1665) (#2179)

## v0.113.0 — 2026-12-15

### Features
- **mcp:** prune merged branches and show their pull request state (#2175)
- **mcp:** update and delete teams, teams CLI commands (#2176)

## v0.112.0 — 2026-12-15

### Features
- **deploy:** per-stack deploy lock (#2161) (#2162)
- **hub:** list the plugins-index plugins as read-only hub items (#1871) (#2160)

### Bug Fixes
- **deploy:** read the stack lock key from the shipped release (#2164) (#2165)
- **templates:** ship the official templates and plugins index with the package (#1993) (#2158)
- **deploy:** accept a component release by its version (#1913) (#2157)

## v0.111.0 — 2026-12-14

### Refactoring
- **services:** add services add and list, keep service and apps_service as legacy names (#2107) (#2153)
- **registry:** name the prompt operations prompt and keep fix for the one that changes code (#2109) (#2143)

### Chores
- **api:** bounded retention for platform events (#2138) (#2142)

## v0.110.0 — 2026-12-14

### Features
- organization event stream (SSE) (#2133)

## v0.109.0 — 2026-12-14

### Features
- proposed context entries from agent session summaries (#2131)
- agent session events and session_id on git-flow calls (#2130)
- agent sessions resource (#2129)
- **api:** list each app's clone url and default branch in projects (#2128)

## v0.108.0 — 2026-12-14

### Features
- **secrets:** read values only through the runtime token and drop token issuing from the MCP (#2122)
- **access:** split secrets.manage into view, write, delete, token and audit

### Bug Fixes
- no failed row for a deploy refused on an observed scope; readiness checks the CI job (#2121)
- **api:** answer a structured error when apps_add cannot clone (#2117)

## v0.107.2 — 2026-12-14

### Bug Fixes
- **api:** make a reset sync re-read platform.toml and its deploy targets

## v0.107.1 — 2026-12-13

### Bug Fixes
- **api:** adopt a platform.toml first seen on a work branch once the default branch syncs

## v0.107.0 — 2026-12-13

### Features
- **api:** import repositories archived on the code host as archived apps (#2087)
- **api:** list the GitHub App installations with the app token (#2078) (#2085)
- **api:** leave archived projects and apps out of metrics, scans and scheduled jobs (#2084)
- **api:** send the GitHub App setup back to the install step after creation (#2074) (#2075)
- **api:** keep the GitHub App owner avatar and page from the manifest conversion (#2067) (#2073)
- **api:** installation avatar, status and links in the GitHub access report (#2066)
- **api:** archive and reactivate projects and apps (#2076)

### Bug Fixes
- **api:** renumber the archived migration and seed the legacy prefix test without current models (#2080)

## v0.106.0 — 2026-12-13

### Features
- **api:** file plugins under Connect by entry-point slug (#2055) (#2059)

### Bug Fixes
- **protection:** never let the code host delete main, master or develop on merge (#2050) (#2051)

## v0.105.1 — 2026-12-13

### Bug Fixes
- **api:** join the live job when enqueue loses the dedupe race (#2042) (#2043)

## v0.105.0 — 2026-12-13

### Features
- **secrets:** connect AWS SSM Parameter Store with one click, like AWS Lambda (#2017) (#2019)

### Bug Fixes
- **api:** free a Database once its app is gone (#2027) (#2029)

## v0.104.1 — 2026-12-12

### Bug Fixes
- **api:** hold job locks on unpooled connections (#2008) (#2009)
- **api:** end readiness blocked when the CI runner plugin is missing (#1973) (#2007)
- **api:** keep a long-lived head branch the code host deletes on merge (#1971) (#2006)

## v0.104.0 — 2026-12-12

### Features
- **secrets:** inject the runtime token and API URL on deploy (#1959) (#1994)

## v0.103.0 — 2026-12-12

### Features
- **secrets:** runtime token threat model, last-used address and new-address audit (#1983) (#1990)
- **secrets:** optional allowed networks on runtime tokens (#1982) (#1989)
- **secrets:** optional expiry on runtime tokens (#1981) (#1987)
- **api:** share rate limits and lockouts across API workers (#1980) (#1986)

### Refactoring
- **services:** flatten secrets into feature subpackages inside the services layers (#1984) (#1985)

## v0.102.1 — 2026-12-12

### Bug Fixes
- **api:** refuse organization slugs and app names with stray hyphens (#1662) (#1969)

## v0.102.0 — 2026-12-12

### Features
- **secrets:** runtime token and read endpoint (#1945) (#1961)
- **release:** name the next step after a release and when one is refused (#1958) (#1960)

## v0.101.0 — 2026-12-12

### Features
- **secrets:** service model, backend plugin interface, connections and management API (#1942) (#1955)

## v0.100.0 — 2026-12-12

### Bug Fixes
- **flow:** start_branch is idempotent and survives a failure after the push (#1700) (#1929)

## v0.99.0 — 2026-12-12

### Features
- **feedback:** local feedback tool in the CLI and the local MCP (#1918) (#1921)

## v0.98.1 — 2026-12-11

### Bug Fixes
- **api:** file feedback on the main repository with the token the platform already holds (#1910) (#1911)

## v0.98.0 — 2026-12-11

### Features
- **mcp:** feedback_send tool files agent feedback as an issue (#1906) (#1907)

## v0.97.2 — 2026-12-10

## v0.97.1 — 2026-12-10

### Bug Fixes
- **api:** move the platform clone to the pushed branch (#1891) (#1894)

## v0.97.0 — 2026-12-10

### Features
- **hub:** services, routes, permissions and audit (#1855) (#1863)
- **hub:** model, migration and repositories (#1853) (#1861)

## v0.96.1 — 2026-12-10

### Bug Fixes
- **api:** big ci_run.duration_ms and a post-push sync that cannot fail the job (#1850)

## v0.96.0 — 2026-12-10

### Features
- **api:** limit and filter the deployments list and summarize each scope (#1815)

## v0.95.0 — 2026-12-10

### Features
- **ci:** strip console annotations, cap the window and tail pipelines logs (#1804) (#1808)

### Bug Fixes
- **api:** reconcile observed deployments on their own and flag stale ones (#1807)

## v0.94.2 — 2026-12-10

## v0.94.1 — 2026-12-09

### Bug Fixes
- **api:** give a job recorded as already run its outcome line in the log (#1792)

## v0.94.0 — 2026-12-09

### Features
- **mcp:** serve jobs and connections only with --admin (#1719) (#1778)

## v0.93.1 — 2026-12-09

### Features
- **pipelines:** cancel and retry a CI run through the platform (#1779) (#1782)

## v0.93.0 — 2026-12-08

### Features
- **api:** projects listing returns each app's CI kind (#1774) (#1775)
- **cli:** metrics query and delivery without a project (#1720) (#1773)
- **api:** observe driver contract and the app's observe endpoint (#1763) (#1765)

### Refactoring
- **mcp:** resource_verb names for the remaining tools (#1722) (#1772)

## v0.92.0 — 2026-12-08

## v0.91.0 — 2026-12-08

### Features
- **deploy:** audited --skip-gate for dispatched targets, gate vs package failure (#1729)
- **flow:** name why a pull request is blocked (#1741)
- **ci:** read queue, executors and run status through the platform (#1732)

### Bug Fixes
- **gitflow:** validate git hooks on install and report broken ones (#1738)
- idempotent release per commit and no job ending with an empty log (#1742)
- **release:** refuse while a promotion into the stable branch is open; warn when it moved past a stable tag (#1727)

## v0.90.0 — 2026-12-06

### Features
- **access:** default repository settings for the organization (#1694) (#1711)

## v0.89.0 — 2026-12-06

### Features
- **access:** set repository settings across the organization (#1694) (#1706)

## v0.88.0 — 2026-12-06

### Refactoring
- **access:** host-neutral repository settings and branch protection (#1702) (#1703)

## v0.87.0 — 2026-12-02

## v0.86.0 — 2026-12-01

### Features
- **api:** write branches, tags and merges on GitHub as the GitHub App (#1688) (#1689)

## v0.85.0 — 2026-12-01

## v0.84.0 — 2026-12-01

### Features
- **api:** enforce git-flow protection by default (#1679) (#1680)

## v0.83.1 — 2026-12-01

### Bug Fixes
- **api:** build OAuth callbacks only from the public URL (#1675)

## v0.83.0 — 2026-11-30

### Bug Fixes
- action-platform destroy obeys the platform on a linked project (#1651) (#1652)

## v0.82.0 — 2026-11-30

### Features
- **api:** audit org role changes, members created with a password and each import invitation and seat (#1637) (#1640)

### Bug Fixes
- the CLI and local MCP refuse to run locally an app the token does not reach (#1635) (#1644)
- **api:** a sync holds a merged platform.toml's targets and protection for a frozen scope until the freeze lifts (#1636) (#1643)

## v0.81.0 — 2026-11-30

### Features
- record approval.executed when an approved request runs (#1619) (#1628)
- **api:** audit events for invitations, imports, members, teams and default protection (#1626)

### Bug Fixes
- a project's approval policy can only harden the organization's (#1616) (#1633)
- **api:** a frozen scope's deploy targets cannot be repointed, added or removed (#1617) (#1630)

## v0.80.0 — 2026-11-30

### Features
- request approval for a hotfix during a freeze (#1581) (#1595)
- **api:** a member leaves an organization on their own (#1603) (#1612)

### Bug Fixes
- **api:** hide the sweeps and the deployment's settings from every organization (#1594) (#1614)
- **api:** store OAuth apps and the GitHub App per organization (#1594) (#1613)
- **api:** changing an app's code host needs project.manage (#1600) (#1605)
- **api:** refuse an invitation whose inviter may no longer issue it (#1601) (#1607)
- **api:** a sync keeps the stored deploy targets and protection of a work branch (#1610) (#1611)
- **api:** platform.toml, cloud and overlay writes wait for the app settings approval (#1585) (#1609)
- **api:** invite an existing account instead of seating it (#1602) (#1608)
- **api:** an automatic change run waits for the merge and release approvals (#1584) (#1606)
- **api:** a freeze holds a deploy when its job runs (#1582) (#1597)
- **api:** an approval request cancelled on a first deploy records its event (#1604)
- **api:** a scope a freeze holds cannot be lowered or removed out of it (#1598)

## v0.79.1 — 2026-11-30

### Bug Fixes
- **api:** a direct commit onto a protected branch needs app.release (#1580) (#1589)
- **api:** only an owner seats an owner and only a pending invitation is canceled (#1578, #1579) (#1588)
- **api:** a token limited to one organization reaches only that organization (#1577) (#1587)

## v0.79.0 — 2026-11-30

### Refactoring
- **api:** move the governance tables to the Postgres schema governance (#1567)
- **api:** move approvals, approval policies and freezes into modules/governance (#1562)

## v0.78.0 — 2026-11-30

### Features
- **api:** migrate name moves a scope's AWS resources to ap-<org>-<app> (#1373)

### Bug Fixes
- **naming:** sign ap-<org>--<app>- so one app's prefix never starts another's names (#1507) (#1510)
- **api:** refuse Migrate name when the old resources hold data (#1373)
- **api:** name the connect stack when a target cannot say which domains it owns (#1373)

### Docs
- **api:** list each Migrate name refusal in the route's description (#1373)

## v0.77.0 — 2026-11-30

### Features
- **api:** counts-only approvals endpoint for the navigation badge (#1542)
- **api:** hold app settings changes for an approval (#1541)
- **api:** hold team membership changes for an approval (#1540)
- **api:** hold merges to the default branch for an approval (#1539)
- **api:** hold releases for an approval (#1538)
- deliver approval events to bundled plugins (#1527)
- **api:** approval_sweep expires, cancels and reminds
- **api:** approval events and e-mails
- **api:** approval request routes
- **api:** the scope's policy puts the approval step in a deploy
- **api:** approval requests and their lifecycle
- **api:** approval policy routes and preview
- **api:** approval policies and who they resolve to
- **api:** approval policy and request tables
- **api:** a forced deploy no longer passes a freeze
- **api:** freeze, calendar and organization time zone routes
- **api:** hold deploys to a frozen scope as a readiness check
- **api:** store freeze windows and the organization's time zone
- **api:** store why a deploy was forced on the deployment

### Bug Fixes
- **api:** deliver approval events only with the organization's own plugin options (#1537)
- **api:** require app.release when services or install rewrite production deploys
- **api:** require app.release to change production deploys through the manifest and cloud routes
- **api:** the legacy readiness gate rule needs app.release
- **api:** force needs project.manage and a reason; guarded scopes check readiness first
- **api:** require app.release or project.manage to change what production deploys
- **api:** show member e-mails only to whoever may see them
- **api:** require org.manage to test a CI server or probe a code host
- **api:** refuse turning branch protection off through platform.toml
- **api:** require project.manage to turn branch protection off
- **api:** a job of no organization exists only for whoever sees the instance (#1491)
- **api:** legacy /api/apps routes answer only a caller the gate identified, never the shared token alone (#1492)
- **api:** require app.release to change the CI job or run one that deploys
- **api:** mask secrets in job logs before they are stored and when served (#1495)

### Docs
- **api:** say when the configuration guard is absent

## v0.76.0 — 2026-11-30

### Features
- **api:** read the app's runtime against its repository and targets, and change it through a change run (#1470)
- **api:** let a change run start with a title of its own (#1470)
- **identity:** sign ap-<org>-<app> per scope, keeping the old prefix where resources exist (#1372)
- **api:** remember the scopes whose AWS resources carry the old prefix (#1372)
- **api:** hand a deploy its repository without credentials as AP_REPOSITORY (#1372)
- **api:** lock an account after repeated wrong passwords (#622)
- **api:** hold accounts with a password chosen by someone else to the password change (#622)
- **plugins:** read plugin settings from the organization's options on the hosted platform (#619)

### Bug Fixes
- **api:** number the legacy-prefix migration after 0054 (#1372)
- **api:** skip repository hooks on the install job's commit and push (#1456)

### Refactoring
- **api:** clear the last mypy errors in apps/api (#1374)
- **api:** type the repositories, auth mixins and job handlers (#1374)
- **api:** fold ActiveJobs into JobStore (#1454)
- **api:** type the route boundary with the read-only refs (#1374)
- **api:** replace raw SQL text() with SQLAlchemy constructs (#1452)

## v0.75.1 — 2026-11-29

### Refactoring
- **api:** the job queue, logs, heartbeats and journal query through repositories
- **api:** deployment records and briefs query through DeploymentRows
- **api:** the projects context queries through repositories
- **api:** the locked read of a service connection lives in its repository
- **api:** Fix with AI runs and the app brief query through repositories
- **api:** back-merge looks its app up through the projects repository
- **api:** the security context queries through repositories
- **api:** an organization's rows are forgotten by a repository
- **api:** the auth context reads and writes through AuthStore

### Style
- **api:** sort the projects repository imports

## v0.75.0 — 2026-11-30

### Features
- **jobs:** a daily retention sweep deletes finished jobs older than `AP_JOB_RETENTION_DAYS` (default 30) with their log lines, keeping every job a deployment, release check, change run or Fix with AI run references, and forgets cached host answers from before the same moment (#1390)
- **apps:** `GET /projects/{id}/apps/{app}/view` answers an app page from one snapshot read; `GET /projects/{id}` returns one project row; `pull-requests?head=` and `ci?branch=` filters (#1357)
- **polling:** `GET /dashboard/in-progress` and `GET /projects/{id}/security/scan` give the web small status reads (#1352)

### Fixes
- **rollout:** a first deploy and an already-live redeploy run their waits and health checks (#1398)
- **deploy:** applying the docker overlay fills the image, and with GitHub Actions the workflow, that the form left empty (#1391)
- **worker:** Lambda apps build with Python 3.14, Node 26 and Java 25 (Temurin 25, Maven 3.9), matching the templates and apx-aws-lambda's runtimes (#1416)

### Performance
- **lists:** deployments, projects, teams and jobs list in a fixed number of queries (#1387)
- **api:** the migration head is read once, deploy-target providers load once per plugin registry state and connection owners resolve in one query (#1355)

### Refactoring
- **api:** routes reach data only through services; services import no sqlalchemy, plugin options, connection checks and deployment lookups move to repositories, and the instance health asks the database whether it is reachable (#1364, #1365, #1401, #1402)

### Dependencies
- **deps:** action-platform 0.60.0, apx-aws-amplify 1.1.1, apx-aws-lambda 1.13.0 (#1420)

## v0.74.0 — 2026-11-29

### Features
- **rollout:** a first deploy skips its approval when the `skip_approval_on_first_deploy` safety option asks for it (#1336)

### Fixes
- **api:** an app's host credentials resolve one way on every path, so private repositories keep working after a host reconnect (#1359)
- **adoption:** empty and automation installs go through with no language

### Refactoring
- **install:** one skip list for detection and one `resolve_language` shared by every path
- **web:** dead helpers and the unused GET imports route are dropped

### Dependencies
- **deps:** action-platform 0.59.0

## v0.73.0 — 2026-11-29

### Fixes
- **deployments:** a first deploy with a weighted strategy skips the shifts, waits and retire it has nothing to move, and its result says it was a first deploy (#1327)

### Dependencies
- **deps:** action-platform 0.57.0
- **deps:** apx-aws-lambda 1.10.1 (#1335)

## v0.72.0 — 2026-11-29

### Features
- **projects:** move apps between projects with `POST /api/v1/apps/{id}/move` and `POST /api/v1/apps/move` (all or nothing, dry run, `project.manage` on both projects, same organization); audited as a `move` job and shown in the app activity; `GET /api/v1/projects/{project}/apps/{app}/removal` lists what removing an app loses (#1288)

### Fixes
- **workspace:** every clone of an app's repository runs under its source-host credentials; add deploy target, apply overlay and change runs work on private repositories (#1321)
- **integrations:** a cached code-host answer or a quota written concurrently updates the row instead of failing on its primary key (#1323)

### Dependencies
- **deps:** action-platform 0.56.0

## v0.71.0 — 2026-11-29

### Features
- **change flow:** apply a deploy overlay or any pending change through the code host: issue, branch, commit, git-flow audit and pull request; manual stops at the pull request, automatic merges once CI and the gates pass, then can cut a patch release and deploy it. Organization default under `GET/PUT /api/v1/settings/change-flow` (#1228)
- **back-merge:** after a merge into main/master or a stable release, a `back_merge` job opens `chore/sync-<main>-<version|sha>` into develop; auto mode merges it once its gates pass, manual or blocked ones stay pending with the reason. Organization mode under `GET/PUT /api/v1/settings/back-merge`; Sync develop on demand (#1238)
- **deployments:** the effective traffic split (`traffic`, `observed` when the provider reads it) and each step's target percent (#1264)
- **jobs:** a deploy waiting on its CI run frees its worker slot; a queued job says what it waits for (#1266)
- **insights:** `GET /api/v1/insights` serves the management dashboard (overview, delivery, risk) over the projects the caller sees; a sync collects pull request review data (#1277)
- **deploy targets:** a cloud that excludes a template shows the reason on the kind and refuses its overlay (#1280)
- **worker:** the image builds PHP, Rust and C# apps for aws/lambda: ap-build 0.4.0, Rust 1.90 with musl and cargo-zigbuild, .NET 9 and 10 SDKs, a static PHP CLI and composer (#1263)

### Fixes
- **access:** an app route resolves the organization from its project when the token spans every organization (#1260)
- **deployments:** each step job logs its step, its wait and its outcome (#1254)
- **releases:** a deploy queues the readiness check its release never had for the scope (#1270)
- **deploy targets:** an overlay kind with no provider plugin is listed disconnected, with the plugin to install (#1231)
- **rollout:** blue-green moves 10% every 60 seconds by default (#1236)
- **jobs:** a worker run once sees a slot freed by a job that starts following its run (#1285)

### Migrations
- **0050_change_run:** the `change_run` table and `organization_setting.change_flow` (#1228)
- **0051_back_merge:** the `back_merge` table and `organization_setting.back_merge` (#1238)
- **0052_pull_request_reviews:** review facts on `pull_request` and `app.reviews_since` (#1277)

### Dependencies
- **deps:** action-platform 0.55.0
- **deps:** apx-aws-lambda 1.9.1 (observed alias traffic after each traffic step; gRPC excluded on aws/lambda), apx-aws-amplify 1.0.0 (the aws/amplify target), apx-sentry 0.2.1 (#1274, #1283)

## v0.70.0 — 2026-11-29

### Features
- **access:** organization roles are owner, admin and member; team roles are viewer, developer, deployer and maintainer. A project belongs to one team, members see only their teams' projects (404 otherwise) and a project without a team is visible only to owners and admins (#1215)
- **access:** invitations and team membership carry team roles (#1216)

### Fixes
- **migration:** migration 0049 moves an existing organization to this model: owners and admins stay unchanged; each other member keeps their current role only in the teams they already belong to; members in no team and projects with no team go to a General team; pending invitations keep their teams, or go to General when they name none (#1245, #1249)
- **core:** explain the AWS denial in Test connection and hand deploys the public url (#1234)

### Dependencies
- **deps:** apx-aws-lambda 1.7.1 (rolling publishes the release; template without alias is explained) (#1248)

## v0.69.0 — 2026-11-29

### Features
- **ai:** Fix with AI works on an existing open fix pull request, commits on its branch and opens no issue or pull request (#1217, #1219)

## v0.68.0 — 2026-11-29

### Features
- **ai:** Fix with AI CI mode commits through the host API and waits for the app's CI (#1183, #1195)
- **ai:** Fix with AI CI mode resumes on CI and retries up to 3 attempts, migration 0048 (#1184, #1198)

### Bug Fixes
- **runs:** a Jenkins run trigger decodes escaped entities and drops a PR label without a number (#1200, #1202)

## v0.67.0 — 2026-11-29

### Bug Fixes
- **merge:** a merge requires no reported check from an app that declares no CI (#1179, #1181)
- **adoption:** update the settings of an app that already has platform.toml (#1180, #1190)

## v0.66.0 — 2026-11-29

### Features
- **ai:** generic AI task job with reusable results (#1145, #1151)
- **ai:** organization AI settings: opt-in, Grok model, sealed key, token limit (#1119, #1148)
- **ai:** Fix with AI: an agent fixes the code in a sandbox and the platform opens the PR, offered only when a worker's sandbox is ready (#1128, #1163, #1169, #1171, #1170, #1172)
- **ai:** AI release notes for an existing tag and in the release flow (#1159, #1162)
- **adoption:** suggest each app's settings and CI mapping with AI (#1152, #1164)
- **mcp:** project install dry run and its plan (#1105, #1115)
- **mcp:** `test_connection` tool and connection test command (#1103, #1108)
- **deploy:** rollback one deploy target through the deploy path (#1104, #1111)

### Bug Fixes
- **security:** report the package manager's error lines (#1141, #1157)
- **security:** bump the parent that pins a vulnerable child (#1140, #1155)
- **security:** read verified and unverified deploys as running (#1146, #1147)
- **mcp:** briefs name only tools the client has (#1143, #1160)
- **github:** ask for issues and checks permissions and report missing ones (#1149)
- **deploy:** verify just-published versions again instead of failing (#1125)
- **api:** a dry run asked twice joins the live job (#1132, #1133)
- **api:** briefs push through the platform (#1112, #1114)

## v0.65.1 — 2026-11-29

### Features
- **ci:** brief to fix a failed CI run: the ci_fix_prompt endpoint and MCP tool (#1054, #1079)
