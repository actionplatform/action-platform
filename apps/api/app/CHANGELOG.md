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

