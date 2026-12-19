# Changelog

## v0.102.0 — 2026-12-19

### Features
- **web:** secrets tables, settings tab and danger zone (#2444) (#2452)

## v0.101.0 — 2026-12-19

### Features
- **web:** services catalog with a registry, Secrets routes and setup page (#2443) (#2449)
- **api:** count what each enabled service keeps (#2440) (#2442)

## v0.100.0 — 2026-12-19

### Features
- **web:** thin scrollbars with a transparent track, as on macOS (#2429) (#2430)
- **agents:** record milestone, review, decision and blocker events on sessions (#2419) (#2425)
- **web:** agent sessions of the organization under Team (#2401) (#2402)

### Bug Fixes
- **agents:** keep agent sessions usable after their app is removed (#2418) (#2424)
- **web:** cover the page with a loading state while the organization switches (#2382) (#2392)
- **web:** drop the Sessions heading from the app sessions page (#2371) (#2372)

## v0.99.0 — 2026-12-19

### Features
- **web:** organization switcher as a sidebar panel (#2365) (#2366)

## v0.98.0 — 2026-12-17

### Features
- **live:** dynamic task steps (#2343) (#2349)

### Bug Fixes
- **web:** reload Live pages left on a stale build instead of polling missing server actions (#2345)

## v0.97.0 — 2026-12-17

### Features
- **web:** pin save and confirm bars to the bottom on every page (#2339) (#2341)
- **web:** context-aware mobile bottom nav (#2340)

## v0.96.0 — 2026-12-17

### Bug Fixes
- **web:** fix pages that still overflow on mobile after the layout pass (#2336)

## v0.95.0 — 2026-12-17

### Features
- **web:** pin list footers and action bars to the bottom (#2331)
- **web:** redesign the Project settings page (#2328)
- agent sessions visibility setting per project (#2312) (#2320)
- **web:** redesign the Sessions page as master-detail with live activity timeline (#2321)

### Bug Fixes
- **web:** mobile layout overflow on shared page shell (#2326) (#2330)
- **web:** show a destination's pages in the mobile drawer only while it is active (#2323) (#2324)

## v0.94.0 — 2026-12-17

### Features
- **web:** paginate every list in CI, agents, account, context, security, insights and integrations (#2300)
- **web:** paginate every list in projects, organization, approvals, calendar, connect, hub, import and adoption (#2299)

### Bug Fixes
- **web:** mock useSearchParams in two paginated-component tests (#2304) (#2305)
- **web:** standardize and tidy usability in CI, agents, account, context, security, insights and integrations (#2301)
- **web:** standardize and tidy usability in projects, organization, approvals, calendar, connect, hub, import and adoption (#2302)
- **web:** paginate the Live screens (#2292)

### Performance
- **web:** stream the Access audit behind a skeleton (#2297) (#2298)

## v0.92.0 — 2026-12-17

### Features
- **web:** move Live visibility into project settings (#2285)

## v0.91.0 — 2026-12-17

### Bug Fixes
- **web:** name what the Live count pill counts (#2281) (#2282)

## v0.90.0 — 2026-12-16

### Features
- **web:** Live section with Tasks, Routines, Machines and Visibility (#2275)
- **api:** live module, tasks and routines from Action Studio in real time (#2273)

## v0.89.0 — 2026-12-16

### Features
- **web:** owner-only Connect and Settings, expandable permissions table (#2253) (#2264)

### Bug Fixes
- **hub:** yank follows hub.admin at the item's level (#2260) (#2263)
- **hub:** label the instance's official plugins with an official scope (#2251) (#2254)

## v0.88.0 — 2026-12-16

### Features
- **web:** paginate the registry and template grids 9 per page (#2244) (#2245)
- live health per scope on the app Overview (#2239)
- operational links (runbook, logs, metrics, docs) per app on the Overview (#2238)
- team on-call contact and support channel on the app Overview (#2237)
- **ci:** list every Jenkins job and the code host's runs in the app's CI (#2187)
- **mcp:** prune merged branches and show their pull request state (#2175)
- **mcp:** update and delete teams, teams CLI commands (#2176)

### Bug Fixes
- **api:** let organizations that share a GitHub App rotate its webhook secret (#2183)

## v0.87.1 — 2026-12-14

### Features
- **web:** live-update the Sessions tab from the event stream (#2140) (#2146)

## v0.87.0 — 2026-12-14

### Features
- organization event stream (SSE) (#2133)
- **web:** agent sessions page with timelines and proposal review (#2134)
- proposed context entries from agent session summaries (#2131)
- agent session events and session_id on git-flow calls (#2130)
- agent sessions resource (#2129)
- **api:** list each app's clone url and default branch in projects (#2128)

## v0.86.0 — 2026-12-14

### Features
- **secrets:** read values only through the runtime token and drop token issuing from the MCP (#2122)
- **web:** gate the secrets screens on the split secrets permissions

### Bug Fixes
- **auth:** keep the device page code input empty (#2116)

## v0.85.0 — 2026-12-13

### Features
- **api:** handle installation webhooks and expose an installations version (#2079) (#2090)
- **web:** archive and reactivate projects and apps (#2086)
- **api:** list the GitHub App installations with the app token (#2078) (#2085)
- **web:** show installation avatars in the installation list (#2063) (#2077)
- **api:** keep the GitHub App owner avatar and page from the manifest conversion (#2067) (#2073)
- **web:** brand icons on the Deploy targets list (#2048) (#2049)

## v0.84.0 — 2026-12-13

### Features
- **web:** create and update secrets on their own pages (#2045) (#2046)

## v0.83.0 — 2026-12-13

### Features
- **web:** draw the secret backend's own connect form, one-click AWS SSM (#2018) (#2020)
- **web:** brand icons on every Connect card (#2021) (#2022)

## v0.82.0 — 2026-12-12

### Features
- **web:** app Services tab with secrets, runtime tokens and access log (#1998) (#1999)
- **web:** Connect > Secrets page for the secrets backend connection (#1947) (#1997)

## v0.81.2 — 2026-12-12

### Bug Fixes
- **api:** refuse organization slugs and app names with stray hyphens (#1662) (#1969)
- **web:** keep the sync confirm button labelled once the preview loads (#1659) (#1967)

## v0.81.1 — 2026-12-12

### Chores
- **web:** remove orphaned Sentry connect UI and stale Connect docs (#1950) (#1951)

## v0.81.0 — 2026-12-12

### Refactoring
- **web:** remove Notifications and Observability from Connect, rename CI to Pipelines (#1943) (#1944)

## v0.80.0 — 2026-12-12

### Features
- **web:** move Connect to the Organization group for org managers (#1932) (#1934)

## v0.79.1 — 2026-12-10

### Features
- **web:** publish and lint registry forms as pages (#1887) (#1888)

## v0.79.0 — 2026-12-10

### Features
- **web:** Registry page in the dashboard (#1859) (#1875)
- **hub:** services, routes, permissions and audit (#1855) (#1863)

## v0.78.0 — 2026-12-10

### Bug Fixes
- **web:** read an app as installed when the platform has a manifest (#1823) (#1825)

## v0.77.0 — 2026-12-10

### Features
- **web:** Context tab on the app and project pages (#1811)

## v0.76.0 — 2026-12-08

### Features
- **deploy:** audited --skip-gate for dispatched targets, gate vs package failure (#1729)
- **access:** default repository settings for the organization (#1694) (#1711)

## v0.75.0 — 2026-12-06

### Features
- **access:** set repository settings across the organization (#1694) (#1706)

### Refactoring
- **access:** host-neutral repository settings and branch protection (#1702) (#1703)

## v0.74.2 — 2026-12-01

### Bug Fixes
- **deps:** bump minimatch to 11.0.10 in apps/web (#1684) (#1685)

## v0.74.1 — 2026-11-30

### Features
- **api:** audit org role changes, members created with a password and each import invitation and seat (#1637) (#1640)

### Bug Fixes
- **web:** stop sending the X-Powered-By header (#1653) (#1669)
- action-platform destroy obeys the platform on a linked project (#1651) (#1652)
- the CLI and local MCP refuse to run locally an app the token does not reach (#1635) (#1644)
- **api:** a sync holds a merged platform.toml's targets and protection for a frozen scope until the freeze lifts (#1636) (#1643)

## v0.74.0 — 2026-11-30

### Bug Fixes
- a project's approval policy can only harden the organization's (#1616) (#1633)

## v0.73.0 — 2026-11-30

### Features
- **web:** remove the Admin page; plugins are configured only under Connect (#1631)
- **api:** audit events for invitations, imports, members, teams and default protection (#1626)

## v0.72.0 — 2026-11-30

### Features
- request approval for a hotfix during a freeze (#1581) (#1595)
- **api:** a member leaves an organization on their own (#1603) (#1612)

### Bug Fixes
- **api:** hide the sweeps and the deployment's settings from every organization (#1594) (#1614)
- **api:** store OAuth apps and the GitHub App per organization (#1594) (#1613)
- **api:** changing an app's code host needs project.manage (#1600) (#1605)
- **api:** invite an existing account instead of seating it (#1602) (#1608)

## v0.71.2 — 2026-11-30

### Bug Fixes
- **web:** hide Import, overlay targets and the wizard's project from roles the API refuses (#1590, #1591, #1592) (#1593)

## v0.71.1 — 2026-11-30

### Features
- **web:** trim the app overview to health, branch and recent activity (#1575)

## v0.71.0 — 2026-11-30

### Features
- **web:** environments, activity, readiness, ownership and dependencies on the app overview (#1563) (#1571)
- **web:** search apps on the project Apps tab (#1570)

## v0.70.0 — 2026-11-30

### Features
- **web:** two-column Policies page with grouped approver resolution (#1551) (#1553)
- **web:** compact Calendar layout with the freeze form in the side column (#1552)
- **web:** migrate name on the deploy target (#1373)

### Bug Fixes
- **web:** say Migrate name is refused while the old resources hold data (#1373)

## v0.69.0 — 2026-11-30

### Features
- **web:** approvals of releases, merges, team and settings changes (#1545)
- **web:** Policies page for approval policies (#1528)
- **web:** Approvals list, request page and waiting deploy (#1526)
- **web:** no Deploy anyway while a freeze holds the scope
- **web:** set the organization's time zone on Settings › General
- **web:** Calendar page with production deploys and freezes
- **web:** API client for freezes, the calendar and the time zone

### Bug Fixes
- **web:** say which manifest and overlay edits need release permission
- **web:** deploy anyway only for project.manage, with a reason
- **web:** hide scope and production target controls the role cannot use
- **web:** hide member e-mails the API no longer sends
- **web:** run the host probes only for owners and admins
- **web:** disable turning branch protection off without project.manage
- **web:** keep the CI job editor and deploying runs to roles with app.release

### Tests
- **web:** type the CI link and grants fixtures

## v0.68.0 — 2026-11-30

### Features
- **web:** a Runtime card in the app's settings that changes it through a change run (#1470)
- **web:** types and client for the runtime routes (#1470)
- **web:** send a user who has to change the password to /change-password (#622)

### Bug Fixes
- **web:** deployments list shows a recreate rollout that still waits by its own state (#1468)

### Refactoring
- **web:** share the change flow's description between its dialogs (#1470)

## v0.67.1 — 2026-11-29

### Bug Fixes
- **web:** overview hides a change run once it is done (#1450)

## v0.67.0 — 2026-11-30

### Features
- **deploy:** starting a deploy opens its deployment details; a preflight keeps the inline log (#1395)
- **rollout:** the timeline groups the repeated traffic shifts under an expandable Traffic shifts group, one row per target (#1406)

### Fixes
- **rollout:** the bar shows the deploy's progress, finished steps over all steps, instead of the traffic split (#1397)
- **polling:** pages poll small status reads and refresh only when the status changes, pause while the tab is hidden, and back off to 30 s on paused or awaiting-approval rollouts (#1352)

### Performance
- **apps:** an app page loads from one view call in parallel with the session, reads one project row instead of the project list, and streams the overview cards (#1357)
- **pages:** page reads run in parallel, the session is cached per render, the API version streams in its own Suspense boundary and pages no longer remount (#1353)
- **bundle:** the Sentry replay loads lazily, feature indexes are tree-shaken and dialogs load on demand (#1354)

## v0.66.0 — 2026-11-29

### Features
- **deployments:** Skip approval on first deploy in the deployment safety settings (#1336)
- **adoption:** shell as a language in adoption and add app (#1337)
- **cloud:** the Connect Deploy section is renamed Cloud (#1345)

### Fixes
- **plugins:** AWS Amplify is listed under the deploy plugins (#1343)

### Refactoring
- **web:** dead helpers and the unused GET imports route are dropped, and duration formatting is unified

## v0.65.0 — 2026-11-29

### Features
- **observability:** INFO logs go to Sentry and the environment passes through the compose files

### Fixes
- **deployments:** a first deploy is labelled on the traffic bar and the rollout shows why steps were skipped (#1327)

### CI
- **sentry:** releases are registered with their commits and the web release is reported from `LAST_VERSION`

## v0.64.0 — 2026-11-29

### Features
- **projects:** Move to project on the app page, Move apps on the projects list (several at once, all or nothing), the remove dialog lists what the app loses and the activity shows the `move` kind (#1288)

## v0.63.0 — 2026-11-29

### Features
- **deployments:** follow a running rollout on the deployment page: the traffic bar with current and new version, each step's target and timeline (#1235)
- **configuration:** Apply overlay and Apply changes, automatic or manual, and the change run's timeline on Overview with Merge (#1229)
- **activity:** the back-merge banner, Sync develop and develop behind main on the repository health card; Back-merge into develop in Settings › Git rules (#1239)
- **dashboard:** Overview, Delivery and Risk tabs on the Dashboard and the project page, with a 7/30/90-day period (#1278)
- **jobs:** a queued job's log says what it waits for (#1266)

### Fixes
- **deploy:** the strategy picker shows a reason shared by every option once (#1231)

## v0.62.0 — 2026-11-29

### Features
- **web:** team roles, project ownership and empty states: a role per team on the team page and in the invite dialog, each person's organization role and teams on the members page (#1225)

## v0.61.0 — 2026-11-29

### Features
- **web:** Fix with AI on every open finding and on an existing fix pull request (#1218, #1220)

## v0.60.0 — 2026-11-29

### Features
- **web:** Fix with AI CI mode run timeline, the Settings → AI mode selector and the reasons it is unavailable (#1185, #1203)

### Bug Fixes
- **web:** wrap the Pipelines filters inside the card header on mobile (#1199, #1201)

## v0.59.0 — 2026-11-29

### Bug Fixes
- **web:** name why Generate notes and AI suggestions are unavailable (#1188, #1189)
- **web:** change the settings of an installed app on the adoption page (#1180, #1190)

## v0.58.0 — 2026-11-29

### Features
- **web:** Fix with AI on Security and failed Pipelines runs, and Settings → AI states the network its install and relock reach (#1129, #1167, #1170, #1172)
- **web:** Generate notes on the Releases screen (#1123, #1166)
- **web:** organization AI settings and the hook to run an AI task (#1119, #1148, #1145, #1151)
- **web:** AI suggestions for each app's settings and CI mapping in adoption (#1152, #1164)
- **web:** check adoption again, per app and for all apps (#1118, #1124)
- **web:** list installed and PR-open apps in a collapsed section (#1134, #1137)
- **web:** a failed app whose failure settings can fix is selectable (#1135, #1142)
- **web:** show when each app was last checked (#1136, #1153)

### Bug Fixes
- **web:** the review card shows a failed app's reason once (#1158, #1161)

## v0.57.0 — 2026-11-29

### Features
- **web:** one prompt dialog for every Copy prompt button: Preview, Copy and Download .md (#1049, #1052)
- **web:** Copy prompt on the repository health card (#1057, #1076), a template (#1062, #1077), the adoption review step (#1060, #1078), the project overview (#1059, #1074), a failed deployment (#1053, #1081), each deploy target on the Deployments screen (#1063, #1082), a Connect card not authorized or in error (#1058, #1083), the app overview (#1055, #1075), a blocked stage of the release readiness (#1056, #1080) and a failed run in Pipelines (#1054, #1079)
- **web:** the Security tab marks findings only dev dependencies pull in, and a dev-only fix reads as fixed on the default branch (#1040, #1051, #1044, #1088)
- **web:** the dashboard's today counts from the viewer's local midnight (#629, #1031)

### Bug Fixes
- **web:** commit through the platform without the direct flag (#1034, #1046)

## v0.56.0 — 2026-11-29

### Bug Fixes
- **web:** the generated API types drop the app push route that always answered 409 (#616, #1017)

## v0.55.0 — 2026-11-28

### Features
- **web:** Security tab shows fix merged, released and fixed per vulnerability (#987, #1000)

## v0.54.0 — 2026-11-28

### Features
- **web:** Guided install on the project Adoption screen
- **web:** Open fix PR in a vulnerability's detail runs the platform's fix job, follows it live and links the pull request (#964)
- **web:** Template repositories card moved below the template list; All templates paginated with the standard page footer (#989)

## v0.53.0 — 2026-11-28

### Features
- **web:** Copy fix prompt in the Security header and in a vulnerability's detail opens a dialog with a Markdown brief to paste into any coding agent, with a preview, Copy and Download .md (#956)

## v0.52.0 — 2026-11-28

### Features
- **web:** a deploy targets card in app settings lists every target with kind, scopes, runner and overlay state; a dialog adds or edits one and a removal asks first (#928, #946)
- **web:** Connect cards show the stored connection check (Connected, Not authorized for this organization, Error, Not configured) with a Test button, and the trust-policy condition to copy for an AWS role that does not allow the organization (#921)
- **web:** a url option next to a secret warns on plain http or an IP with a port, and an option action can link to a page built from another option's value, which gives Dokploy its Generate key button (#909)
- **web:** a card says Update available when the plugins index has a newer version than the installed one (#922)

## v0.51.0 — 2026-11-28

### Features
- **web:** the main menu collapses to the icon rail and expands to full labels with section groups, the organization name and the user name; toggle above the avatar or with `[`, tooltips on collapsed icons, choice kept in a cookie (#925)

## v0.50.0 — 2026-11-28

### Features
- **web:** navigation is an icon rail with a section panel: one labelled button per destination, the organization switcher on top and the account menu at the bottom; Connect, Team and an open app get a panel with their pages (#908)

## v0.49.1 — 2026-11-28

### Bug Fixes
- **web:** an app without `platform.toml` shows a Not installed banner that opens the project's adoption flow for that app; failures loading an app and render errors under the app shell reach Sentry (#897)

## v0.49.0 — 2026-11-28

### Features
- **web:** the adoption form offers `csharp`, `elixir`, `swift` and `scala` as languages (#887)

# Changelog

## v0.48.0 — 2026-11-28

### Features
- **web:** icons for the `static`, `cli`, `mobile` and `desktop` project types in the new app flow and the catalog; a new scope starts on the kind of the app's project type (#882)

## v0.47.0 — 2026-11-28

### Features
- **web:** Apply now follows the queued protection job and shows the result when it finishes (#815)
- **web:** a deploy to a scope with one running is queued instead of disabled (#821)

## v0.46.1 — 2026-11-28

### Bug Fixes
- **web:** the protection panel explains a plan without rulesets and offers Check again (#810)

## v0.46.0 — 2026-11-28

### Features
- **web:** the organization name can be edited in Settings (#822)
- **web:** the organization slug can be edited in Settings, with a note that the old slug keeps working (#827)

## v0.45.0 — 2026-11-28

### Features
- **web:** each rollout step on the deployment page opens its own live log: the running step is open, finished steps load on expand (#816)

### Bug Fixes
- **web:** plain wording and filters for the protection rule counts (#808)

## v0.44.0 — 2026-11-28

### Features
- **web:** every table paginates with the standard footer: pipelines, organization activity, scopes, template repositories, recent commits and access grants (#784)

### Refactors
- **web:** remove the app Activity tab; protection events link to the app settings and old links go to the overview (#787)

## v0.43.0 — 2026-11-28

### Features
- **deploy:** choose a strategy when deploying, configure it, and follow its steps with promote, pause, resume and abort (#761)

### Bug Fixes
- **auth:** "All organizations" on the device approval page grants every organization (#766)

## v0.42.2 — 2026-11-28

### Bug Fixes
- **github:** a GitHub App deleted on GitHub is forgotten, so it can be created again (#753)

## v0.42.1 — 2026-11-28

### Features
- **github:** remove the stored GitHub App even without a connected account (#754)

## v0.42.0 — 2026-11-28

### Features
- **web:** Connect, Team, Settings and Admin replace the single Settings page; Connect and Team are collapsible groups in the sidebar (#710)
- **web:** app Settings split into Git, Deploy, CI and Danger zone (#713)
- **web:** project settings page with team and delete (#715)
- **web:** members, team members, access drift and project apps are paged (#717)

### Bug Fixes
- **web:** app delete is called Delete app and lives only in Settings; CI back link fixed (#712)
- **web:** each app fact shows in one place; Activity is the event feed (#714)
- **web:** old configuration paths open the Deploy settings tab (#743)
- **web:** calls follow the new API routes and status codes (#716, #718, #719, #720)

## v0.41.0 — 2026-11-28

### Features
- **github:** set the webhook secret of an existing GitHub App (#695)

## v0.40.0 — 2026-11-27

### Features
- **web:** a page per deployment with the CI run it dispatched (#675)
- **ci:** find the CI run a deploy dispatched (#675)
- **web:** pipelines tab, run page and CI activity (#675)

## v0.39.1 — 2026-11-26

### Bug Fixes
- **web:** instance workers' last seen reads offset timestamps

## v0.39.0 — 2026-11-25

### Features
- **web:** show the fix for a protection that cannot act as the GitHub App

### Docs
- say accounts reconnect after the GitHub App is created again

## v0.38.1 — 2026-11-25

### Features
- **web:** drop the app CI page and tab

## v0.38.0 — 2026-11-25

### Features
- **web:** branch protection on Settings, Overview and Activity

### Bug Fixes
- protection keeps release pushes, never widens GitLab access, needs CI for merge checks

## v0.37.0 — 2026-11-25

### Features
- **web:** single-line table rows, no scroll, columns hide per breakpoint; Run CI on the CI tab

## v0.36.1 — 2026-11-25

### Bug Fixes
- **web:** Scopes and CI are app tabs again; Settings is one page with in-page tabs

## v0.36.0 — 2026-11-25

### Features
- **web:** table standard on apps, instance, access, roles, commits and installations
- **web:** table standard on releases, deployments, CI, members, teams and templates
- **web:** scopes show accepted releases and criticality by meaning
- **web:** info badge tinted like the other status tones
- **web:** shared table styles with per-column width, alignment and wrapping

### Bug Fixes
- **web:** scopes actions column within the table's minimum width
- **web:** full value of a cut table cell with rich content

## v0.35.0 — 2026-11-25

### Features
- **web:** CI result of each release on the releases list
- **web:** app Activity as a timeline of the app's events
- **web:** current branch card on Overview with CI and pull request
- **web:** app menu Overview, Releases, Deployments, Activity, Settings

## v0.34.2 — 2026-11-24

### Features
- **web:** the releases list drops the Ready column

## v0.34.1 — 2026-11-24

### Features
- **web:** access empty state names the GitHub connection

### Bug Fixes
- **web:** collapse the releases Ready column into a one-line summary

### Docs
- **changelog:** drop the features #598 reverted from the latest releases

## v0.34.0 — 2026-11-24

### Features
- **web:** import page lists hosts of every kind and shows what each cannot provide
- **web:** setup wizard asks for the setup token, /setup closed once claimed
- **web:** Settings Instance page and no-worker state on jobs
- **web:** invitation Sent, Not sent and Resend in Members
- **web:** change your password from Organization sessions
- **web:** verify a login invitation, role mapping and waiting teams in the import
- **web:** create an API token from Organization, Sessions
- **web:** dashboard redesign with deployments in progress, needs attention and CI coverage (#597)
- **core:** a generated project's owner, author, licence and host come from its user (#589)
- bulk adoption — open install pull requests for many apps at once (#584)
- **web:** the install step shows the detected CI and warnings (#581)
- **web:** Access page under Settings
- **web:** service access client in v1
- **web:** Services under Settings with Connect Sentry
- **core:** a default value on plugin options (#571)
- **web:** an icon for the job project type

### Bug Fixes
- **web:** a sync still running is not reported as done
- **web:** preflight inline and wait for the sync job
- **api:** scope the instance health queue to the caller's organization
- **api:** worker heartbeat migration follows the invitation one as 0026
- **api:** track the instance service and web modules a Flask ignore rule hid
- **web:** keep summary cards equal height and collapse deploy targets into chips (#568)

### Tests
- **web:** /setup redirects once claimed, createAdmin needs the setup token

### Chores
- drop the node_modules link committed by mistake

## v0.33.0 — 2026-11-24

### Features
- **web:** continue with Google on login and invite pages
- **web:** forgot password and reset password pages

### Bug Fixes
- **web:** proxy /api/v1 and /api/auth paths that carry a dot

### Tests
- **web:** Google sign-in paths and status
- **web:** password recovery actions and status

### Build
- **web:** regenerate API types for Google sign-in
- **web:** regenerate API types for password recovery

## v0.32.3 — 2026-11-08

### Bug Fixes
- **web:** regenerate package-lock.json with npm 10 so npm ci finds @emnapi

## v0.32.2 — 2026-11-08

### Bug Fixes
- **web:** regenerate package-lock.json with patched transitive deps
- **web:** bump next, @sentry/nextjs and override glob to 14

## v0.32.1 — 2026-09-27

### Bug Fixes
- **plugins:** seal plugin secrets at rest and never send them back

## v0.32.0 — 2026-09-27

### Features
- **web:** redesign the dashboard

## v0.31.1 — 2026-09-27

### Bug Fixes
- **web:** the app wizard offers plugins' deploy targets

## v0.31.0 — 2026-09-27

### Features
- **plugins:** an option's action may copy a command before opening its page
- **web:** the Configure dialog shows an option's action as a button

## v0.30.3 — 2026-09-19

### Features
- **web:** pick the source host an app uses, in Settings

## v0.30.2 — 2026-09-19

### Bug Fixes
- **web:** source card and summary read every deploy target too
- **web:** the deploy card reads [[deploy.targets]], not only the single target form

## v0.30.1 — 2026-09-19

### Bug Fixes
- **scopes:** nothing is called dev or prod any more

## v0.30.0 — 2026-09-19

### Features
- **releases:** release a component from the web

## v0.29.4 — 2026-09-19

### Bug Fixes
- **web:** a per-request CSP nonce instead of 'unsafe-inline' for scripts

### Build
- **images:** base images pinned by digest, dependencies installed with hashes

## v0.29.3 — 2026-09-19

### Bug Fixes
- **web:** deleting an app from the project page offers the cloud tear-down too

## v0.29.2 — 2026-09-19

### Build
- **web:** package-lock.json level with package.json so npm ci installs

## v0.29.1 — 2026-09-19

### Bug Fixes
- **security:** the medium findings of the audit
- **security:** the high findings of the audit
- **security:** the critical findings of the audit

## v0.29.0 — 2026-09-19

### Features
- **scopes:** a scope is a name, a kind and a criticality — and no scope, no deploy

## v0.28.0 — 2026-09-18

### Features
- **web:** scopes — the app's scopes, New scope, and a deploy that lands on a scope

## v0.27.0 — 2026-09-18

### Features
- **organization:** an owner can delete the organization

### Bug Fixes
- **api:** the app list reads the snapshot, not the clone

## v0.26.0 — 2026-09-18

### Features
- **logs:** every line a job writes is stored as it happens and can be followed live

## v0.25.0 — 2026-09-18

### Features
- **web:** readiness on Releases, the release timeline and the deploy form

## v0.24.1 — 2026-09-18

### Bug Fixes
- one label for a person — the display name, the email only when there is none

## v0.24.0 — 2026-09-18

### Features
- **web:** phones get cards instead of tables, stacked toolbars and footers, wrapping rows

### Bug Fixes
- **web:** a release runs as a job and the form polls it
- **web:** one click, one action — no button fires twice

## v0.23.0 — 2026-09-18

### Features
- a timeline per release and a dashboard for the organization
- **ci:** GitLab CI and Bitbucket Pipelines as embedded runners; Run from the CI tab
- webhooks from the code host trigger the sync

### Refactoring
- **web:** members, teams and template repositories on DataTable; Deploy target and Services on ActionForm

### Chores
- merge master
- merge master

## v0.22.1 — 2026-09-18

### Bug Fixes
- **web:** row menus open above the table, and every column shows from 1024px up

## v0.22.0 — 2026-09-18

### Features
- **web:** one DataTable for Activity, CI, Releases and Deployments, paged on the API

## v0.21.1 — 2026-09-18

### Bug Fixes
- **web:** buttons show the pointer again
- **web:** a dialog keeps focus while its owner re-renders

## v0.21.0 — 2026-09-18

### Features
- **web:** one design for lists, forms and cards — Activity and CI as paginated lists with their own pages
- **web:** version increment as a switch — Patch / Minor / Major with the resulting version under each
- **web:** New deployment without the target card
- **web:** skeletons match the pages; Deployments lists the platform's runs only
- **web:** Releases and Deployments list only, paginated; New release and New deployment pages
- **api:** release as the platform's table — one row per tag, any source, referenced by deployments

### Refactoring
- **web:** release and deploy forms on one grid — two columns, same selects, same summary strip
- **web:** one shape for the action forms — ActionForm, useAction, SegmentedControl

### Chores
- merge master

## v0.20.0 — 2026-09-17

### Features
- **web:** targets on the Deployments tab — live version per stage, deliveries by any executor, verified badge

### Bug Fixes
- **api:** the GitHub App asks to read Actions, and the access check says when it cannot

## v0.19.0 — 2026-09-17

### Features
- **web:** CI tab on the app and CI servers under Settings

### Bug Fixes
- **web:** keep the CI client components off the server-only api client

## v0.18.26 — 2026-09-16

### Features
- **web:** Projects on the phone — shorter header, 48px Import and New project on one row, full-width search with clear and sort, compact cards with icon, name and slug on one row, metadata in two lines

## v0.18.25 — 2026-09-16

### Features
- **web:** Sessions on the phone — token cards with a Revoke button and an Expired badge, session rows with Sign out, the API card with copy inside the field

## v0.18.24 — 2026-09-16

### Features
- **web:** members as cards on the phone; roles as a per-role permission list
- **web:** templates on the phone — compact header, collapsible repositories, full-width search, one-row filters, chip metadata with at most two languages, one-row card footer
- **web:** the release confirmation — repository on its own line, a two-column summary, a checklist, Create release
- **web:** deployment history on the phone — tappable rows, endpoint block, two-column metadata, equal action buttons
- **web:** 16px gutter and a shorter header on the phone; PageHeader takes a short description
- **web:** dialogs fit the phone — full width, capped height with a scrolling body, focus trap and return, body scroll lock, 44px close, equal-width footer buttons

## v0.18.23 — 2026-09-15

### Features
- **web:** the history shows a deploy as soon as it is queued; Deploy waits while the stage has a live run
- **web:** Delete stacks on the cloud on the project dialog; Tearing down status and live refresh on the projects list

### Chores
- merge master

## v0.18.22 — 2026-09-15

### Features
- **web:** Create release card — branch and version on the left, name and notes on the right; no latest checkbox
- **web:** an app being torn down shows the badge and the list refreshes until it is gone
- **web:** delete dialogs — danger icon, compact host and cloud rows, name typed to confirm, solid red Delete
- **web:** ConfirmDialog with icon, submit form, confirm icon and disabled state; danger button; type-to-confirm field

### Refactoring
- **web:** Releases drops the Git references card

## v0.18.21 — 2026-09-15

### Bug Fixes
- **web:** a deleted app leaves the project's list at once — layout revalidated and the router refreshed

## v0.18.20 — 2026-09-15

### Features
- **web:** Also tear down <target> on the delete dialog; tear-down jobs on Deployments

## v0.18.19 — 2026-09-15

### Bug Fixes
- **web:** deployment times render in the viewer's zone — no hydration mismatch against the server's UTC

## v0.18.18 — 2026-09-15

### Features
- **web:** the Target card drops Credentials and Proxy — how a plugin gets credentials is its own business

## v0.18.17 — 2026-09-15

### Features
- **web:** the plugin card shows no values — the form lives in the dialog only; no fixed height
- **web:** a plugin's description is a tooltip by its name; the card shows the slug

## v0.18.16 — 2026-09-15

### Features
- **web:** a plugin's settings open in a dialog from Configure — cards keep one height

## v0.18.15 — 2026-09-15

### Features
- **web:** the plugin's settings form sits on its card — no dialog
- **web:** Git (GitHub, GitLab, Bitbucket) lives on Settings; Integrations gone, Plugins in the sidebar; old paths redirect
- **web:** Plugins page — one card per plugin, Configure drawn from the plugin's declared options
- **web:** Integrations is one page — GitHub, GitLab, Bitbucket built in, then the plugins; /integrations/hosts and /integrations/cloud redirect
- **web:** one card per plugin on Integrations, its form drawn from the plugin's declared options; the AWS card is gone

### Tests
- **web:** plugin cards — configured state, no button without options, save through the action, load failure

## v0.18.14 — 2026-09-15

### Features
- **web:** Integrations → Git — the menu names GitHub, GitLab and Bitbucket instead of "code hosts"

## v0.18.13 — 2026-09-15

### Bug Fixes
- **web:** SubNav receives href, label and exact only — icon components cannot cross into a client component

## v0.18.12 — 2026-09-15

### Bug Fixes
- **web:** key menu items by position — labels may repeat

## v0.18.11 — 2026-09-15

### Refactoring
- **web:** drop the plugin install, remove, switch and restart calls from the API client

## v0.18.10 — 2026-09-15

### Features
- **web:** Organization (teams, members, sessions) and Integrations (code hosts, cloud) as their own sections; features/organization, integrations, account; old paths redirect

### Refactoring
- **web:** lib/api/<context>.ts — v1 assembled from organization, projects, integrations and jobs
- **web:** features/projects gets the list and the apps of a project; features/templates
- **web:** server-only load stays out of the feature index; pages import it directly
- **web:** features/{projects,activity,releases,deployments,configuration} — pages stay in app/, code moves out; ESLint boundaries

## v0.18.9 — 2026-09-15

### Bug Fixes
- **web:** failed() shows a generic message for unexpected errors and names a timeout

### Refactoring
- **web:** the app wizard split into useAppWizard, the five steps and shared parts
- **api:** GitHubAppManifestRequest and AppConfigBody — one name per meaning

### Tests
- **web:** safePath, failed, relativeTime, release helpers, run summaries, the app wizard hook

### Build
- **web:** vitest with Testing Library

## v0.18.8 — 2026-09-15

### Features
- **web:** Configuration edits the platform's copy; Export to repository writes the mirror

### Style
- **web:** escape the apostrophe

## v0.18.7 — 2026-09-15

### Features
- **web:** Releases — Create release form with name, notes and latest, Git references with commits, Release history with row actions
- **web:** release extras through the client; Textarea
- **core:** a release takes a name, Markdown notes above the commit list, and whether it is the latest
- **web:** Deployments — compact run alerts, target summary, expandable history with redeploy
- **web:** the app view knows its organization and project slugs
- **web:** status colours on badges; Hint tooltip rendered through a portal
- **api:** jobs carry version and started_at
- **web:** the Deploy card picks a release; no release, no deploy
- **web:** AWS deploy proxy url under Settings → Integrations

### Bug Fixes
- **web:** the Release card recomputes the next version after a release

### Chores
- merge master

## v0.18.6 — 2026-09-15

### Features
- **web:** Deployments tab — deploy card, target summary, list of runs
- **web:** jobs by kind with stage, dry run and author

### Refactoring
- **web:** overview shows only summary, health, commits and source

## v0.18.5 — 2026-09-15

### Features
- **web:** remove the plugins marketplace page
- **web:** drop the Plugins entry from the navigation

## v0.18.4 — 2026-09-15

### Bug Fixes
- **web:** offer the plugin update whenever latest differs from what is installed, and show both versions

## v0.18.3 — 2026-09-15

### Features
- **web:** Deploy card on the app page — stage, preflight, deploy through a worker job
- **web:** async deploy call and job polling actions

## v0.18.2 — 2026-09-15

### Bug Fixes
- **web:** a removed plugin shows Removed with no actions until the restart

## v0.18.1 — 2026-09-15

### Bug Fixes
- **plugins:** a plugin that failed to load still shows as installed with its error and can be removed

## v0.18.0 — 2026-09-15

### Features
- **web:** /.well-known served from the API
- **web:** Plugins page installs, switches, updates, removes and restarts on a hosted platform; requirements as a collapsible row

### Bug Fixes
- **web:** shorter Plugins page description
- **web:** a plugin card grows alone when its requirements open

## v0.17.0 — 2026-09-15

### Features
- **web:** Plugins marketplace — the index with search, tags, needs, install command, and what the platform runs
- **web:** overview shows the deploy target instead of an always-empty pending-changes card; pending changes become a banner when there are any

## v0.16.1 — 2026-09-15

### Features
- **web:** No CI option when installing the platform on an added repository

## v0.16.0 — 2026-09-15

### Features
- **web:** settings by category — General, People (members, teams), Integrations, Developers; import moves into Projects and Integrations; old paths redirect

## v0.15.3 — 2026-09-15

## v0.15.2 — 2026-09-15

### Bug Fixes
- **web:** forms post, so a native submit never puts a password in the URL
- **web:** allow 'unsafe-eval' in the CSP only in development so react-refresh can hydrate

## v0.15.1 — 2026-09-15

### Chores
- **web:** sync package-lock with package.json so npm ci works in the image

## v0.15.0 — 2026-09-14

### Features
- **web:** settings split into pages — General, Members, Code hosts, Git-flow, API — as a sidebar submenu and tabs on a phone

### Refactoring
- **api:** TokenMinter, ImportGateway and HostConnector.create_github_app take the last orchestration out of the routers; import schemas in schemas/imports

## v0.14.6 — 2026-09-14

### Refactoring
- **api:** routers and schemas by domain — auth, organizations, hosts, projects, apps, catalog, jobs

## v0.14.5 — 2026-09-14

### Refactoring
- **api:** routers by context (workspace, management, auth packages) over api/dependencies; AuthService and the models split by context; delete_through_host on AppRemote
- **api:** the package is app
- the API is its own package under apps/api (action_platform_api): core (abc, access, auth, db, cli, shared), api (FastAPI), repositories, services, schemas; the library no longer ships api extras or api commands; action-platform-api serve|worker|db; shared test fixtures in action_platform.testing

### Build
- **web:** regenerate package-lock

## v0.14.4 — 2026-09-14

### Bug Fixes
- **web:** settings opens for developers: invitations are only fetched by those who may manage the organization

## v0.14.3 — 2026-09-14

### Chores
- **web:** pending changes card says None / N files, Up to date / To commit

## v0.14.2 — 2026-09-14

### Chores
- **web:** every mention of clones and workspaces now speaks of pending changes and the code host
- **web:** 'Working tree' becomes 'Pending changes': the platform holds edits, not a checkout

## v0.14.1 — 2026-09-14

### Bug Fixes
- **web:** project cards show a real 'Updated' time instead of NaN years

## v0.14.0 — 2026-09-14

### Features
- **web:** pick the platform project for each selected GitHub Project

## v0.13.1 — 2026-09-14

### Bug Fixes
- **web:** not-found renders inside the app shell, so a missing project no longer breaks hydration

## v0.13.0 — 2026-09-14

### Features
- **web:** import page lists GitHub Projects and lets repositories go into one project

## v0.12.0 — 2026-09-14

### Features
- **web:** apps always live on a code host: no push button, wizard needs a host, commits and branches always push

## v0.11.3 — 2026-09-14

### Features
- **web:** import page shows what GitHub refused and how to fix it

## v0.11.2 — 2026-09-14

### Features
- **web:** import page explains why an organization is missing and links to the GitHub App install

## v0.11.1 — 2026-09-14

### Bug Fixes
- **web:** a dropped connection during a long action shows a message instead of crashing the page

## v0.11.0 — 2026-09-14

### Features
- **web:** import page: pick a GitHub host and organization, choose repositories, teams and people, follow the job

## v0.10.0 — 2026-09-14

### Features
- **web:** 'also delete the repository' option in the delete dialogs, one dialog for every app removal

## v0.9.2 — 2026-09-14

### Features
- **login:** asks for every scope and every organization by default; the device page lists all scopes as checkboxes, pre-selected and locked by the role; --scope narrows

## v0.9.1 — 2026-09-14

### Bug Fixes
- **web:** forward /api/v1 and /api/auth to the API from the middleware, reading AP_API at runtime — next.config rewrites froze the build-time default and answered 500 in the image

## v0.9.0 — 2026-09-14

### Refactoring
- **web:** catalog rendered from the API — no hard-coded types, stacks or brands; icons from the templates repository

### Chores
- **web:** regenerate the API client types

## v0.8.0 — 2026-09-14

### Features
- **core:** access catalog with labels and descriptions; Releaser.next_version and GitFlow.plan_branch previews

### Refactoring
- **web:** no rule tables left — grants from the session, labels from /api/v1/access, version and branch previews from the API, stable/protected from the branches

### Chores
- **web:** regenerate types; api:types runs the app with a database

## v0.7.2 — 2026-09-13

### Bug Fixes
- **web:** settings never crash on a host access error

## v0.7.1 — 2026-09-13

### Bug Fixes
- **web:** CSP lets the GitHub App manifest form post to github.com and Sentry start its blob worker

## v0.7.0 — 2026-09-13

### Features
- **api:** oauth_app table (0004) — OAuth apps used to connect code hosts live in the database
- **core:** access rules in Python — roles, permissions, scopes, grantable scopes and Grant

### Refactoring
- **web:** stateless — no database, secret, config file or rules; every read and write goes through /api/v1 with the caller's cookie, the API decides
- **web:** /api/v1 and /api/auth rewritten to the API; the proxy route, its helpers and the device forwarders removed
- **web:** sessions, sign-in, device approval, tokens, organizations and member accounts go through /api/auth; the web app keeps only the cookie

### Build
- **web:** drop drizzle, postgres, mysql2 and libsql
- **api:** cryptography for the source-host ciphertext
- **web:** drop better-auth

### Chores
- **web:** regenerate the API client types with the management routes
- **web:** regenerate the API client types with jobs
- **web:** regenerate the API client types with /api/v1
- **web:** regenerate the API client types with /api/auth

## v0.6.13 — 2026-09-13

### Bug Fixes
- **web:** open redirect closed, security headers, HKDF subkeys and audience on tokens, OAuth state bound to the user, timeouts on every outbound call, rate limits, explicit read rules, filtered queries, pool size via env
- **api:** refuse to start without AP_API_TOKEN unless AP_ALLOW_UNAUTHENTICATED=1; tighter CORS; proxy headers; credentials file created 0600; bearer tokens redacted from remote errors

## v0.6.12 — 2026-09-13

### Bug Fixes
- **web:** Bitbucket falls back to member workspaces, the wizard needs a workspace to publish; settings refresh on every modal close and host change

## v0.6.11 — 2026-09-13

### Bug Fixes
- **web:** settings refresh after saving an OAuth app, adding, removing or disconnecting a host
- **web:** a Bitbucket owner that is not a workspace is replaced by one — on Settings and in the wizard

## v0.6.10 — 2026-09-13

### Features
- **web:** Bitbucket Pipelines in the CI choices and labels

### Bug Fixes
- **web:** a Bitbucket connection defaults to a real workspace slug and the wizard sends the namespace it shows

## v0.6.9 — 2026-09-13

### Features
- **web:** Connect a code host as three aligned provider cards with status badges and a structured OAuth error alert

## v0.6.8 — 2026-09-13

### Features
- **web:** CI provider follows the selected source host in the wizard and the import dialog

### Bug Fixes
- **web:** send redirect_uri on the Bitbucket token exchange, which Bitbucket requires once it was sent to authorize

### Docs
- one file per context and topic (start, use, concept, contribute); real routes, tools, flags and tables; access control, API and getting started guides

## v0.6.7 — 2026-09-13

### Features
- **web:** Authorize a device as a full-page card — client, code with copy, fixed permission set, reach incl. all organizations, expiry and error states
- **web:** Connected apps shows which programs use each token
- **web:** all-organization tokens resolve the organization per request; the client name is recorded on every call
- **web:** tokens may span every organization; api_token_client records the programs using a token

### Bug Fixes
- **api:** a fetch the code host refuses fails the sync with a reason instead of a 500

## v0.6.6 — 2026-09-13

### Features
- **web:** Connected apps — your API tokens across organizations and browser sessions, with revocation
- **web:** approve a device code with scope, organization, project and app, within your role
- **web:** token reach (organization, project, app) and role-clamped scopes on /api/v1; organization directory and management endpoints
- **web:** api_token remembers the project or app a token is limited to

## v0.6.5 — 2026-09-13

### Features
- **web:** project apps as cards on mobile, stacked add-repository form
- **web:** mobile header, navigation drawer and bottom navigation below 768px
- **web:** list and revoke your API tokens in Settings
- **web:** choose the token scope when approving a device code
- **web:** scoped JWT tokens for /api/v1 — read, write, release, admin on top of the role
- **web:** api_token table

### Bug Fixes
- **web:** source hosts and template repositories laid out for phones
- **web:** every redirect to login keeps the requested path, so the device code survives sign-in

## v0.6.4 — 2026-09-13

### Bug Fixes
- **web:** send the organization commit identity with every commit, with or without a code host

## v0.6.3 — 2026-09-13

### Features
- **web:** land on Activity with a review-and-merge banner after opening a pull request

### Refactoring
- **web:** drop the manual install and reset actions the API now handles itself

## v0.6.2 — 2026-09-13

### Features
- **api:** report the api component version in /api/version and Sentry; sidebar shows web, api and lib versions
- **web:** report unexpected server action failures to Sentry through one Result helper
- **web:** reset to remote from the app header when a sync is blocked by local commits

### Chores
- strip comments from the generated API client and the git hooks

## v0.6.1 — 2026-09-13

### Features
- **web:** optional Sentry reporting with the DSN read at runtime from SENTRY_DSN

### Bug Fixes
- **web:** app page offers to install the platform files instead of a 404 when the clone lost platform.toml
- **web:** drop public/icon.svg, which conflicted with the app/icon.svg favicon route

## v0.6.0 — 2026-09-13

### Features
- **web:** commit identity per organization, set in setup and settings, sent with every platform commit

## v0.5.5 — 2026-09-13

### Bug Fixes
- **web:** server actions never throw past their boundary; request errors are logged as JSON; platform git email cloud@actionplatform.io

## v0.5.4 — 2026-09-13

### Bug Fixes
- **api:** commits on the platform are authored by the signed-in user, with a platform default identity

## v0.5.3 — 2026-09-13

### Bug Fixes
- list and discard uncommitted changes in the workspace, undo release writes when the commit fails, show the sync error

## v0.5.2 — 2026-09-13

### Bug Fixes
- **web:** apps without a remembered host pick the organization's matching host before push, release and pull request

## v0.5.1 — 2026-09-13

### Bug Fixes
- **web:** release preview and run return the error instead of throwing, so production shows the cause

## v0.5.0 — 2026-09-13

### Features
- **web:** settings redesign — structured source hosts with permissions and selected repositories, roles matrix, api card, collapsible git-flow; responsive panels, dialogs and tables

## v0.4.4 — 2026-09-13

### Bug Fixes
- **web:** create the GitHub App as public so it can be installed on any organization; say so when GitHub skips the account picker
- **web:** the wizard lists every GitHub installation, disabling the ones that cannot create repositories and saying why

## v0.4.3 — 2026-09-13

### Features
- **web:** namespace choice for GitLab groups and Bitbucket workspaces when creating an app, with the same access check as GitHub

### Bug Fixes
- **gitlab:** authenticate API calls with Authorization: Bearer so OAuth tokens work, not only personal access tokens
- **web:** Connect uses OAuth authorization so every organization can connect even when the GitHub App is already installed; Install is a separate action
- **web:** GitHub App installs carry the organization in a signed state instead of relying on the session's active organization
- **web:** pick the GitHub organization from the app's installations when creating an app

## v0.4.2 — 2026-09-13

## v0.4.1 — 2026-09-13

### Bug Fixes
- **web:** GitHub install link opens the account picker even when the app is already installed elsewhere

## v0.4.0 — 2026-09-13

### Features
- **web:** repository owner per source host — set from the GitHub installation on connect, selectable in Settings
- **web:** send AP_API_TOKEN to the API from the client and the /api/v1 proxy

## v0.3.0 — 2026-09-13

### Features
- **install:** LAST_VERSION starts at 0.0.0 or at the newest tag; app header prefers the registered name
- **install:** work without a detectable language; language choice when importing from the web
- import a repository without platform.toml — install on add from the web, CLI/MCP, then commit on a branch with a pull request
- **web:** GitHub access check per host — installations, permissions and what blocks repository creation
- **templates:** any git repository can be a template source — copied as-is, platform files added when missing
- **web:** template repositories per organization, source-aware catalog, wizard, configuration and proxy

### Bug Fixes
- **templates:** a plain repository template resolves under any type; the chosen type wins
- **templates:** plain repositories get a Repositories category and resolve without a stack

## v0.2.2 — 2026-09-13

### Bug Fixes
- **api:** clone and sync private repositories with the source host credentials

## v0.2.1 — 2026-09-13

### Bug Fixes
- **web:** override postcss to 8.5.x for next (CVE-2026-45623, CVE-2026-73646)

## v0.2.0 — 2026-09-13

### Features
- **web:** teams, members, editable configuration, activity pull requests, role-gated ui
- **ui:** custom select, loader, skeletons, page transition and portal dialogs
- **web:** permissions, teams, invitations, pull request and release sync libraries
- **web:** teams, pull requests and last-synced schema with migrations 0006-0008

## v0.1.9 — 2026-09-12

### Features
- the Action Platform logo — favicon, sidebar, auth and setup pages, README

## v0.1.8 — 2026-09-12

### Features
- **web:** disconnect a connected account and remove an OAuth app

## v0.1.7 — 2026-09-12

### Bug Fixes
- **web:** accept the GitHub App install callback without state; login honours next

## v0.1.6 — 2026-09-12

### Bug Fixes
- **web:** external URLs come from PUBLIC_URL, not the container's request origin

## v0.1.5 — 2026-09-12

### Bug Fixes
- **web:** trust both schemes of the public host

## v0.1.4 — 2026-09-12

### Features
- **web:** create the GitHub App through the manifest flow — no manual OAuth app

### Chores
- strip comments from source, configs and workflows; nextCookies last

## v0.1.3 — 2026-09-12

### Bug Fixes
- **web:** run boot migrations once — in-flight promise and advisory lock
- **web:** add public/ (robots.txt) so the image build has it

## v0.1.2 — 2026-09-12

## v0.1.1 — 2026-09-12

### Features
- **web:** setup wizard, organizations › projects › apps, create-app wizard, templates catalog, code hosts, device approval
- **web:** monochrome design system — primitives, dialogs, sidebar with org switcher, brand icons
- **web:** multi-engine db (sqlite/pg/mysql), runtime config, auth with orgs/device/bearer, encrypted source hosts, oauth
- **web:** login, projects, project detail with release/deploy panels, templates, settings
- **web:** UI primitives, sidebar, page header, user menu, api-offline banner
- **web:** typed API client from OpenAPI, auth and db wiring

### Refactoring
- **core:** split into manifest, scaffold, flow and release packages; providers/source registry

### Docs
- web app and platform README — self-host, hierarchy, layout
- apps/web README and the browser section in the main README

### Build
- **web:** tailwind v4, simple-icons, better-auth plugins, per-engine drizzle configs, standalone output
- **web:** Next.js 15 app in apps/web — Tailwind v4, drizzle, better-auth, openapi-typescript

### Chores
- **platform:** declare web and api release components
- **web:** ignore tsbuildinfo
