# Changelog

## v0.106.0 — 2026-12-19

### Features
- **api:** count what each enabled service keeps (#2440) (#2442)
- **api:** close idle agent sessions as done after 10 minutes (#2439)

### Bug Fixes
- **deploy:** refuse a deploy whose target cannot receive the workload environment (#2457) (#2458)
- **api:** skip release writes when nothing changed (#2448)
- **deps:** relax the click floor so the all-plugins API image builds (#2435)

### Chores
- **deploy:** pin ap-build v0.6.0 in the api image (#2454) (#2455)
- **api:** lock apx-aws 1.1.5 (#2445) (#2446)

## v0.105.0 — 2026-12-19

### Features
- **agents:** record milestone, review, decision and blocker events on sessions (#2419) (#2425)
- **cli:** agent session hooks spool offline and fall back to the organization (#2395) (#2396)
- **cli:** estimate the token cost of agent sessions (#2380)
- **api:** agent sessions of the organization and idle expiry (#2378) (#2379)
- **mcp:** tell agents how sessions are recorded and when to open one (#2374) (#2377)

### Bug Fixes
- **api:** follow a renamed or transferred repository on sync (#2415) (#2422)
- **types:** type the GitHub rollup tables and the MCP flow results (#2410) (#2414)
- **api:** answer a typed error when installing on apps add fails (#2408) (#2413)
- **plugins:** pip arguments and click floor for plugin install (#2398)
- **flow:** branches_start answers a git failure instead of a 500 (#2386) (#2406)
- **secrets:** send checked_at with its UTC offset and read legacy values as none (#2387) (#2405)
- **release:** host without branch rules API is not a release failure (#2399)
- **scaffold:** name apps_configure when an overlay refuses the project's ci (#2391) (#2404)
- **flow:** start the sync branch from the stable branch (#2390) (#2403)
- **mcp:** read worktree=true as the default place and resolve paths from the project (#2385) (#2400)
- resolve a dash project on app routes; organization on branches_sync (#2381, #2384) (#2394)

### Docs
- report checks from a CI you run yourself (#2420) (#2421)
- **aws-lambda:** the deploy workflow runs only when dispatched (#2389) (#2407)
- agent sessions by hooks, by the server, and by hand (#2393) (#2397)
- review use, contribute and MCP reference against the code (#2368) (#2375)
- correct concept, start, guide and reference docs (#2367) (#2373)

### Tests
- **api:** prove Connect data never crosses organizations (#2363) (#2364)

### Chores
- **api:** bump apx-aws to 1.1.2 (#2426) (#2427)

## v0.104.1 — 2026-12-18

### Bug Fixes
- **agent-sessions:** close a session after its worktree is gone (#2361)

## v0.104.0 — 2026-12-18

### Features
- **cli:** skip hook start when agent hooks are opted out (#2357) (#2358)
- **live:** dynamic task steps (#2343) (#2349)

### Bug Fixes
- **api:** write release rows in tag order to avoid sync deadlock (#2354) (#2355)
- **api:** free the request connection before the CI pages read the app config (#2350)
- **api:** upsert CI runs with one conflict-safe insert (#2347)

### Chores
- **api:** pin action-platform 0.103.0 (#2333) (#2335)

## v0.103.0 — 2026-12-17

### Features
- agent sessions visibility setting per project (#2312) (#2320)
- agent sessions open, record and close on their own (#2311) (#2317)

### CI
- automate the release chain (images, deploy, health, rollback) (#2316)

### Chores
- revert the automatic release chain (#2319) (#2322)
- **api:** pin action-platform 0.102.0 (#2307) (#2308)

## v0.102.0 — 2026-12-17

### Performance
- **lib:** read GitHub team and repository grants concurrently (#2295) (#2296)
- **lib:** read GitHub repository checks concurrently (#2293) (#2294)

### Chores
- **api:** pin action-platform 0.101.0 (#2277) (#2278)

## v0.101.0 — 2026-12-16

### Features
- **cli:** live push and live status for Action Studio (#2274)
- **api:** live module, tasks and routines from Action Studio in real time (#2273)

### Chores
- **api:** pin action-platform 0.100.0 (#2266) (#2267)

## v0.100.0 — 2026-12-16

### Features
- **web:** owner-only Connect and Settings, expandable permissions table (#2253) (#2264)
- **access:** permission registry with owner-only connect.manage and settings.manage (#2257)

### Bug Fixes
- align platform.toml scopes and deploy stages with the hosted scopes (#2255) (#2256)
- **hub:** yank follows hub.admin at the item's level (#2260) (#2263)
- **hub:** label the instance's official plugins with an official scope (#2251) (#2254)

### Tests
- **mcp:** accept the plugins domain for plugin tools (#2261) (#2262)
- **api:** prove another organization cannot reach a tenant's data (#2258) (#2259)

### Chores
- **api:** require action-platform 0.99.0 (#2246) (#2247)

## v0.99.0 — 2026-12-16

### Features
- live health per scope on the app Overview (#2239)
- operational links (runbook, logs, metrics, docs) per app on the Overview (#2238)
- team on-call contact and support channel on the app Overview (#2237)

### Bug Fixes
- **test:** pin the network policy in ProbeTest (#2241) (#2242)
- **api:** prove GitHub App webhook routing per organization (#2235)
- **test:** pin the rate limit window in InvitationLimitsTest (#2231) (#2232)

### Docs
- **mcp:** generate a visual map of the tool catalog (#1834) (#2236)
- deploy order release, docker target, dokploy (#2233)

### Build
- **docker:** stop duplicating toolchains in the worker image (#1666) (#2182)

### CI
- dispatch the image workflow on a release tag, never on a tag push (#2233)

### Chores
- declare the api and web images as docker deploy targets (#2233)
- **api:** require action-platform 0.98.2 (#2228)

## v0.98.2 — 2026-12-16

### Features
- **platform:** teach that a deploy is dispatched, never started by a release or a tag (#2221)

### Bug Fixes
- **platform:** type the trigger scan of a deploy workflow (#2221)

### Chores
- **api:** lock apx-aws 1.1.1 and apx-dokploy 0.10.0 (#2224)
- **api:** require action-platform 0.98.1 (#2224)

## v0.98.1 — 2026-12-16

### Bug Fixes
- **mcp:** list one name per operation and leave deprecated aliases out of tools/list (#2206)
- **api:** keep the [[scopes]] block when exporting the manifest into the clone (#2218)
- **api:** name the cause of nothing to commit and of a missing MCP argument (#2207)
- **api:** return the repository's platform.toml and name what the manifest omits (#2200)
- **mcp:** write platform.toml into the clone on apps_configure (#2201)
- **feedback:** say the limit, the count used and the retry time when feedback is rate limited (#2208)
- **release:** warn when a dry run has no commits since the last tag (#2204)
- **release:** warn when a deploy target declares no stages (#2203)
- **api:** list the declared deploy targets and the latest release tag of an app (#2202)
- **mcp:** deployments_wait defaults to 60 seconds and points to deployments_status (#2205)
- **api:** join the queued job when ensure loses the dedupe race (#2194) (#2198)
- **api:** return the request connection to the pool before a pipeline calls its CI (#2195) (#2196)

### Performance
- **api:** read the app snapshots of a listing in one query (#2193) (#2197)

### Tests
- **release:** use a mock for the empty compare (#2204)
- **mcp:** read the wait timeout from the input schema (#2205)

## v0.98.0 — 2026-12-15

### Features
- **deploy:** end a job deploy with its build's result and log tail (#2188)
- **ci:** list every Jenkins job and the code host's runs in the app's CI (#2187)

### Bug Fixes
- **ci:** find an app's pipeline by the last part of its path (#2186)

## v0.97.0 — 2026-12-15

### Bug Fixes
- **api:** let organizations that share a GitHub App rotate its webhook secret (#2183)
- **api:** invite existing accounts on organization import (#2181)

### Refactoring
- **core:** compare repository identity in one helper (#1664) (#2180)
- **plugins:** remove unused event delivery (#1665) (#2179)

## v0.96.0 — 2026-12-15

### Features
- **mcp:** prune merged branches and show their pull request state (#2175)
- **mcp:** expose the organization protection default in the MCP and CLI (#2173)
- **mcp:** start a branch in a worktree under .worktrees (#1701) (#2174)
- **mcp:** update and delete teams, teams CLI commands (#2176)

## v0.95.0 — 2026-12-15

### Features
- **plugins:** set a plugin's plain options, never a secret (#1926) (#2169)

## v0.94.0 — 2026-12-15

### Features
- **mcp:** next_actions reads where an app stands in the flow and suggests the next tools (#1836) (#2166)
- **mcp:** serve the concept docs as mcp://docs resources (#1841) (#2168)
- **mcp:** next_steps in tool answers and refusals that name the missing permission (#1837) (#2163)
- **deploy:** per-stack deploy lock (#2161) (#2162)
- **hub:** list the plugins-index plugins as read-only hub items (#1871) (#2160)

### Bug Fixes
- **deploy:** read the stack lock key from the shipped release (#2164) (#2165)
- **templates:** ship the official templates and plugins index with the package (#1993) (#2158)
- **deploy:** accept a component release by its version (#1913) (#2157)

### Refactoring
- **mcp:** one convention for the tools both servers serve (#1842) (#2159)

### Tests
- **mcp:** evals of tool selection with golden prompts (#1840) (#2167)

## v0.93.0 — 2026-12-14

### Features
- follow the event stream from the CLI and poll it from the MCP (#2139) (#2145)

### Refactoring
- **secrets:** runtime tokens under services secrets tokens and the policy under secrets policy (#2111) (#2152)
- **services:** add services add and list, keep service and apps_service as legacy names (#2107) (#2153)
- **registry:** invitations and team members as nested resources (#2110) (#2150)
- **context:** rename add, edit and remove to create, update and delete (#2106) (#2151)
- **cli:** add the branches and pull-requests groups with the registry verbs (#2112) (#2149)
- **registry:** name the prompt operations prompt and keep fix for the one that changes code (#2109) (#2143)
- **cli:** register the apps group with get and keep app as a legacy alias (#2108) (#2147)
- **cli:** declare every old CLI name in the registry (#2113) (#2144)

### Tests
- **api:** smoke test of agent sessions and the event stream (#2141) (#2148)

### Chores
- **api:** bounded retention for platform events (#2138) (#2142)

## v0.92.0 — 2026-12-14

### Features
- proposed context entries from agent session summaries (#2131)
- agent session events and session_id on git-flow calls (#2130)
- agent sessions resource (#2129)
- **api:** list each app's clone url and default branch in projects (#2128)

## v0.91.0 — 2026-12-14

### Features
- **secrets:** read values only through the runtime token and drop token issuing from the MCP (#2122)
- move an app's secrets under services secrets in the CLI and the MCP (#2120)
- **core:** declare nested resources in the operation registry (#2115)
- **access:** split secrets.manage into view, write, delete, token and audit

### Bug Fixes
- no failed row for a deploy refused on an observed scope; readiness checks the CI job (#2121)
- **api:** answer a structured error when apps_add cannot clone (#2117)
- **auth:** keep the device page code input empty (#2116)

### Docs
- describe the split secrets permissions

### Tests
- **access:** a read token carries secrets.view

## v0.90.0 — 2026-12-14

### Features
- **lib:** expose reset on apps_sync and add app sync to the CLI

### Bug Fixes
- **api:** make a reset sync re-read platform.toml and its deploy targets
- **api:** adopt a platform.toml first seen on a work branch once the default branch syncs

## v0.89.0 — 2026-12-13

### Features
- **gitflow:** fail commits and PR text that reference AI (#2088) (#2089)
- **api:** handle installation webhooks and expose an installations version (#2079) (#2090)
- **cli:** archive and reactivate projects and apps from the CLI and MCP (#2083)
- **api:** import repositories archived on the code host as archived apps (#2087)
- **api:** list the GitHub App installations with the app token (#2078) (#2085)
- **api:** leave archived projects and apps out of metrics, scans and scheduled jobs (#2084)
- **api:** send the GitHub App setup back to the install step after creation (#2074) (#2075)
- **api:** keep the GitHub App owner avatar and page from the manifest conversion (#2067) (#2073)
- **api:** installation avatar, status and links in the GitHub access report (#2066)
- **api:** archive and reactivate projects and apps (#2076)
- **api:** file plugins under Connect by entry-point slug (#2055) (#2059)

### Bug Fixes
- **api:** renumber the archived migration and seed the legacy prefix test without current models (#2080)

### Docs
- point plugin references at apx-aws (#2057) (#2058)

### Build
- **api:** bundle apx-aws 1.0.0 in place of apx-aws-lambda and apx-aws-amplify (#2056) (#2060)

## v0.88.0 — 2026-12-13

### Breaking Changes
- **secrets:** remove the built-in AWS SSM backend (#2052) (#2053)

### Features
- **secrets:** connect AWS SSM Parameter Store with one click, like AWS Lambda (#2017) (#2019)
- **ci:** select the tests a pull request can affect (#2024) (#2035)

### Bug Fixes
- **protection:** never let the code host delete main, master or develop on merge (#2050) (#2051)
- **api:** join the live job when enqueue loses the dedupe race (#2042) (#2043)
- **api:** free a Database once its app is gone (#2027) (#2029)

### Performance
- **api:** reuse a prebuilt app registration in tests (#2026) (#2034)
- **api:** hash test passwords with a cheap scrypt cost (#2025) (#2032)

### Docs
- reword the README so it does not read like an internal developer platform (#2040) (#2041)
- simplify the README (#2036) (#2037)

### Tests
- **api:** build FastAPI route state once per test process (#2023) (#2033)

### CI
- balance test shards by recorded duration (#2028) (#2030)

## v0.87.1 — 2026-12-12

### Bug Fixes
- **api:** end readiness blocked when the CI runner plugin is missing (#1973) (#2007)
- **api:** keep a long-lived head branch the code host deletes on merge (#1971) (#2006)

## v0.87.0 — 2026-12-12

### Features
- **web:** app Services tab with secrets, runtime tokens and access log (#1998) (#1999)
- **web:** Connect > Secrets page for the secrets backend connection (#1947) (#1997)
- **secrets:** inject the runtime token and API URL on deploy (#1959) (#1994)

### Bug Fixes
- **ci:** let the changes job read repository contents (#1995) (#1996)

## v0.86.0 — 2026-12-12

### Features
- **secrets:** built-in AWS SSM Parameter Store backend (#1948) (#1988)
- **secrets:** optional allowed networks on runtime tokens (#1982) (#1989)
- **secrets:** optional expiry on runtime tokens (#1981) (#1987)
- **api:** share rate limits and lockouts across API workers (#1980) (#1986)

### Refactoring
- **services:** flatten secrets into feature subpackages inside the services layers (#1984) (#1985)

### Docs
- **secrets:** link the Python SDK from the Secrets page (#1975) (#1976)

## v0.85.1 — 2026-12-12

### Bug Fixes
- **scaffold:** treat empty templates variables as unset and name the source in a missing index (#1965) (#1968)
- **scaffold:** adopt an existing empty GitHub repository on push (#1964) (#1966)

## v0.85.0 — 2026-12-12

### Features
- **secrets:** runtime token and read endpoint (#1945) (#1961)
- **release:** name the next step after a release and when one is refused (#1958) (#1960)

## v0.84.0 — 2026-12-12

### Features
- **secrets:** service model, backend plugin interface, connections and management API (#1942) (#1955)

### Refactoring
- **web:** remove Notifications and Observability from Connect, rename CI to Pipelines (#1943) (#1944)

### Chores
- **web:** remove orphaned Sentry connect UI and stale Connect docs (#1950) (#1951)

## v0.83.1 — 2026-12-12

### Features
- **web:** move Connect to the Organization group for org managers (#1932) (#1934)
- make the bundled plugins optional in the API image (#1928)

### Bug Fixes
- **api:** pending edits no longer block branches_start or revert merged work (#1925) (#1935)
- **mcp:** branches_audit audits a local checkout and says what it checked (#1919) (#1933)
- **release:** ask the host again to delete the release branch and report one that stays (#1696) (#1931)
- **rest:** ask a GET again when the host answers 502, 503 or 504 (#1710) (#1930)
- **flow:** start_branch is idempotent and survives a failure after the push (#1700) (#1929)

## v0.83.0 — 2026-12-12

### Features
- **feedback:** local feedback tool in the CLI and the local MCP (#1918) (#1921)

## v0.82.1 — 2026-12-11

### Bug Fixes
- **api:** file feedback on the main repository with the token the platform already holds (#1910) (#1911)

### Docs
- **mcp:** scope feedback_send to the platform and document the hub (#1915) (#1916)

## v0.82.0 — 2026-12-11

### Features
- **mcp:** feedback_send tool files agent feedback as an issue (#1906) (#1907)

### Chores
- **api:** require action-platform 0.81.2 (#1903) (#1904)

## v0.81.2 — 2026-12-10

### Bug Fixes
- **flow:** refuse a merged head only when its commit is the branch head (#1900) (#1901)

### Chores
- **api:** require action-platform 0.81.1 (#1897) (#1898)

## v0.81.1 — 2026-12-10

### Bug Fixes
- **flow:** refuse to open a pull request for a head that was already merged (#1892) (#1895)
- **flow:** propose and open a pull request from develop (#1890) (#1893)
- **api:** move the platform clone to the pushed branch (#1891) (#1894)

### Chores
- **api:** require action-platform 0.81.0 (#1883) (#1884)

## v0.81.0 — 2026-12-10

### Features
- **mcp:** remote MCP tools for the hub (#1858) (#1880)
- **hub:** windsurf target adapter (#1870) (#1881)
- **hub:** copilot target adapter (#1869) (#1879)
- **hub:** qwen target adapter (#1868) (#1878)
- **hub:** hub CLI commands (#1857) (#1876)
- **hub:** chatgpt target adapter (#1867) (#1877)
- **hub:** gemini target adapter (#1866) (#1874)
- **hub:** cursor target adapter (#1865) (#1873)
- **hub:** services, routes, permissions and audit (#1855) (#1863)
- **hub:** codex target adapter (#1864) (#1872)
- **hub:** targets core and the claude adapter (#1856) (#1862)
- **hub:** model, migration and repositories (#1853) (#1861)
- **hub:** quality linter, score and gate as a shared lib (#1854) (#1860)

## v0.80.0 — 2026-12-10

### Features
- **mcp:** remote prompts for access, members, security, held changes, ci and delivery (#1833) (#1846)

### Bug Fixes
- **api:** big ci_run.duration_ms and a post-push sync that cannot fail the job (#1850)

### Docs
- **mcp:** permissions, roles, workflows and troubleshooting in use_mcp (#1832) (#1848)
- **mcp:** describe every tool argument and keep it that way (#1831) (#1847)

## v0.79.0 — 2026-12-10

### Features
- **mcp:** capabilities, mcp_doctor, toolsets, glossary and whats-new resources (#1844)

## v0.78.0 — 2026-12-10

### Features
- **core:** name the scope that publishes an observed target when its deploy is refused (#1822) (#1824)
- **api:** limit and filter the deployments list and summarize each scope (#1815)
- **cli:** accept --dry-run as the explicit default of every --yes command (#1810) (#1812)

### Docs
- **mcp:** say a configured server loads in a new session and how to check it (#1820) (#1821)

### Tests
- **cli:** repeat dry-run deploys and assert nothing is left behind (#1818) (#1819)

## v0.77.0 — 2026-12-10

### Features
- **ci:** strip console annotations, cap the window and tail pipelines logs (#1804) (#1808)
- read and change context entries from the CLI and MCP (#1806)
- **api:** keep context entries on apps and projects (#1800)

### Bug Fixes
- **api:** reconcile observed deployments on their own and flag stale ones (#1807)

## v0.76.0 — 2026-12-10

### Features
- **mcp:** serve more than one profile from one server (#1795) (#1796)

### Bug Fixes
- **core:** retry a GET once when the provider drops the connection (#1798) (#1799)

## v0.75.1 — 2026-12-09

### Bug Fixes
- **api:** give a job recorded as already run its outcome line in the log (#1792)
- **release:** tag a release merged outside the release job instead of bumping again (#1788)

## v0.75.0 — 2026-12-09

### Features
- **mcp:** serve jobs and connections only with --admin (#1719) (#1778)

## v0.74.1 — 2026-12-09

### Features
- **pipelines:** cancel and retry a CI run through the platform (#1779) (#1782)

### Chores
- **api:** require apx-aws-lambda 3.1.0 (#1780) (#1781)

## v0.74.0 — 2026-12-08

### Features
- **api:** projects listing returns each app's CI kind (#1774) (#1775)
- **cli:** metrics query and delivery without a project (#1720) (#1773)
- **cli:** logs, traces and alerts resources (#1764) (#1770)
- **api:** observe driver contract and the app's observe endpoint (#1763) (#1765)

### Bug Fixes
- **release:** resume a left release branch and open pull request, publish before cleanup (#1766) (#1771)

### Refactoring
- **mcp:** resource_verb names for the remaining tools (#1722) (#1772)

## v0.73.0 — 2026-12-08

### Features
- **cli:** metrics delivery replaces insights (#1720) (#1760)
- **cli:** scopes list, get, create, update, delete (#1718) (#1758)
- **cli:** pipelines resource replaces ci (#1717) (#1757)
- **cli:** releases resource with resource_verb tools (#1716) (#1756)
- **cli:** deployments resource with resource_verb tools (#1715) (#1755)
- **core:** operation registry with resource_verb names (#1714) (#1754)

### Refactoring
- **cli:** jobs and connection move under hidden admin (#1719) (#1759)

### Tests
- **mcp:** check the resource catalog on both servers (#1722) (#1761)

## v0.72.0 — 2026-12-08

### Features
- **deploy:** audited --skip-gate for dispatched targets, gate vs package failure (#1729)
- **flow:** name why a pull request is blocked (#1741)
- **cli:** merge --yes checks the gates and merges in one call (#1737)
- **ci:** read queue, executors and run status through the platform (#1732)
- **cli:** app list and app commands that accept an app name (#1735)

### Bug Fixes
- **gitflow:** validate git hooks on install and report broken ones (#1738)
- **cli:** deploy and readiness take --app and name the missing app context (#1734)
- idempotent release per commit and no job ending with an empty log (#1742)
- **release:** refuse while a promotion into the stable branch is open; warn when it moved past a stable tag (#1727)
- **cli:** create release branches through the platform as its GitHub App (#1725)

### Refactoring
- **remote:** app_link resolves the app through find_app (#1749) (#1750)

### Docs
- **community:** add Discussions forms and point the issue chooser at them (#1743) (#1744)

## v0.71.0 — 2026-12-06

### Features
- **access:** default repository settings for the organization (#1694) (#1711)

## v0.70.0 — 2026-12-06

### Features
- **access:** set repository settings across the organization (#1694) (#1706)

## v0.69.0 — 2026-12-06

### Features
- **api:** reserve creating, updating and deleting release/** for the GitHub App (#1683) (#1691)
- **api:** write branches, tags and merges on GitHub as the GitHub App (#1688) (#1689)
- **protection:** block force pushes on release branches and report release and deletion rules (#1677) (#1682)
- **api:** enforce git-flow protection by default (#1679) (#1680)

### Bug Fixes
- **api:** build OAuth callbacks only from the public URL (#1675)

### Refactoring
- **access:** host-neutral repository settings and branch protection (#1702) (#1703)

### Chores
- **api:** require action-platform 0.68.0 (#1671) (#1672)

## v0.68.0 — 2026-11-30

### Bug Fixes
- action-platform destroy obeys the platform on a linked project (#1651) (#1652)

### Chores
- **api:** require action-platform 0.67.0 (#1648) (#1649)

## v0.67.0 — 2026-11-30

### Features
- **api:** audit org role changes, members created with a password and each import invitation and seat (#1637) (#1640)

### Bug Fixes
- the CLI and local MCP refuse to run locally an app the token does not reach (#1635) (#1644)
- **api:** a sync holds a merged platform.toml's targets and protection for a frozen scope until the freeze lifts (#1636) (#1643)

### Docs
- qualify the relaxing-overrides SQL with the governance schema (#1645) (#1646)

### Chores
- **api:** require action-platform 0.66.0 (#1638) (#1639)

## v0.66.0 — 2026-11-30

### Features
- record approval.executed when an approved request runs (#1619) (#1628)
- **web:** remove the Admin page; plugins are configured only under Connect (#1631)
- **api:** audit events for invitations, imports, members, teams and default protection (#1626)

### Bug Fixes
- a project's approval policy can only harden the organization's (#1616) (#1633)
- **api:** a frozen scope's deploy targets cannot be repointed, added or removed (#1617) (#1630)

### Chores
- **api:** require action-platform 0.65.0 (#1623) (#1624)

## v0.65.0 — 2026-11-30

### Features
- the CLI and the local MCP tools obey freezes and approvals on a linked project (#1621)
- request approval for a hotfix during a freeze (#1581) (#1595)
- **api:** a member leaves an organization on their own (#1603) (#1612)
- **web:** trim the app overview to health, branch and recent activity (#1575)
- **web:** environments, activity, readiness, ownership and dependencies on the app overview (#1563) (#1571)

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
- **api:** a direct commit onto a protected branch needs app.release (#1580) (#1589)
- **api:** only an owner seats an owner and only a pending invitation is canceled (#1578, #1579) (#1588)
- **api:** a token limited to one organization reaches only that organization (#1577) (#1587)

### Refactoring
- **api:** move the governance tables to the Postgres schema governance (#1567)
- **api:** move approvals, approval policies and freezes into modules/governance (#1562)

### Chores
- **api:** require action-platform 0.64.0 (#1557)

## v0.64.0 — 2026-11-30

### Features
- **web:** compact Calendar layout with the freeze form in the side column (#1552)
- **web:** approvals of releases, merges, team and settings changes (#1545)
- **remote:** migrate_name tool and deployments migrate-name command (#1373)
- **api:** migrate name moves a scope's AWS resources to ap-<org>-<app> (#1373)

### Bug Fixes
- **naming:** sign ap-<org>--<app>- so one app's prefix never starts another's names (#1507) (#1510)
- **api:** refuse Migrate name when the old resources hold data (#1373)
- **api:** name the connect stack when a target cannot say which domains it owns (#1373)

### Docs
- Migrate name refuses old resources that hold data (#1373)
- **remote:** migrate_name is refused while the old resources hold data (#1373)
- migrate name of a scope's AWS resources (#1373)

### Chores
- **api:** require action-platform 0.63.0 (#1547)

## v0.63.0 — 2026-11-30

### Features
- **api:** hold app settings changes for an approval (#1541)
- **api:** hold team membership changes for an approval (#1540)
- **api:** hold merges to the default branch for an approval (#1539)
- **api:** hold releases for an approval (#1538)
- deliver approval events to bundled plugins (#1527)
- **web:** Policies page for approval policies (#1528)
- **web:** Approvals list, request page and waiting deploy (#1526)
- **mcp:** list_approvals and decide_approval remote tools
- **remote:** read and decide approval requests
- **api:** approval request routes
- **api:** approval policy routes and preview
- **api:** approval policies and who they resolve to
- **api:** approval policy and request tables
- **mcp:** list_freezes remote tool
- **remote:** read the freezes of the organization
- **api:** a forced deploy no longer passes a freeze
- **api:** hold deploys to a frozen scope as a readiness check
- **api:** store freeze windows and the organization's time zone
- **api:** store why a deploy was forced on the deployment
- **core:** redact masks known values verbatim before the secret shapes (#1495)

### Bug Fixes
- **api:** deliver approval events only with the organization's own plugin options (#1537)
- **api:** require app.release when services or install rewrite production deploys
- **api:** require app.release to change production deploys through the manifest and cloud routes
- **remote:** read the code and message of a coded API refusal
- **api:** force needs project.manage and a reason; guarded scopes check readiness first
- **api:** require app.release or project.manage to change what production deploys
- **remote:** accept a member row without an e-mail
- **api:** show member e-mails only to whoever may see them
- **api:** require org.manage to test a CI server or probe a code host
- **api:** refuse turning branch protection off through platform.toml
- **api:** require project.manage to turn branch protection off
- **api:** a job of no organization exists only for whoever sees the instance (#1491)
- **api:** legacy /api/apps routes answer only a caller the gate identified, never the shared token alone (#1492)
- **api:** require app.release to change the CI job or run one that deploys
- **api:** mask secrets in job logs before they are stored and when served (#1495)
- **deploy:** a git-source compose deploys from the api release tag with its image pins (#879)

### Docs
- the approvals context, its routes, jobs and MCP tools
- deploys, freezes and access control under approval policies
- approval policies and requests
- the list_freezes MCP tool
- forcing does not pass a freeze
- the Calendar page and the time zone setting
- freeze and calendar routes, who manages freezes
- freeze windows and the scope.freeze readiness check
- document app.release on the services and install routes
- document app.release on the manifest and cloud routes
- the write-permission guard test
- forcing a deploy and unchecked releases on guarded scopes
- production scopes, targets and runtime need release or project manage
- who sees member e-mail addresses
- testing a CI server and probing a host take org.manage
- a platform.toml that turns protection off takes project.manage
- turning branch protection off takes project.manage
- **access:** jobs of no organization are for instance owners (#1491)
- AP_API_TOKEN is not an identity and reaches no app route (#1492)
- CI job changes and deploying runs need app.release
- **api:** job log lines are masked (#1495)
- drop Ruby from aws/lambda languages (#1483)
- **deploy:** upgrade a Dokploy service by moving its git ref to the release tag (#879)

### Tests
- **api:** approval events, e-mails and the sweep
- **api:** deploy approvals per role, outcome and change
- **api:** freeze routes per role and the calendar aggregation
- **api:** deploy to a low scope where the gate is not under test
- **api:** fail on a write rule or v1 write route without a permission

### Build
- **api:** require apx-aws-lambda 2.0.0 (#1486)
- **api:** require action-platform 0.62.0, apx-aws-lambda 1.15.0, apx-aws-amplify 1.2.0 and apx-dokploy 0.8.0 (#1477)

### CI
- **deploy:** check every pull request's compose commands against its own CLI (#879)

## v0.62.0 — 2026-11-30

### Features
- **api:** read the app's runtime against its repository and targets, and change it through a change run (#1470)
- **identity:** sign ap-<org>-<app> per scope, keeping the old prefix where resources exist (#1372)
- **api:** remember the scopes whose AWS resources carry the old prefix (#1372)
- **api:** hand a deploy its repository without credentials as AP_REPOSITORY (#1372)
- **core:** sign the platform's token for the scope a deploy runs in (#1372)
- **scaffold:** give a cloud overlay the project's runtime (#1470)
- **readiness:** check the runtime against the target, the repository and its deprecation (#1470)
- **runtime:** read the language runtime from platform.toml and let a deploy target list the runtimes it runs (#1470)
- **api:** lock an account after repeated wrong passwords (#622)
- **api:** hold accounts with a password chosen by someone else to the password change (#622)

### Bug Fixes
- **api:** number the legacy-prefix migration after 0054 (#1372)

### Docs
- **web:** the Runtime card (#1470)
- **api:** the runtime routes (#1470)
- **runtime:** describe [project] runtime and the target's runtimes (#1470)

### Tests
- **architecture:** let the ABCs use the language runtime types (#1470)

### Build
- **deps:** require apx-aws-lambda 1.13.1 (#1372)

### Style
- **tests:** format the readable-prefix tests (#1372)

## v0.61.0 — 2026-11-29

### Features
- **plugins:** share the options fallback a plugin setting reads (#619)
- **plugins:** read plugin settings from the organization's options on the hosted platform (#619)

### Bug Fixes
- **deploy:** check registry JSON lookups against the network policy (#623)
- **security:** pin outbound connections to the address the network policy admitted (#623)
- **docker:** the worker owns everything under its home (#1458)
- **api:** skip repository hooks on the install job's commit and push (#1456)
- **docker:** install corepack from npm in the worker image

### Performance
- **api:** batch deployment steps, filter CI runs by ref or sha, page pipeline runs, flag tearing-down apps (#1353)

### Refactoring
- **api:** fold ActiveJobs into JobStore (#1454)
- **api:** type the route boundary with the read-only refs (#1374)
- **api:** replace raw SQL text() with SQLAlchemy constructs (#1452)
- **api:** the job queue, logs, heartbeats and journal query through repositories
- **api:** deployment records and briefs query through DeploymentRows
- **api:** the projects context queries through repositories
- **api:** the locked read of a service connection lives in its repository
- **api:** Fix with AI runs and the app brief query through repositories
- **api:** back-merge looks its app up through the projects repository
- **api:** the security context queries through repositories
- **api:** an organization's rows are forgotten by a repository
- **api:** the auth context reads and writes through AuthStore
- **api:** routes name no ORM type and build no registry

### Docs
- **plugins:** describe organization-scoped options and the hosted environment (#619)

### CI
- **api:** type-check apps/api with mypy (#1374)
- **api:** the services-no-sql contract lists no exceptions

### Chores
- **release:** api 0.75.0 (#1429)

## v0.60.0 — 2026-11-30

### Features
- **runtime:** `AP_JOB_RETENTION_DAYS` (default 30) sets how long the API's daily retention sweep keeps finished jobs and cached host answers (#1390)
- **runtime:** database pool defaults drop to 5 + 5 per process, connections recycle after `AP_DATABASE_POOL_RECYCLE` seconds (1800), and `AP_DATABASE_PGBOUNCER` turns prepared statements off for a transaction pooler, detected from port 6432 or a pooler host when unset (#1362)

### Fixes
- **deploy:** the docker overlay sets the image, and with GitHub Actions the workflow that pushes it; docker, pypi, npm, go and packagist name the missing option and readiness shows how to set it (#1391)
- **rollout:** a first deploy and an already-live redeploy run their waits and health checks; only shift, replace and retire_old are skipped (#1398)
- **process:** a failed command keeps one readable excerpt, deduplicated and cut on whole lines (#1411)

## v0.59.0 — 2026-11-29

### Features
- **rollout:** `skip_approval_on_first_deploy` safety option, off by default, skips the manual approval on a first deploy (#1336)

## v0.58.0 — 2026-11-29

### Features
- **mcp:** `add_app` takes `install_language`, and `shell` and `none` are named as languages

### Fixes
- **scaffold:** language detection skips tests, fixtures, examples and vendored code
- **install:** a language with no template, shell or type empty installs without one

### Refactoring
- **install:** one skip list for detection and one `resolve_language` shared by every path

## v0.57.0 — 2026-11-29

### Features
- **cli:** `python -m action_platform` runs the CLI, so it works on Windows without the `.exe` (#1311)
- **gitflow:** the git hooks are a POSIX `sh` shim over `python -m action_platform hook`, so they run the same on Windows, macOS and Linux (#1314)
- **observability:** INFO logs go to Sentry and the environment passes through the compose files

### Fixes
- **cli:** the console is UTF-8 on Windows and log records go to stderr (#1311)
- **rollout:** an operation tells when a step left the new version serving alone, so a first deploy is told from a redeploy (#1327)
- **observability:** the Dokploy template is rebuilt and the default logging integration is kept

### Build
- **mcp:** `mcp` is a regular dependency and the `[mcp]` extra is empty (#1311)

### CI
- **windows:** lib tests on Windows and macOS, and the CLI smoke and MCP stdio handshake on every OS (#1313)

### Documentation
- **mcp:** 26 local and 106 remote tools, and the remote families (#1325)
- **gitflow:** the hooks are sh shims over `python -m action_platform hook` (#1314)
- **install:** every install includes the MCP server, no `[mcp]` extra needed (#1333)

## v0.56.0 — 2026-11-29

### Features
- **cli:** the help groups the commands by context (#1290)
- **cli:** commands renamed by context, the old names stay as aliases for one release (#1291)
- **cli:** `action-platform app move <app> <project> [--dry-run]`; `app remove` lists what the app loses in its dry run (#1288)
- **mcp:** `move_app` moves one or several apps between projects; `remove_app` is a dry run by default and lists what the app loses (#1288)
- **remote:** login tokens are kept in the OS keyring (#1299)
- **scaffold:** generated repositories carry `.gitattributes` and executable bits (#1301)

### Fixes
- **core:** external commands are resolved with `shutil.which` (#1295)
- **core:** paths go through pathlib and `git add` gets forward-slash paths on Windows; a Windows install guide (#1300)

## v0.55.0 — 2026-11-29

### Features
- **core:** sync branch rules: `chore/sync-<main>-<version or sha>` targets develop only and merges with a merge commit; a release from a branch that lacks commits of the stable branch is refused with them listed; the git-flow audit reports `stable` and `behind` (#1237)
- **core:** start a branch at a commit through the GitHub and GitLab APIs, and the files a sync of the stable branch conflicts on (#1238)
- **scaffold:** a cloud can exclude a template with a reason: the matrix does not offer it and applying the overlay is refused with the reason (#1280)
- **mcp:** `apply_overlay` and `change_run`: apply an overlay or pending changes, automatic or step by step, and follow the run (#1230)
- **mcp:** `sync_develop` brings the stable branch back into develop; `gitflow_audit` names `stable` and `behind` (#1240)
- **mcp:** `insights` and the `action-platform insights` command read the management dashboard: overview, delivery and risk (#1279)

### Fixes
- **rollout:** blue-green moves 10% every 60 seconds by default (#1236)
- **core:** a declared deploy target with no installed provider names the plugin to install (#1231)
- **mcp:** `job_status` and `job_logs` take `id` like the other tools (#1260)

## v0.54.0 — 2026-11-29

### Features
- **core:** per-team roles: a member's permissions on a project are their role in the team that owns it (#1215)
- **mcp:** team roles in `whoami`, invitations and team tools; `set_team_member_role` and `create_project` with `team_id` (#1226)

### Fixes
- **core:** name the token's sub, the role and the connect stack's Organizations when AWS denies the assume (#1234)

## v0.53.0 — 2026-11-29

### Features
- **mcp:** `fix_with_ai` takes `pull_request` to work on an existing open fix pull request (#1217, #1219)

## v0.52.0 — 2026-11-29

### Features
- **core:** staged file tools for an agent that runs nothing, label a pull request and mark a draft ready for review through the host API (#1183, #1195, #1184, #1198)
- **mcp:** `fix_with_ai` describes CI mode and `ai_fix_run` reads a run (#1186, #1204)

## v0.51.0 — 2026-11-29

### Bug Fixes
- **merge:** a merge requires no reported check from an app that declares no CI (#1179, #1181)
- **release:** order versions by SemVer precedence (#1182, #1187)
- **adoption:** update the settings of an app that already has platform.toml (#1180, #1190)

## v0.50.0 — 2026-11-29

### Features
- **ai:** AI base in the library: a provider contract with a tool-calling turn and an agent loop over a sandboxed, allowlisted toolset (#1138, #1139, #1126, #1150, #1127, #1156)
- **release:** release notes as an AI task (#1121, #1144)
- **core:** hosts describe changes, and a written body for the release (#1120, #1131)
- **adoption:** suggest each app's settings and CI mapping with AI (#1152, #1164)
- **mcp:** `release_notes` and `fix_with_ai` tools (#1122, #1165, #1130, #1168)
- **mcp:** project install dry run and its plan (#1105, #1115)
- **mcp:** `test_connection` tool and connection test command (#1103, #1108)
- **mcp:** rollback one deploy target through the deploy path (#1104, #1111)

### Bug Fixes
- **security:** report the package manager's error lines (#1141, #1157)
- **security:** bump the parent that pins a vulnerable child (#1140, #1155)
- **mcp:** briefs name only tools the client has (#1143, #1160)
- **github:** ask for issues and checks permissions and report missing ones (#1149)
- **ci:** GitHub Actions log tail reads the end of the log (#1113, #1116)
- **deploy:** verify just-published versions again instead of failing (#1125)

## v0.49.0 — 2026-11-29

### Features
- **mcp:** copy-prompt briefs as remote tools on a shared builder: `gitflow_fix_prompt` (#1057, #1076), `template_prompt` (#1062, #1077), `adoption_prompt` (#1060, #1078), `project_context_prompt` (#1059, #1074), `deploy_fix_prompt` (#1053, #1081), `rollback_prompt` (#1063, #1082), `connection_fix_prompt` (#1058, #1083), `app_context_prompt` (#1055, #1075), `readiness_fix_prompt` (#1056, #1080) and a brief to fix a failed CI run (#1054, #1079) (#1049, #1052)
- **flow:** merge a pull request through the platform, gated and audited, with `[gitflow.merge]` gates and a merge method per branch kind (#1037, #1050)
- **flow:** create an issue on the app's code host through the platform: `create_issue` and `action-platform issue` (#1038, #1066)
- **flow:** `pr` pushes new commits to the open pull request and `--body` updates it (#1061)
- **flow:** commit named files and bundle the commits origin lacks; `action-platform push` and `push_branch` on the local and remote MCP (#1069)
- **flow:** start a branch from origin/<base> or in a new worktree with `branch --from` and `--worktree` (#1035)
- **ci:** read GitHub Actions jobs, logs and checks through the platform, MCP and CLI (#1034, #1046)
- **ci:** read a finished run's log from its tail and load earlier lines on demand (#683, #1026)
- **security:** mark each package runtime or dev, and fix a dev-only finding once the default branch is clean (#1040, #1051, #1044, #1088)
- **security:** read the runtimes and package managers CI installs, offer the fix inside each installed major line first and flag fixes whose engines drop a Node the app runs (#1041, #1067, #1043, #1084, #1042, #1073)
- **api:** audit record for issues, pull requests and commits opened through the platform (#1071, #1072)
- **api:** deploy, destroy and diagnose without the app's clone (#993, #1045)
- **api:** no persistent clones: every edit works on a checkout made for it and deleted after, adoption checks a temporary clone, sync is metadata only, the registry has no workspace path and the worker removes the clones older versions kept (#993, #1101)
- **insights:** count the dashboard's today from the viewer's local midnight (#629, #1031)

### Bug Fixes
- **release:** a release lands through a pull request, never a direct push to a protected branch (#1047, #1070)
- **release:** a resumed release continues from its release branch and pull request (#1086, #1091)
- **security:** the fix PR bumps each installed major line to its own fix (#1093, #1096)
- **source:** GitHub REST calls on the CLI use the gh login when no token is set (#1085, #1089)
- **source:** GitLab's rebase refusal names `[gitflow.merge]` (#1065)
- **api:** refuse a push without a branch or bundle before it is queued (#1069)
- **mcp:** keep worktree off the model the hosted API shares (#1035)

## v0.48.0 — 2026-11-29

### Features
- **abc:** `RepoView` and `ctx.files` read the release tag through the code host, so readiness and deploy no longer need the app's clone (#1005, #1010)
- **security:** lockfile parsers for Go, Cargo, Composer, Bundler, Maven, NuGet, Hex and SwiftPM (#912, #1016)
- **core:** plan and apply security bumps per lockfile (#962, #970)
- **source:** scan an app after a push that changes its dependencies (#961, #971)
- **install:** detect and list Kotlin as its own language (#968)
- **install:** borrow the WordPress code quality for a WordPress plugin or theme (#878, #1022)
- **mcp:** `get_ci_run_log` reads a CI run's log from the code host's CI (#880, #1024)
- **mcp:** a vulnerability is fixed only once a release with the fix is deployed; the security fix job opens the pull request on the app's code host (#986, #997, #963, #982)

### Bug Fixes
- **deploy:** a dispatched deploy survives the worker that follows it (#1011, #1021)
- **mcp:** `commit_changes` refuses `chore(platform)` on a protected branch unless direct (#902, #1020)

## v0.47.0 — 2026-11-28

### Features
- **targets:** edit `[deploy]` targets and move between the short form and `[[deploy.targets]]` (#927)
- **mcp:** the security fix prompt for any coding agent is a remote tool (#955)

### Bug Fixes
- **encoding:** every text file is read and written as UTF-8, so a non-ASCII manifest, changelog or template no longer breaks on a platform whose default encoding is not (#949, #950)

### Documentation
- **windows:** Git for Windows is needed for the hooks, and where Windows keeps the credentials file's permissions (#951, #952)

## v0.46.1 — 2026-11-28

### Bug Fixes
- **identity:** the AWS session prefix `ap-<org>-<project>-<app>` fits within 53 characters: a longer one keeps `ap-<org>-`, is cut and ends in 6 hex chars of the full name's sha256, so a connected account's stack and `<stack>-api` function stay within Lambda's 64; prefixes that already fit do not change (`action_platform.core.naming`, #924, #926)

## v0.46.0 — 2026-11-28

### Features
- **plugins:** `Plugin.check_connection(options, identity)` answers a `ConnectionCheck` (connected, unauthorized, error, not_configured) with the organization's own options and a minter of its OIDC identity (#916, #917)

## v0.45.0 — 2026-11-28

### Features
- **install:** language detection and `--language` cover `csharp`, `elixir`, `swift` and `scala`: `mix.exs`, `Package.swift`, `build.sbt`, `*.sln` and `*.csproj` come before `package.json`, with the `.cs`, `.ex`, `.exs`, `.swift`, `.scala` and `.sc` extensions as fallback (#887)

# Changelog

## v0.44.0 — 2026-11-28

### Features
- **scaffold:** `static`, `worker`, `cli`, `mobile` and `desktop` project types; every known type carries a label, a description and a default scope kind the templates index can override, and a template under `projects/<type>/...` needs no code (#881)
- **scopes:** a `[[scopes]]` entry without `kind` takes the kind of `[project] type`: web/empty → web, static/docs → static, worker → worker, job/automation → job, library/plugin/cli/mobile/desktop → library (#881)
- **mcp:** `list_matrix` returns the types with their default scope kind; `create_scope` leaves the kind to the platform when none is given (#881)

### Bug Fixes
- **install:** prefer composer.json and source files over a package.json that holds build scripts (#886)

## v0.43.0 — 2026-11-28

### Bug Fixes
- **deploy:** a workflow deploys a kind with no provider on its run's result (#861)

### Refactoring
- **core:** providers register their builders with the core wiring; core no longer imports providers, and an architecture test keeps abc → core → providers → cli/mcp (#797)
- importing `action_platform` does no work: plugins and providers load in the composition root, from `bootstrap()` or the first build that needs them (#798)
- **remote:** the client and its schemas are split by resource; `Remote` and `remote.schemas` keep the same public API (#800)
- **release:** `core.release.strategies` is renamed `core.release.policies` (#801)
- `env`, `settings`, `options`, `logging` and `observability` move to `action_platform.runtime`; `destination`, `origin` and `redact` to `core.security`; `core.flow` splits into `local` and `hosted` (#802)
- **scaffold:** what a repository already has is read in `core/scaffold/existing.py` (#803)

### Deprecations
- the old paths of every moved module keep working until the next minor release and raise a `DeprecationWarning`: `action_platform.env`, `.settings`, `.options`, `.logging`, `.observability`, `core.destination`, `core.origin`, `core.redact`, `core.flow.git`, `core.flow.repository`, `core.flow.repo.*`, `core.flow.remote`, `core.flow.remote_audit`, `core.release.strategies` (#801, #802)

### CI
- ruff selects I, B, UP and SIM; mypy checks `action_platform/abc` and `action_platform/core` (#799)

## v0.42.0 — 2026-11-28

### Features
- **core:** GETs revalidate with ETag and Last-Modified and read the quota headers of the code host; a spent quota raises `RateLimited` (#809)
- **protection:** a repository whose plan cannot have rulesets is remembered as unavailable and not asked again until its visibility or plan changes (#810)

## v0.41.0 — 2026-11-28

### Features
- **deploy:** blue-green moves traffic in blocks (`block_size`), waits between swaps (`swap_interval_seconds`), checks health between them (`monitored`) and tolerates `max_failures` failed health checks (#785)

## v0.40.0 — 2026-11-28

### Features
- **deploy:** deployment strategies and the target operations contract plugins implement (#760)
- **source:** read a repository from its code host without a clone: tags with dates, commits touching a path, the git-flow audit (#686)
- **source:** pull requests stop at the first one not updated since the last sync (#708)

### Bug Fixes
- **scaffold:** creating a repository that already exists is refused (#773)
- **mcp:** remote init_app sends the code host that creates the repository, and takes the only host of the ci kind (#763, #770)
- **remote:** generating an app waits up to ten minutes; a failure while reading the answer is a platform error (#771)
- **remote:** the platform token stays on its origin across redirects (#618)
- **remote:** follow the API's resource routes, status codes and project-scoped app routes (#716, #718, #719, #720)
- **cli:** scopes help names only [[scopes]] (#744)

## v0.39.0 — 2026-11-27

### Features
- **mcp:** remote release takes a component (#681)
- **ci:** find the CI run a deploy dispatched (#675)
- **ci:** read every pipeline of an app live from its CI runner (#675)

### Bug Fixes
- **ci:** stream the log download window by window (#675)

### Refactoring
- **ci:** read logs through the contract's limit and log_stream (#675)

### Docs
- **mcp:** remote release takes a component (#681)
- the deployment page and its CI run (#675)
- pipelines and CI activity (#675)

### Tests
- **api:** the bundled Jenkins runner resolves through the entry point

### Build
- **api:** apx-jenkins 0.2.0 and action-platform 0.38.0 in the image

## v0.38.0 — 2026-11-27

### Breaking Changes
- **ci:** move the Jenkins runner to apx-jenkins; extend the CIRunner contract; ci_* tools (#678)

### Bug Fixes
- **deploy:** rebuild the Dokploy template with the worker kinds (#671)
- **deploy:** let the worker take import_organization jobs (#671)
- **api:** ask GitHub for organization projects so the import can read them (#667)

### Docs
- **changelog:** drop references readers cannot open (#673)
- **readme:** drop the Decisions link readers cannot open (#673)
- fix the CI anchor and drop links to private ADRs (#669)

## v0.37.0 — 2026-11-26

### Features
- **cli:** profiles keep one login per folder under ~/.action-platform
- **api:** keep the GitHub App's id and private key from the manifest
- **web:** drop the app CI page and tab

### Bug Fixes
- **cli:** naive timestamps read as UTC
- **api:** timestamps carry a UTC offset
- **api:** required checks include the app's configured checks
- **core:** [gitflow.protection] checks names status checks always required
- **api:** allow creating the GitHub App again when no key is held
- **api:** branch protection acts through the organization's GitHub App

### Docs
- **cli:** profiles and AP_PROFILE
- [gitflow.protection] checks and the commit statuses permission
- say accounts reconnect after the GitHub App is created again
- branch protection on the organization's GitHub App connection

### Build
- **deploy:** rebuild the Dokploy template without the GitHub App key variables
- **deploy:** drop the GitHub App key variables

## v0.36.0 — 2026-11-25

### Features
- **mcp:** protection_status and apply_protection, with the CLI
- **api:** apply and reconcile branch protection on the code host
- **core:** git-flow protection policy and host providers
- **api:** activity of one app, filtered by kind

### Bug Fixes
- protection keeps release pushes, never widens GitLab access, needs CI for merge checks
- **web:** Scopes and CI are app tabs again; Settings is one page with in-page tabs
- **api:** name where CI runs live now in the GitHub permission hint
- **api:** a failing app lock puts the job back instead of stopping the worker

### Docs
- **web:** branch protection on the app and organization settings
- git-flow enforced on the code host
- app tabs Overview, Releases, Deployments, Activity, Settings
- jobs of the same app take turns across workers
- readiness per scope lives on the release page
- bring the docs level with 0.43

### Tests
- **api:** per-app job lock, deferral and readiness retry verdicts

### Build
- **deploy:** dokploy template with the protection worker kinds

## v0.35.0 — 2026-11-24

### Features
- **plugins:** reserve the github slug for the built-in GitHub access
- **cli:** github branch-protection and repo-settings through the platform
- **mcp:** github_branch_protection and github_repo_settings remote tools
- **api:** connecting GitHub asks for what GitHub access needs
- **api:** GitHub access from the organization's GitHub connection, winning over any plugin
- **access:** GitHub access provider and repository checks in the platform

### Bug Fixes
- **mcp:** invitation tools say the link is emailed when the platform has SMTP

### Docs
- **access:** GitHub access is part of the platform
- **changelog:** drop the features #598 reverted from the latest releases

### Tests
- **api:** an app keeps credentials across a code host reconnect
- **api:** a stale observed copy of a platform deploy goes away on sync
- **api:** the release checkout runs inside the request's credentials

### Build
- **api:** drop apx-github from the image
- **api:** apx-github 0.2.1 in the image

## v0.34.0 — 2026-11-24

### Breaking Changes
- **api:** sync, push, release and deploy always run as jobs

### Features
- **mcp:** organization import tools cover GitLab and Bitbucket hosts
- **api:** import GitLab groups and Bitbucket workspaces through neutral routes
- **deploy:** install.sh prints the setup token, AP_SETUP_TOKEN passed to the api
- **api:** setup token required by the first sign-up
- **deploy:** worker healthchecks in both compose files
- **api:** worker heartbeat, /api/health, owner instance health and test email
- **core:** origin of a URL, the unit a credential is approved for
- **deploy:** the light worker gets the SMTP and Google settings
- **api:** email invitations when SMTP is configured, with resend and import support
- **api:** change your own password while signed in
- **mcp:** import_organization takes the role mapping; invitations show login and teams
- **api:** organization import invites by login, maps host roles and keeps team memberships
- **api:** invitations bound to a code-host login, carrying the teams joined on accepting
- **cli:** login --token keeps a token minted without a browser
- **api:** users and tokens operator commands, disabled accounts
- **web:** dashboard redesign with deployments in progress, needs attention and CI coverage (#597)
- **core:** a generated project's owner, author, licence and host come from its user (#589)
- **deploy:** daily pg_dump service with retention
- bulk adoption — open install pull requests for many apps at once (#584)
- **core:** seed LAST_VERSION from tags, manifest or CHANGELOG, per component (#582)
- **web:** the install step shows the detected CI and warnings (#581)
- **mcp:** local list_scopes, readiness, job_logs and record_deployment
- **mcp:** cloud and service parameters list what the matrix and plugins offer
- **mcp:** remote tools for readiness, jobs, scopes, CI, hosts and imports
- **core:** Remote methods for readiness, scopes, CI, hosts, imports and queued deploys
- **api:** Connect Sentry and the organization's connections handed to plugins
- **plugins:** a plugin declares the connections it reads and takes their credential
- **core:** plain-text reads on Http, HTML error pages out of its messages (#572)
- **core:** a default value on plugin options (#571)
- **mcp:** remote tools to invite, cancel invitations and remove members
- **core:** public Remote methods for members, invitations and plugin options
- **deploy:** pinned compose files and Dokploy template for a release
- **deploy:** install.sh pins api/web releases, dumps before upgrade
- **install:** show the detected CI and warnings in the CLI and MCP plan
- **api:** deploys and readiness reach Jenkins with the app's connected server
- **deploy:** targets on one Jenkins job share its build
- **deploy:** start a Jenkins job with the release parameter and follow it
- **ci:** Jenkins follows a queued build to its number and reads its stages
- **targets:** a Jenkins target with observe = false is dispatched
- **deploy:** packagist and go registry targets
- **deploy:** JSON fetch for registry targets

### Bug Fixes
- **mcp:** keep polling a job through a failed read
- **api:** record a deploy without a version as the release at HEAD
- **api:** resolve plugin endpoint and credential as one connection
- **api:** read dry_run as the request model does
- **mcp:** follow the job of sync, release and deploy
- **core:** credential headers stay on the approved origin across redirects and pages
- **api:** bind Bitbucket and GitLab login invitations to the immutable account id
- **scaffold:** render templates in an isolated process without credentials
- **deploy:** rebuild the dokploy template after the rebase
- **api:** scope the instance health queue to the caller's organization
- **api:** worker heartbeat migration follows the invitation one as 0026
- **api:** track the instance service and web modules a Flask ignore rule hid
- **api:** invitation email migration follows 0025 as 0026
- **api:** match a repository URL to its host by origin, not substring
- **api:** git offers a connection's token only to its origin
- **core:** keep each owner's template source clones in a directory of its own
- **api:** invitation migration follows user.disabled_at as 0025
- **api:** record an observed run only on the target serving its stage
- **api:** disabled_at migration tolerates a schema the web created
- **api:** latest activity picks each kind by the event's own time (#592)
- **api:** adding a repository that is already an app answers it, not a 500 (#573)
- **api:** commit a token's bookkeeping before the gate queues a job
- **deploy:** build only the targets that serve the chosen name and scope (#570)
- **api:** only an owner invites someone as owner
- **api:** refuse plugin options for a slug the image does not run
- **deploy:** optional SMTP and Google variables in the Dokploy template
- **deploy:** unique Dokploy service names on dokploy-network
- **deploy:** require explicit image tags and drop pull_policy always
- **deploy:** dispatch a Jenkins job whose target kind has no provider (#556)
- **api:** link an observed deployment only to the CI run of the same build
- **api:** a deploy run on the request reaches Jenkins with the app's connected server too
- **install:** seed LAST_VERSION from the newest release tag of all tags
- **deploy:** a build cancelled in the queue fails its target, not the whole deploy
- **manifest:** render arrays of tables such as [[deploy.targets]]
- **install:** use the CI the repository already has, refuse to guess between two
- **worker:** keep a running job's lock fresh so a long deploy is not reaped

### Docs
- **deployments:** record fields, jobs paging and the deployments and logs commands
- **mcp:** invitation emails, plugin tools on the local server
- **api:** password reset, Google sign-in, push, jobs and open paths in the reference
- describe the scopes that exist, not the planned ones
- describe the setup token in getting started
- take getting started from sign-in to a verified deployment
- plugin options as one connection and AP_PLATFORM_CONNECTIONS
- request origin policy and AP_ALLOW_PRIVATE_NETWORKS
- login invitations on Bitbucket and GitLab are bound to the account id
- import GitLab groups and Bitbucket workspaces
- **readme:** the first account asks for the setup token
- first run and the setup token
- **templates:** describe how templates are rendered and what custom sources may not do
- list install among the light worker's kinds
- instance health, worker check and the Instance page
- git credentials are scoped to the connection's origin
- invitation emails, resend and import
- **templates:** state who owns a template clone and when it is deleted
- change your own password and what it signs out
- login invitations, pending team memberships and the import role mapping
- headless login and operator commands
- **operations:** service connections are sealed with the auth secret
- link the operations runbook and the db commands
- **operations:** backup, restore and secret rotation runbook
- **mcp:** deploy_app passes the checked release to deploy
- Access page in the web guide
- **web:** plugin scopes are asked of every organization that connects GitHub
- **database:** migration 0022
- plugins read the organization's connections instead of a pasted token
- **web:** sign-in with password, Google and recovery
- **troubleshooting:** self-hosting errors and the worker image
- **self-hosting:** services, images and bundled plugins as deployed
- **self-hosting:** Dokploy service names and isolated deployment
- **self-hosting:** release assets and docs at the tag you run
- **plugins:** the API image carries the access plugins
- **self-hosting:** pinned install, upgrade with a dump, rollback
- **templates:** the job type, remote MCP and markdown knowledge templates
- link the adopting guide from the index, getting started and README
- **adopting:** guide for repositories, tags and pipelines that already exist
- **api:** deployments, CI and organization import routes
- **manifest:** deploy targets and scopes tables, deploy-record name
- 15 skills, apx-dokploy bundled, a plugin in a self-hosted api image
- **api:** tagged paths reach the API through the web proxy
- **mcp:** start a dispatched Jenkins deploy as a job
- dispatched Jenkins targets in the web, CLI, MCP and self-hosting guides
- **install:** how LAST_VERSION is seeded
- **getting-started:** how install picks the CI and the source host
- **deployments:** dispatched Jenkins jobs
- **deployments:** packagist and go targets

### Tests
- **api:** the github access fixture grants what installed plugins ask for
- **api:** the access check counts the permissions plugins ask for
- **api:** setup stays closed without an auth secret, quiet once claimed
- **scaffold:** cover malicious templates reaching secrets, hooks and files
- **api:** job log answer carries kind and no_worker
- **api:** migration test expects the worker table and follows the head
- **api:** prove template sources stay inside their organization and die with revocation
- **api:** drop the password change module docstring
- **mcp:** import_organization sends the role mapping
- **deploy:** backup service in both compose files
- **api:** db backup and restore commands and refusals
- **core:** the client's fake request takes prefer
- **api:** migrations reach 0022 with service_connection
- **deploy:** Dokploy template offers every optional variable empty
- **deploy:** Dokploy service names and template.b64 freshness
- **deploy:** release assets come from the api tag with pinned images
- **deploy:** version resolution and env writing of install.sh

### Build
- **deploy:** pass AP_PLATFORM_CONNECTIONS to the API and workers
- **api:** apx-github and apx-sentry 0.2.0 in the image
- **deploy:** postgresql-client in the api and worker images
- **api:** bundle apx-github, apx-jenkins and apx-sentry for access on their services
- **api:** bundle apx-dokploy 0.6.0 for access on Dokploy

### CI
- **images:** attach pinned compose files to stable api and web releases

### Chores
- drop the node_modules link committed by mistake

## v0.33.0 — 2026-11-24

### Features
- **readiness:** list and check observed targets without blocking on them
- **deploy:** refuse a deploy whose only targets are observed, naming the executor
- **deploy:** observe option turns a CI target into an observed one
- **cli:** action-platform access and the access column in plugin list
- **mcp:** access_* tools on the remote server
- **core:** remote client calls for the access routes
- **api:** access routes over the bundled plugins, gated by org.manage
- **core:** access contract for plugins and the engine that maps members onto services
- **api:** observed deployments take version and scope from build parameters
- **deploy:** version and scope of an observed run from its parameters
- **ci:** read Jenkins build parameters into Run.params

### Bug Fixes
- **core:** name an account the way the service spells it, so guards match
- **core:** mixed-case accounts are diffed, and an offboarding the platform would refuse changes nothing
- **core:** a refused organization change holds the rest of that account's changes
- **platform:** declare the prod scope so the pypi target deploys

### Docs
- **deployments:** observe-only targets in deploy and readiness
- service access concept and the plugin access contract
- **deployments:** observed builds with version_parameter and stage_parameter
- **self-hosting:** AP_GOOGLE_* variables
- **self-hosting:** AP_SMTP_* variables

### Tests
- **api:** an observed CI target is imported on sync
- **api:** Google sign-in start, callback and account linking
- **api:** forgot and reset password routes
- **api:** SMTP config and mailer without network

### Build
- **deploy:** pass AP_GOOGLE_* to the api service
- **deploy:** pass AP_SMTP_* to the api service
- **api:** lock action-platform 0.32.1

### CI
- **trivy:** scan master on push and on demand so fixed alerts close

## v0.32.1 — 2026-11-08

### Bug Fixes
- **api:** bump pyasn1, urllib3, certifi, werkzeug, mako and setuptools
- **deps:** bump pyjwt, urllib3, certifi and opentelemetry-api
- **plugins:** seal plugin secrets at rest and never send them back

### Build
- **api:** pin apx-dokploy 0.5.0
- **api:** pin apx-aws-lambda 1.3.0
- **api:** pin apx-dokploy 0.4.0
- **api:** pin apx-dokploy 0.3.2, application found by name
- **api:** pin apx-dokploy 0.3.1, one application per scope
- **api:** pin apx-dokploy 0.3.0, generated domain
- **api:** pin apx-dokploy 0.2.0, language version in the Dockerfile
- **api:** lock apx-aws-lambda 1.2.2
- **api:** pin apx-aws-lambda 1.2.2
- **api:** lock apx-aws-lambda 1.2.1
- **api:** pin apx-aws-lambda 1.2.1, stack per scope
- **api:** lock apx-aws-lambda 1.2.0
- **api:** pin apx-aws-lambda 1.2.0, execution roles by path
- **api:** pin apx-aws-lambda 1.1.0, Connect AWS

### CI
- **publish:** dispatch python-publish-pypi.yml, the workflow PyPI trusts
- **publish:** check out the release's tag whatever ref dispatched it
- **publish:** build and upload from the workflow, not the composite action

## v0.32.0 — 2026-09-26

### Features
- **plugins:** an option's action may copy a command before opening its page
- **plugins:** an option may carry a button that opens a setup page
- **identity:** tokens for AWS carry the app's prefix as a session tag
- **api:** bundle apx-dokploy
- **web:** pick the source host an app uses, in Settings

### Bug Fixes
- **core:** raise git failures instead of reporting absence
- **core:** release catches only git failures on commit and push
- **core:** remote client takes the organization the MCP tools pass
- **api:** applying a deploy target records it again
- **api:** a plugin's slug as a cloud's source names the official catalog
- **api:** the matrix from the published index carries the plugins' clouds
- **github:** the app asks for Actions write — a deploy dispatches the publish workflow

### Refactoring
- **api:** deploy tokens no longer carry org.manage
- **core:** share one bootstrap between the cli and mcp entry points
- **core:** give each ActionPlatform its own injectable wiring
- **cli:** read the manifest name from core.files, not settings
- **core:** take config slices in core instead of the settings singleton
- **core:** require an explicit Config in ActionPlatform
- **core:** hand source providers their tokens from config loading
- **core:** pass observability config to observe explicitly
- **core:** split settings into per-concern config slices
- **core:** read settings when asked and build them from a mapping
- **core:** load .env in the entry points, not on settings import
- **core:** build source hosts and ci runners from a registry
- **core:** return typed rows from source host releases and pull requests
- **core:** split source host capabilities into protocols
- **core:** split repository into command groups by concern
- **core:** inject a git runner into repository
- **mcp:** split the remote tools into a package by concern
- **mcp:** tools read the role from the typed answer, not the wire
- **cli:** whoami reads a typed reach without isinstance
- **core:** remote client answers with the typed schemas
- **core:** name scaffold modules by role
- **core:** split scaffold generate into renderer, publisher, manifest
- **deploy:** name the base of pipeline-published targets for its role
- **core:** rename core/action_platform.py to core/facade.py

### Docs
- a connected AWS account replaces the deploy proxy
- **core:** describe the bootstrap and mcp observability
- **core:** explain the process wiring and a facade's own
- **core:** list core/files.py and where source tokens come from
- **core:** map options, settings and env in the architecture
- **core:** say the entry points read .env, including the mcp server
- **core:** map the repository command groups
- **core:** list scaffold modules by role
- **core:** describe scaffold renderer and publisher
- JobDispatcher in the architecture map

### Tests
- **mcp:** skip the entry-point test without the mcp extra
- **core:** cover the shared bootstrap of cli, mcp and api
- **core:** cover wiring isolation per instance and per facade
- **core:** only the entry point imports settings in the library
- **core:** cover injected git and templates config, forbid settings in core
- **core:** cover ActionPlatform refusing a missing config
- **core:** cover providers keeping only the tokens they are given
- **core:** cover observe taking its config from the caller
- **core:** cover config slices and set them through the environment
- **core:** cover live settings and Settings.from_env
- **core:** skip the mcp entry-point import check without the mcp extra
- **core:** cover pure settings import and entry-point .env loading
- **core:** cover the provider registry and both factories
- **core:** cover typed release and pull request rows
- **core:** cover source host capability protocols and their callers
- **core:** tell absent refs from failed git commands
- **core:** cover repository through a fake git runner
- **core:** exercise each repository command group alone
- **mcp:** each remote module registers only its concern
- **core:** release rollback keeps the cause, bugs propagate
- **api:** ProjectView joins team and apps, dates and teardown
- **api:** routes and token refresh use the injected host providers
- **mcp:** tools drive the real client over wire-shaped answers
- **mcp:** typed rows carry the organization and the reach
- **core:** remote answers are validated against the schemas
- **api:** oauth host keeps the provider's token username
- **api:** connection owner per host provider
- **core:** organization-level remote calls send the organization
- **core:** cover scaffold renderer, publisher and manifest identity edits
- **api:** host connector failures raise HostConnectError
- **api:** access report shape and provider refusal

### Build
- **api:** pin apx-aws-lambda 1.0.0, without the deploy proxy

## v0.31.0 — 2026-09-20

## v0.30.1 — 2026-09-19

### Bug Fixes
- **scopes:** nothing is called dev or prod any more

## v0.30.0 — 2026-09-19

### Bug Fixes
- **config:** sync imports platform.toml when the file changed in the repository

### Tests
- **db:** head revision is 0021

## v0.29.0 — 2026-09-19

### Features
- **releases:** release a component from the web
- **release:** the library publishes through the platform — pypi target, dispatched publish.yml

## v0.28.1 — 2026-09-19

### Bug Fixes
- **deploy:** a dispatched workflow publishes where the scope's criticality says, whatever the scope is called

## v0.28.0 — 2026-09-19

### Features
- **deploy:** CI-run targets are dispatched — the deploy starts the workflow on the tag and follows the run

### Tests
- **dispatched:** drop an unused import

### Chores
- **quality:** drop the mypy config nothing ever ran

## v0.27.1 — 2026-09-19

### Bug Fixes
- **release:** version constants inside cookiecutter template directories stay untouched

## v0.27.0 — 2026-09-19

### Features
- **deploy:** read secrets from files

### Build
- **images:** base images pinned by digest, dependencies installed with hashes
- **worker:** ap-build in the worker image; apx-aws-lambda 0.5.0

## v0.26.1 — 2026-09-19

### Bug Fixes
- **security:** the medium findings of the audit
- **security:** the high findings of the audit
- **security:** the critical findings of the audit

### Tests
- **auth:** a spoofed X-Forwarded-For no longer escapes the sign-in limiter

### Chores
- **scopes:** the columns an earlier build wrote leave the scope table

## v0.26.0 — 2026-09-19

### Features
- **scopes:** a scope is a name, a kind and a criticality — and no scope, no deploy

## v0.25.0 — 2026-09-18

### Features
- **web:** scopes — the app's scopes, New scope, and a deploy that lands on a scope
- **api:** scopes — where an app's releases are deployed, and what each accepts
- **scopes:** scopes in the core — where a release is deployed, with a kind and a criticality
- **organization:** an owner can delete the organization

### Bug Fixes
- **api:** the app list reads the snapshot, not the clone

### Docs
- **scopes:** no latest left in prose or diagram
- **scopes:** any stable release serves any scope — no latest rule
- **scopes:** test accepts any release
- **scopes:** a stable release serves any scope
- **scopes:** mermaid labels quoted, fence closed
- **scopes:** mermaid diagrams — the model, what each criticality accepts, the gate, the data model, the rollout
- **scopes:** a hotfix release may be deployed to any scope
- **scopes:** only the rules asked for — release shape and latest by criticality; no approvals, no promotion ladder
- **scopes:** an app has any number of scopes, each with its own kind and criticality
- **scopes:** the strategy — a deploy lands on a scope whose criticality decides which releases it takes

## v0.24.0 — 2026-09-18

### Features
- **plugins:** every plugin's logger reaches the job log

### Tests
- **insights:** pin the clock at noon so the day's counts do not straddle midnight UTC

### Build
- **api:** apx-aws-lambda 0.4.0 — sam output streams to the job log

## v0.23.0 — 2026-09-18

### Features
- **logs:** every line a job writes is stored as it happens and can be followed live

### Docs
- **readme:** readiness, tracked deployments, CI and the dashboard in the front door

### Build
- **api:** apx-aws-lambda 0.3.11 — the aws/lambda readiness checks

## v0.22.0 — 2026-09-18

### Features
- **readiness:** a release knows whether it can reach a stage before anyone deploys it
- **web:** phones get cards instead of tables, stacked toolbars and footers, wrapping rows

### Bug Fixes
- one label for a person — the display name, the email only when there is none
- **deploy:** the worker image builds native gems and wheels

### Docs
- release readiness — the concept, the API, the CLI, the web and the plugin contract

### Build
- **api:** apx-aws-lambda>=0.3.9 — a ROLLBACK_COMPLETE stack no longer blocks the deploy

## v0.21.0 — 2026-09-18

### Features
- a timeline per release and a dashboard for the organization
- **ci:** GitLab CI and Bitbucket Pipelines as embedded runners; Run from the CI tab
- webhooks from the code host trigger the sync

### Performance
- **api:** reads come from a snapshot; GET routes never touch git
- **api:** the queue wakes workers with LISTEN/NOTIFY
- **api:** indexes on every listing, a worker that runs jobs side by side, an API with several processes

### Refactoring
- **web:** members, teams and template repositories on DataTable; Deploy target and Services on ActionForm
- **remote:** the answer models live with the remote client and are checked against the API's OpenAPI

### Docs
- **adr:** the decisions of this week — release table, targets and executors, snapshot reads, server pages, DataTable, providers in the library, the queue on Postgres

### Build
- **deploy:** dokploy template repacked with the capacity defaults

### CI
- **deploy:** a slim api image and a worker image with the toolchains, light and heavy workers, PgBouncer on a profile

### Chores
- merge master
- merge master

## v0.20.0 — 2026-09-18

### Features
- **web:** one DataTable for Activity, CI, Releases and Deployments, paged on the API
- **web:** one design for lists, forms and cards — Activity and CI as paginated lists with their own pages
- **web:** skeletons match the pages; Deployments lists the platform's runs only
- **web:** Releases and Deployments list only, paginated; New release and New deployment pages
- **api:** release as the platform's table — one row per tag, any source, referenced by deployments

### Refactoring
- releases and pull requests are read by the library's SourceHost providers
- **api:** ProjectService keeps to projects and apps; CI and deployments answer their own routes
- **api:** ReleaseStore lives in repositories — the releases and deployments contexts stay independent

### Chores
- merge master

## v0.19.0 — 2026-09-17

### Features
- **cli:** deployments and deploy-record against the hosted platform
- **web:** targets on the Deployments tab — live version per stage, deliveries by any executor, verified badge
- **api:** deployment records from the worker, observed pipelines and people; verified at the destination
- **deploy:** targets with an executor, and registries the platform verifies

### Bug Fixes
- **api:** ci_run.number as a big integer — GitHub Actions run ids overflow int32
- **api:** the GitHub App asks to read Actions, and the access check says when it cannot

### Docs
- **deployments:** targets and executors, the deployment record, verification at the destination

## v0.18.0 — 2026-09-17

### Features
- **api:** CI servers, the app's job and its imported runs
- **ci:** CIRunner reads runs; Jenkins and GitHub Actions providers

### Bug Fixes
- **api:** clone and fetch with the organization's credentials on GET routes

### Docs
- the CI tab, CI servers and the ci tables
- drop source file paths from user-facing guides
- **web:** shorter guide — no file paths, tables or routes; details linked
- the web app never reaches the database — diagrams and text corrected
- index.json listing the guides for the website
- web guide restructured one section per screen
- deployments concept, troubleshooting guide, richer glossary
- paths after the layered layout, getting started through deploy, no AP_PLUGINS_DIR
- the platform as it ships — deploy proxy flow, jobs and deploy sequence, contexts, aws/lambda for every web language, /health, one deploy per environment, cloud cleanup on delete
- **web:** one deploy per environment
- **web:** deleting a project with cloud cleanup
- **web:** releases and deletion dialogs
- **web:** deleting an app with cloud cleanup
- **web:** first deploy registers the app on the proxy; Target card rows
- **web:** Configure dialog
- **web:** the form on the plugin card
- **web:** Plugins page and Git on Settings
- **web:** Integrations as one page with the plugins

### Tests
- **api:** a deploy to a busy stage is refused; another stage is not
- **api:** project deletion with cloud cleanup
- **api:** deletion with cloud cleanup tears the stacks down on the worker, then removes the app
- **api:** the manages flag reaches the deploy token's scopes

### Build
- **deploy:** the API image carries Go 1.23, Node 22, JDK 21 + Maven and Ruby 3.3 — the worker builds every web language for aws/lambda
- **api:** apx-aws-lambda>=0.3.8 — aws/lambda for every web language
- **api:** lock apx-aws-lambda 0.3.7
- **api:** apx-aws-lambda>=0.3.7 — delete deregisters the app on the proxy
- **api:** apx-aws-lambda>=0.3.6 — the stack is named from the proxy's prefix
- **api:** apx-aws-lambda>=0.3.5 — the first deploy registers the app on the proxy
- **api:** apx-aws-lambda>=0.3.4 — the plugin declares its options

### Chores
- merge master
- merge master

## v0.17.9 — 2026-09-15

### Features
- **core:** a plugin declares its settings — Plugin.options (Option: key, label, kind, help, required) and a display name

### Bug Fixes
- **deploy:** drop the empty volumes keys left on api and worker — compose refuses a null list

### Docs
- **plugins:** declaring options
- **web:** Integrations → Git

### Tests
- **api:** plugin rows carry name and options

### Build
- **api:** python <3.14 (cfn-lint, aws-sam-cli caps) and cryptography>=50 — lock resolves aws-sam-cli 1.166.2
- **api:** bound python to <4.0 so poetry can solve aws-sam-cli; relock

### CI
- pin python 3.13 — aws-sam-cli and cfn-lint stop at <3.14

## v0.17.8 — 2026-09-15

### Breaking Changes
- **core:** drop AP_PLUGINS_DIR and AP_PLATFORM_ADMINS — plugins install into the interpreter's environment only

### Docs
- plugins are a dependency of the image; no runtime install, no platform admins, no plugins volume

### Tests
- **api:** plugins list the bundled ones and their load failures; install and restart routes are gone

### Build
- **deploy:** no plugins volume — the image carries its plugins

## v0.17.7 — 2026-09-15

### Features
- **web:** Organization (teams, members, sessions) and Integrations (code hosts, cloud) as their own sections; features/organization, integrations, account; old paths redirect

### Refactoring
- **web:** lib/api/<context>.ts — v1 assembled from organization, projects, integrations and jobs
- **web:** features/{projects,activity,releases,deployments,configuration} — pages stay in app/, code moves out; ESLint boundaries
- **api:** DirectoryService dissolved — OrganizationRepository, ProjectsRepository, IntegrationsDirectory, and the two compositions that span them (AccessDirectory, ImportDirectory)
- **api:** repositories by context — the directory's query mixins become repositories/{organization,projects,integrations}; workspace and configuration folders
- **api:** schemas and models named by context; routes import from the owning module
- **api:** services/integrations (hosts, plugins), services/organization (sessions), services/auth out of core
- **api:** services/projects (service, apps, organization_import) and services/templates
- **api:** services by context — activity, releases, deployments, configuration
- **api:** routers become api/routes — one file per context, deployments apart from releases

### Docs
- **agents:** new code goes in the context folder of each layer
- the contexts of the API and the web app, one folder per layer, and the rule for new code
- **architecture:** api/routes

### Tests
- **api:** worker import path; docs

### CI
- contracts for the layout by context — routes → services → repositories → schemas → core; independent app contexts; git_auth leaves core

### Style
- **api:** format

## v0.17.6 — 2026-09-15

### Features
- **api:** migrations move to the deploy — AP_DATABASE_AUTO_MIGRATE, advisory lock, readiness on /api/version
- **api:** platform admins (AP_PLATFORM_ADMINS) — the role that changes the platform itself

### Refactoring
- **core:** the core reaches plugins through the Extensions port; the package's composition root wires the registry
- **api:** the CLI entry points move out of core — core imports no services

### Docs
- **architecture:** the extensions port
- **architecture:** the layer rule is enforced
- **architecture:** directory and catalog modules
- **architecture:** cli, plugins catalog
- **architecture:** access collaborators
- **architecture:** worker pieces
- **architecture:** commit service
- **architecture:** registry rows vs workspaces
- **architecture:** the layer rule for errors
- **self-hosting:** migrations on deploy
- **web:** host imports run on the worker
- **self-hosting:** AP_PLATFORM_ADMINS
- platform admins and per-organization plugin options

### Tests
- **api:** deploy env and job context through their public objects
- **api:** adopting a repository goes through Workspaces
- **api:** readiness reflects pending migrations
- **api:** oversized body is refused
- **api:** an inline call with imports queues the import job
- **api:** plugin option scoping and platform admin gate

### Build
- **deploy:** one-shot migrate service the API and the worker wait for

### CI
- web tests in the quality workflow
- core may not import plugins
- run import-linter through the interpreter poetry resolved
- import-linter contracts for the layers
- run quality, commits and scan on pull requests to develop; manual api publish reads apps/api/app/LAST_VERSION

### Chores
- **deps:** lock import-linter
- merge master
- merge master
- merge master
- merge master
- merge master
- merge master

## v0.17.5 — 2026-09-15

### Features
- **core:** Config.from_dict and dump_toml — the tables of platform.toml from and to any store

### Docs
- configuration kept by the platform, platform.toml as its mirror

### Tests
- configuration kept by the platform, exported on request

## v0.17.4 — 2026-09-15

### Features
- **core:** a release takes a name, Markdown notes above the commit list, and whether it is the latest
- **cli:** --version on deploy; version on the MCP deploy tools
- **core:** a deploy ships a release — names a version or takes the tag at HEAD, checks it out, refuses anything else
- **core:** ActionPlatform and Deployer take env the platform fills into ctx.env for targets

### Docs
- Releases tab and release fields
- **web:** Deployments tab
- deploys ship releases
- **web:** AWS integration

### Tests
- **core:** deploys ship releases
- **api:** deploy env from options

### Build
- **api:** make in the image for SAM makefile builds

### Chores
- merge master
- **api:** apx-aws-lambda 0.3.3

## v0.17.3 — 2026-09-15

### Features
- **api:** bundle apx-aws-lambda in the API image

### Bug Fixes
- **scaffold:** overlays render with the project's name as project_slug, not the workspace directory

### Docs
- **web:** overview and Deployments tab
- **plugins:** the hosted platform bundles aws-lambda; no marketplace in the web
- **web:** the Deploy card
- **identity:** scopes claim

### Tests
- **api:** deploy jobs listing
- **api:** switching an unknown plugin, now that aws-lambda is bundled
- **api:** identity token scopes

## v0.17.2 — 2026-09-15

### Bug Fixes
- **plugins:** a removed plugin stays disabled until the restart forgets it, and cannot be enabled meanwhile

### Tests
- **plugins:** removal flow through disable, restart and discovery

## v0.17.1 — 2026-09-15

### Bug Fixes
- **plugins:** a plugin loads on an install without the mcp extra — action_platform.mcp imports without the SDK; a load failure names its cause

### Build
- **deploy:** plugins volume in every compose; build.sh keeps docker-compose.dokploy.yml in step with the template

## v0.17.0 — 2026-09-15

### Features
- **remote:** identity_token
- **api:** the platform as an OIDC issuer — discovery, JWKS, tokens per deploy from the worker and for logged-in callers
- **core:** a deploy context can ask for an identity token; ActionPlatform and Deployer carry the signer
- **plugins:** AP_PLUGINS_DIR as a shared install directory, refresh when plugins.json changes, options store on the surface, pip installer shared by CLI and platform

### Docs
- identity — deploys without cloud access keys
- hosted plugins, options store

### Tests
- plugin options, refresh, hosted install and options endpoints

### Build
- **deploy:** plugins volume for the api and the worker

## v0.16.1 — 2026-09-15

### Features
- **api:** GET /api/plugins — the plugins index plus which plugins this platform runs

### Docs
- plugins marketplace

### Tests
- **mcp:** skip the mcp surface tests when the extra is not installed

## v0.16.0 — 2026-09-15

### Features
- **core:** slots import their home lazily; plain overlays without cookiecutter are copied as they are
- **abc:** export Surface
- **hooks:** git hooks ask action-platform gitflow-check when the CLI is on PATH, so replaced rules hold at commit time
- **plugins:** Plugin ABC, discovery through action_platform.plugins, on/off state, tools as <slug>.<name>, overlays, lifecycle hooks, action-platform plugin commands
- **release:** [release] strategy and changelog pick a ReleaseStrategy / ChangelogRenderer — semver and conventional built in, others from entry points
- **core:** every process is a class in a wiring slot — gitflow_rules, gitflow, releaser, deployer, installer, scaffolder — so a plugin can replace it with a subclass

### Refactoring
- **plugins:** packages are apx-<slug>; tools come out as <slug>_<name> since MCP clients refuse dots

### Docs
- plain overlays
- plugins — using, writing, wiring slots and providers

### Tests
- **mcp:** the core surface ignores plugin tools
- **plugins:** plain overlay
- plugins registry, wiring slots, release strategies; hooks call gitflow-check

### CI
- plugin issue template

## v0.15.0 — 2026-09-15

### Features
- **mcp:** ci none on install_platform and install_ci; cli help says so
- **install:** ci none writes no pipeline files; git-flow stays enforced by the hooks

### Docs
- --ci none

### Tests
- **install:** ci none

## v0.14.0 — 2026-09-15

### Features
- **mcp:** prompts on the remote server — orient, new_app, ship_change, cut_release, deploy_app, adopt_repository
- **remote:** project-scoped app endpoints and X-Organization on directory calls
- **mcp:** output schemas on every tool; remote add_app/init_app take a project, remove_app and delete_project can drop repositories
- **mcp:** tools register through one decorator that turns platform errors into readable tool errors; both servers state the rules

### Bug Fixes
- **deploy:** web image installs with npm install; the lock written on macOS misses linux-only optional packages

### Docs
- remote prompts
- remote apps live in projects; the rules both MCP servers state
- settings pages and sidebar after the navigation change

### Tests
- **mcp:** both servers offer prompts
- **mcp:** remote tools against project rows, readable errors, every tool has schemas and rules

### Style
- format tests/core/test_env.py

### Chores
- skills and plugin manifests move to actionplatform/action-platform-mcp

## v0.13.0 — 2026-09-14

### Features
- **env:** a .env in the working directory fills in unset variables for the CLI, the API and the worker; api errors print one line
- **web:** settings split into pages — General, Members, Code hosts, Git-flow, API — as a sidebar submenu and tabs on a phone

### Refactoring
- **api:** TokenMinter, ImportGateway and HostConnector.create_github_app take the last orchestration out of the routers; import schemas in schemas/imports
- **api:** routes only translate HTTP — ProjectService (add, init, delete, sync activity) and HostConnector (OAuth finish) hold the orchestration
- **api:** routes declare their dependencies as Annotated types (CallerDep, OrgDep, WritesDep, …)
- **api:** routers and schemas by domain — auth, organizations, hosts, projects, apps, catalog, jobs
- **api:** routers by context (workspace, management, auth packages) over api/dependencies; AuthService and the models split by context; delete_through_host on AppRemote
- **api:** core never imports services (caller and enrich live in services/access), core/auth is a real package, one ruff config for the whole repository

### CI
- **web:** npm install, the lock written on macOS misses linux-only optional packages for npm ci

## v0.12.0 — 2026-09-14

### Refactoring
- **api:** the package is app
- the API is its own package under apps/api (action_platform_api): core (abc, access, auth, db, cli, shared), api (FastAPI), repositories, services, schemas; the library no longer ships api extras or api commands; action-platform-api serve|worker|db; shared test fixtures in action_platform.testing
- **api:** contracts only the API implements live in api/abc

### Build
- **api:** standard layout apps/api/action_platform_api with poetry packaging
- regenerate poetry.lock without the api extras

### CI
- install the API's dev extra
- resolve the interpreter before entering apps/api
- run the API tests with the root environment

## v0.11.1 — 2026-09-14

### Features
- **release:** a repository without a version tag is at 0.0.0 whatever LAST_VERSION says

### Refactoring
- **api:** services as structured classes — HostProvider per code host (OAuth, refresh, access), import steps as classes, MatrixView, TemplateRepos, AppManifest, GitUrl, HttpClient, Clones; every __init__ only re-exports
- **abc:** Vcs becomes WorkingCopy
- **api:** every service in a package — workspace, catalog, jobs, shared; ImportSource and HostDirectory ABCs behind imports and github_import
- **api:** services split into packages — directory (one module per domain), hosts (oauth and providers), imports (per provider), apps (inventory, generate, remote); common and credentials helpers

### Docs
- **import:** projects

### Tests
- **release:** untagged repository starts at zero
- **import:** github project into an existing project
- **import:** projects and a target project

## v0.11.0 — 2026-09-14

### Features
- **api:** nothing local survives: init pushes at once, commits and branches push, checkout is a registry field, edits are drafts
- **db:** checked-out branch per app and pending edits (draft table); workspaces under the temp dir

### Bug Fixes
- **db:** pool of 10 with 20 overflow by default, both configurable

### Docs
- **api:** sync semantics
- stateless api and worker; no apdata volume
- **import:** members permission
- **db:** pool settings

### Tests
- **api:** stateless workspaces, drafts and pushes into the fixture
- **import:** organizations answer shape

## v0.10.2 — 2026-09-14

### Docs
- **web:** import

### Tests
- **api:** github import preview, permissions and job

## v0.10.1 — 2026-09-14

### Features
- **providers:** delete_repository on github, gitlab and bitbucket

### Docs
- **web:** deleting apps and repositories

### Tests
- **api:** repository deletion needs an attached host and reports what it removed

### Style
- **cli:** format install help

## v0.10.0 — 2026-09-14

### Features
- **catalog:** revalidate the templates index with its ETag every minute instead of caching it ten
- **scaffold:** detect ruby by Gemfile or .rb and sync VERSION in version.rb on release

### Docs
- **templates:** index revalidation
- list every web stack, ruby included

### Tests
- **catalog:** etag revalidation keeps the cache on 304
- **scaffold:** ruby detection and version.rb sync

## v0.9.0 — 2026-09-14

### Features
- **login:** asks for every scope and every organization by default; the device page lists all scopes as checkboxes, pre-selected and locked by the role; --scope narrows

## v0.8.0 — 2026-09-14

### Features
- **core:** the catalog is index.json — Matrix.from_json/from_dict with types, stacks, frameworks and icons; templates ref defaults to main

### Docs
- index.json, raw catalog and the templates ref

### Tests
- index.json fixtures; catalog from the published index and its fallback

## v0.7.1 — 2026-09-14

### Features
- **core:** access catalog with labels and descriptions; Releaser.next_version and GitFlow.plan_branch previews

### Docs
- previews and the access catalog
- registry without a file fallback
- registry adoption

### Tests
- **api:** access catalog, next-version and branch plan previews
- **api:** registry on the database everywhere; adoption renames apps.json
- **api:** registry adopts apps.json
- **api:** dead OAuth token on host access

### Style
- **test:** ruff format

## v0.7.0 — 2026-09-13

### Features
- **cli:** action-platform worker
- **api:** directory, credentials and imports in Python — projects, apps, teams, members, source-host tokens decrypted (and refreshed) from the web app's ciphertext, commit identity, template sources, releases and pull requests copied from the host
- **api:** auth owned by the API — sign-up/sign-in with better-auth-compatible scrypt hashes and signed cookies, sessions, organizations and members, RFC 8628 device flow, scoped JWT tokens, per-IP rate limits
- **core:** access rules in Python — roles, permissions, scopes, grantable scopes and Grant

### Docs
- the web app is a client; management routes; what the database holds; setup wizard
- registry in the database, jobs and the worker, async calls
- the /api/v1 gate, what the API fills in, what still lives in the web app
- auth endpoints, access rules in Python, setup wizard and self-hosting variables

### Tests
- **api:** management routes — projects and apps, teams, members and invitations, hosts, OAuth apps and flows, settings, template sources
- **api:** queue claim/finish/retry/reap, async route to worker, job visibility, workspace rebuilt
- **api:** the gate — identity, directory, management, reach, credentials, ciphertext, template sources
- **api:** accounts, cookies, device flow, tokens, members, rate limits

### Build
- **api:** cryptography for the source-host ciphertext
- sentry-sdk in the dev group too
- fastapi, sqlalchemy and alembic in the dev group so CI runs the API tests

### Style
- **api:** blank lines between the steps inside functions
- **core:** ruff format

### Chores
- **deploy:** web container without database, secret or config volume; image without drizzle
- **deploy:** worker service on the API image, sharing apdata
- **deploy:** API receives the OAuth app credentials to refresh host tokens
- **deploy:** API receives AP_AUTH_SECRET and AP_PUBLIC_URL

## v0.6.13 — 2026-09-13

### Features
- **cli:** db status and db migrate
- **api:** own the database — SQLAlchemy models for every web table plus job, Alembic migrations run on boot, an existing web schema is adopted, AP_DATABASE_URL and get_db

### Bug Fixes
- **core:** match remote tags and branches by full ref, so web/v0.6.13 no longer shadows v0.6.13
- **web:** open redirect closed, security headers, HKDF subkeys and audience on tokens, OAuth state bound to the user, timeouts on every outbound call, rate limits, explicit read rules, filtered queries, pool size via env
- **api:** refuse to start without AP_API_TOKEN unless AP_ALLOW_UNAUTHENTICATED=1; tighter CORS; proxy headers; credentials file created 0600; bearer tokens redacted from remote errors

### Docs
- database concept guide, db commands, self-hosting variables; stray conflict markers removed

### Tests
- **api:** migrations from empty and from a web-created schema, sessions, job dedupe, boot wiring

### Build
- **api:** sqlalchemy, alembic, psycopg and pymysql in the api extra

### Chores
- **deploy:** API gets AP_DATABASE_URL and waits for Postgres in every compose file

## v0.6.12 — 2026-09-13

### Features
- Bitbucket Pipelines as a CI provider — install, wizard, import, auto-heal default to it for Bitbucket remotes

## v0.6.11 — 2026-09-13

### Bug Fixes
- **providers:** Bitbucket sends an OAuth access token as Bearer instead of Basic with the git pseudo-user

## v0.6.10 — 2026-09-13

### Features
- **core:** install picks GitLab CI for a GitLab remote when no CI is chosen

### Docs
- **readme:** documentation map by context, scoped tokens and connected apps, versions and changelogs
- index links changelogs, versions, contributing, code of conduct, security and license
- index leads with what the reader wants to do; conventions and glossary
- one file per context and topic (start, use, concept, contribute); real routes, tools, flags and tables; access control, API and getting started guides

## v0.6.9 — 2026-09-13

### Features
- **mcp:** report the MCP client's name to the platform; organization argument on organization-level tools

### Bug Fixes
- **cli:** login and whoami name the project and app the token is limited to
- **api:** a fetch the code host refuses fails the sync with a reason instead of a 500

### Docs
- device approval, all-organization tokens, connected apps

## v0.6.8 — 2026-09-13

### Features
- **mcp:** whoami with role, scope and permissions; current_context; organization, project, team and member tools including management

### Docs
- token reach, connected apps, MCP orientation and management tools

## v0.6.7 — 2026-09-13

### Features
- **cli:** login polls on the OAuth error code and mints a scoped bearer token (--scope, --name)

### Bug Fixes
- **core:** fall back to tracking refs when the remote cannot be asked without credentials

### Refactoring
- **api:** services, CLI and MCP tools call Repository, GitFlow, Installer and Manifest
- module-level imports everywhere the dependency graph allows
- **core:** TemplateStore, LanguageDetector and Installer (plan/apply) split out of templates.py and install.py
- **core:** Manifest object over platform.toml
- **core:** Version, VersionFiles, Releaser (plan → apply) and Deployer behind the ActionPlatform facade
- **core:** GitFlow(repo) replaces branching, pullrequest and the audit/hooks functions; gitflow.py is the rules only
- **core:** Repository — every git command on one clone, follow_remote and stashed included; git.py keeps only the policies

### Docs
- the objects in the core
- token scopes, API tokens card and mobile layout

## v0.6.6 — 2026-09-13

### Features
- **api:** sync moves a branch with leftover local commits to its remote, keeping uncommitted work
- **api:** put the platform files back whenever a clone is opened without platform.toml

### Bug Fixes
- **api:** configuration commits are made with the identity sent in the request, not only the push
- **api:** one SourceCredentials model where the token and the commit identity are each optional

### Docs
- commit identity travels with every request
- self-healing clones, automatic sync reset and the pull request banner

## v0.6.5 — 2026-09-13

### Features
- **api:** report the api component version in /api/version and Sentry; sidebar shows web, api and lib versions
- **api:** sync leaves merged branches, follows rewritten remotes and accepts reset=true to match the remote

### Bug Fixes
- **core:** fast-forward before a release and roll the commit and tag back when the push is refused

### Docs
- sync reset, release rollback and Sentry capture of action failures

### Chores
- strip comments from the generated API client and the git hooks

## v0.6.4 — 2026-09-13

### Features
- **api:** optional Sentry reporting for the API and the CLI via AP_SENTRY_DSN
- **web:** commit identity per organization, set in setup and settings, sent with every platform commit

### Bug Fixes
- **core:** audit protected branches from the platform install commit and stop flagging merged pull requests as direct commits
- **api:** sync stashes local changes around the pull instead of refusing
- **api:** answer 400 instead of 500 when a clone has no platform.toml, and add POST /apps/{id}/install to write it again
- **web:** server actions never throw past their boundary; request errors are logged as JSON; platform git email cloud@actionplatform.io
- **api:** commits on the platform are authored by the signed-in user, with a platform default identity
- list and discard uncommitted changes in the workspace, undo release writes when the commit fails, show the sync error
- **providers:** check credentials when a call is made, not when platform.toml is read — the API applies the request token after loading the config
- **web:** apps without a remembered host pick the organization's matching host before push, release and pull request
- **web:** create the GitHub App as public so it can be installed on any organization; say so when GitHub skips the account picker

### Docs
- observability guide, Sentry variables in the compose files and the reinstall flow
- **readme:** keep only the cli, web and api version badges

## v0.6.3 — 2026-09-13

### Features
- **web:** namespace choice for GitLab groups and Bitbucket workspaces when creating an app, with the same access check as GitHub

### Bug Fixes
- **gitlab:** authenticate API calls with Authorization: Bearer so OAuth tokens work, not only personal access tokens
- **web:** pick the GitHub organization from the app's installations when creating an app

## v0.6.2 — 2026-09-13

### Bug Fixes
- **hooks:** keep and chain existing git hooks; honour core.hooksPath and never touch a versioned hooks directory
- **api:** refuse repositories whose symlinks escape the workspace; resolve paths before removing

### Docs
- code of conduct, contributing guide and security policy

### Tests
- unittest classes mirroring the package layout; shared builders in tests/support

## v0.6.1 — 2026-09-13

### Bug Fixes
- **manifest:** serialize user values as TOML strings and validate owner/repo before writing platform.toml

## v0.6.0 — 2026-09-13

### Features
- **web:** repository owner per source host — set from the GitHub installation on connect, selectable in Settings
- **api:** optional shared token — every route but /api/version requires Authorization: Bearer AP_API_TOKEN

### Bug Fixes
- **git:** validate branch and tag names before they reach git argv and terminate options explicitly
- **remote:** device login matches the OAuth error codes exactly, explains an expired code and retries transient network errors
- **api:** clone only https urls, optionally from ACTION_PLATFORM_GIT_HOSTS; git protocol policy per subprocess
- **api:** scope git credentials to the request with a context variable instead of mutating the process environment

### Docs
- **readme:** badges for cli, images and ci; teams, roles, template repositories and import; browser flow diagram

### Chores
- merge master into git url policy
- **settings:** drop the unused SLACK_WEBHOOK setting
- **deploy:** generate AP_API_TOKEN in install.sh, compose and the Dokploy template; document the trust boundary

## v0.5.0 — 2026-09-13

### Features
- **install:** LAST_VERSION starts at 0.0.0 or at the newest tag; app header prefers the registered name
- **install:** work without a detectable language; language choice when importing from the web
- import a repository without platform.toml — install on add from the web, CLI/MCP, then commit on a branch with a pull request
- **templates:** any git repository can be a template source — copied as-is, platform files added when missing
- **api:** template sources — merged matrix, init/cloud/service from a custom repository, remote flow and configuration tools

### Bug Fixes
- **install:** name platform.toml after the repository; skip the code-quality workflow when there is no language
- **github:** explain a 403 from a GitHub App that cannot create repositories
- **templates:** a plain repository template resolves under any type; the chosen type wins
- **templates:** detect language by manifest or source files; plain repositories without one still get platform.toml
- **templates:** plain repositories get a Repositories category and resolve without a stack
- **templates:** explain a source without index.toml

### Docs
- template repositories, remote MCP tools, edit-configuration skill

## v0.4.0 — 2026-09-13

### Features
- **api:** modular api/v1 with configuration, flow, branch-aware release and resilient sync
- the Action Platform logo — favicon, sidebar, auth and setup pages, README
- **web:** create the GitHub App through the manifest flow — no manual OAuth app
- **deploy:** Dokploy template — generated secrets and domain, one-paste import

### Bug Fixes
- **deploy:** always pull images on redeploy

### Docs
- web app teams, roles, configuration and sync
- mermaid diagrams — topology, credentials flow, data model, releases, hierarchy, wizard, mcp
- handbook under docs/ — self-hosting, web app, CLI, git-flow, platform.toml, templates, MCP, releases, architecture, development; README indexes it
- **deploy:** one-line header on the Dokploy compose
- **deploy:** compose file and steps for Dokploy

### CI
- **trivy:** fail on findings, upload sarif only on public repositories
- name the docker workflow Package Docker, grant actions:read to trivy sarif upload
- Docker Hub namespace actionplatformio

### Style
- ruff format api services and tests

### Chores
- strip comments from source, configs and workflows; nextCookies last

## v0.3.1 — 2026-09-12

### Bug Fixes
- **core:** track core/manifest — was hidden by the MANIFEST ignore rule

## v0.3.0 — 2026-09-12

### Features
- **release:** --component on the CLI, MCP and API
- **release:** components — per-path version, changelog and <name>/vX.Y.Z tags
- **remote:** device-flow login, hosted client and MCP --remote tools
- **api:** apps by git url in workspaces, init from templates, push, per-request source credentials, --reload
- **web:** typed API client from OpenAPI, auth and db wiring
- **cli:** action-platform api serves the web app's API and registers the cwd

### Refactoring
- **cli:** import from the new core packages; mcp --remote flag
- **core:** split into manifest, scaffold, flow and release packages; providers/source registry

### Docs
- releases per component
- web app and platform README — self-host, hierarchy, layout
- apps/web README and the browser section in the main README

### Tests
- **release:** component releases, root exclusion, rc counters
- **api:** registry roundtrip and read-only endpoints over a throwaway repo

### Build
- **deploy:** trim Dockerfile.api
- **deploy:** Dockerfiles, compose with optional Traefik, one-command install.sh
- **web:** tailwind v4, simple-icons, better-auth plugins, per-engine drizzle configs, standalone output
- **web:** Next.js 15 app in apps/web — Tailwind v4, drizzle, better-auth, openapi-typescript
- api extra (fastapi, uvicorn); httpx for tests

### CI
- images per component tag; PyPI only on repository releases
- mirror images to GHCR alongside Docker Hub
- publish images to Docker Hub instead of GHCR
- publish api and web images to GHCR on release tags

### Chores
- **platform:** declare web and api release components
- **platform:** align versions with 0.2.0; English __description__

## v0.2.0 — 2026-09-12

### Features
- **mcp:** prompts for new service, ship feature, release, deploy, adopt, fix git-flow; rc in gitflow_rules
- **release:** refuse existing tags before writing; rc pre-releases off main/master
- **install:** record ci in platform.toml and default to it
- **release:** sync version into pyproject, package.json and __version__

### Docs
- git-flow diagram and rules, MCP prompts
- **skills:** rc releases in start-branch and open-pull-request
- **release:** rc behaviour in tool, skill and README
- ci in platform.toml
- tagline — your platform team, as a CLI
- **pyproject:** shorter description

### Tests
- **mcp:** prompts order tools and stop before irreversible steps
- **release:** stable on main, rc increments, tag guard, same-version guard
- **install:** ci written and read from platform.toml

### Chores
- **platform:** align pyproject and __version__ with LAST_VERSION 0.1.2

## v0.1.2 — 2026-09-12

### CI
- **pypi:** fail loudly when a file already exists instead of skipping

## v0.1.1 — 2026-09-12

### Docs
- absolute cover image URL so it renders on PyPI

## v0.1.0 — 2026-09-12

### Features
- **mcp:** propose_pull_request and open_pull_request tools
- **cli:** pr command
- **pr:** propose and open pull requests from git-flow branches
- **install:** copy hooks into .git/hooks instead of a tracked .githooks
- **hooks:** bundle git hooks in the package
- dogfood devtool config + improve CLI UX
- initial devtool scaffolding

### Docs
- pr command
- **skills:** open-pull-request replaces prepare-pull-request
- **mcp:** skills and tool help reflect hooks in .git/hooks
- **cli:** help text reflects .git/hooks

### Tests
- **pr:** proposal, targets, refusals, open
- **install:** hooks land in .git/hooks and refresh from the package

### CI
- **trivy:** pin trivy-action to v0.36.0

### Chores
- **platform:** PyPI metadata and reset version before first release
- **release:** 0.1.1
- **platform:** update hooks
- untrack PLAN.md and drop reference from README

## v0.1.1 — 2026-09-12

### Chores
- **platform:** update hooks
