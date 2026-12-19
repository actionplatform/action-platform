# Hub

The hub is where an organization publishes the skills, plugins and assets its agents and people reuse, and where they install them from. The web app labels it **Registry**; the CLI and the MCP call it `hub`.

## Items and versions

An item has a kind, a slug and a level of visibility. Each version is a package: a folder with `SKILL.md`, `plugin.json` or `asset.json` at its root, and the kind is the manifest found.

| Kind | What it is |
|---|---|
| `skill` | instructions an agent loads, rendered for each target it declares |
| `plugin` | a package installed through pip |
| `asset` | any other file set, installed into a folder you choose |

An item belongs to the organization, to one project or to one app. Who may see it follows that level; an item the caller does not reach does not exist for them. A version number is semantic and must be above the newest one. A skill or plugin package is at most 1 MiB and an asset at most 5 MiB. A **yanked** version stays downloadable but is no longer installed. Each organization has its own items and a storage quota (100 MiB by default). The official plugins from the [plugins index](use_plugins.md) are listed beside them as read-only items with the visibility `official`: they can be found, not published to or yanked.

## Quality gate

Every upload is linted with the same deterministic rules the CLI runs locally (`action-platform hub lint`). The result is a score from 0 to 100 and a band: `excellent` from 90, `good` from 70 and `blocked` below it. Each finding is hard or soft. A package is accepted only with no hard failure and a score at or above the minimum, 70 by default. A rejection answers with the full report, each finding with its rule, message and fix.

## Targets

A skill declares the targets it is for, and the platform renders it with that target's adapter: `claude`, `codex`, `cursor`, `gemini`, `qwen`, `windsurf`, `copilot` and `chatgpt`. `install` writes the rendered result where the target reads it; `export` renders it to a folder or a zip without installing or recording anything.

## Permissions

| Permission | Allows |
|---|---|
| `hub.read` | find, download and install |
| `hub.publish` | create items and publish versions |
| `hub.admin` | yank a version |

The permission applies at the item's level: an owner or admin for the organization's items, a developer and up for a project's or an app's.

## Where to use it

| Surface | How |
|---|---|
| CLI | [`action-platform hub`](use_cli.md): `lint`, `publish`, `search`, `info`, `install`, `export`, `yank` |
| MCP | `hub_lint`, `hub_search`, `hub_info`, `hub_publish`, `hub_install`, `hub_export`, `hub_yank`; see [MCP](use_mcp.md) |
| Web | the Registry page: [The web app](use_web.md) |
| API | `hub/items`: [API](use_api.md) |

`publish`, `install` and `yank` are dry runs until you confirm, like the rest of the platform. An install checks the downloaded archive against the planned sha256 before it writes anything, and the platform records the install of that version for that target.
