# Hub target: cursor

Agent Skills for Cursor. Verified against the official docs on 2026-12-10.

`cursor.com/docs/*` now redirects (HTTP 308) to the documentation host `docs.grok.com`, where Cursor's Agents Window docs live. Sources:

- https://cursor.com/docs/skills (redirects to https://docs.grok.com/build/agents-window/skills)
- https://cursor.com/docs/rules (redirects to https://docs.grok.com/build/agents-window/rules)
- https://agentskills.io/specification (the Agent Skills standard Cursor follows)

## Why skills and not rules

The issue names Cursor rules. The current docs support the Agent Skills standard natively, and ship `/migrate-to-skills` to convert rules into skills. The canonical hub folder is an Agent Skill, so the adapter installs it as a skill: scripts, references and assets survive, which a single rule file cannot carry. Rules are documented below for reference and are not produced by this adapter.

## Layout

A skill is a folder with a required `SKILL.md` and optional `scripts/`, `references/` and `assets/`.

| Scope | Install path |
| --- | --- |
| user | `~/.cursor/skills/<slug>/SKILL.md` |
| project | `<repo>/.cursor/skills/<slug>/SKILL.md` |

Cursor also reads `.agents/skills/`, `~/.agents/skills/`, and for compatibility `.claude/skills/`, `.codex/skills/` and their user-level twins. Skill folders can be nested in category folders and `.cursor/skills/` folders inside subdirectories scope their skills to that directory.

The canonical hub folder is already this layout, so `render` returns it unchanged (after the `variants/cursor/` overlay).

## Frontmatter

| Key | Rule |
| --- | --- |
| `name` | Required. Lowercase letters, numbers and hyphens only. Must match the parent folder name. The standard caps it at 64 characters. |
| `description` | Required. Says what the skill does and when to use it; the agent uses it to decide relevance. A skill without one is hard to pick automatically. The standard caps it at 1,024 characters. |
| `paths` | Glob patterns (comma-separated string or list) that surface the skill only for matching files. `globs` is the legacy fallback. |
| `disable-model-invocation` | `true` makes the skill run only through `/skill-name`. |
| `icon`, `color` | Badge shown when the skill is used as a Custom Mode. |
| `metadata` | Arbitrary key-value mapping. |
| `license`, `compatibility`, `allowed-tools` | Standard fields, not listed by Cursor; `compatibility` is at most 500 characters in the standard. |

The docs set no character limit on any field; the limits above come from the Agent Skills standard so the skill also installs elsewhere. Keep `SKILL.md` under 500 lines (the standard's recommendation).

## Reference: rules

Project rules are `.mdc` files in `.cursor/rules/` (folders allowed) with frontmatter `description`, `globs` and `alwaysApply`; a plain `.md` in that folder is ignored by the Agents Window. User and Team rules live in the app settings, not on disk, and `AGENTS.md` works in the project root and subdirectories. Rules should stay under 500 lines. None of this is rendered by the adapter.

## Rules

| Rule | Severity | Check |
| --- | --- | --- |
| `cursor-skill-md` | hard | `SKILL.md` at the root |
| `cursor-frontmatter` | hard | frontmatter parses |
| `cursor-name-shape` | hard | at most 64 characters, `[a-z0-9-]` |
| `cursor-name-slug` | hard | `name` equals the folder name (the slug) when it is known |
| `cursor-description-present` | hard | not empty |
| `cursor-description-length` | hard | at most 1,024 characters |
| `cursor-compatibility-length` | hard | at most 500 characters |
| `cursor-unknown-keys` | soft (2) | only the standard keys, the Cursor keys above and the hub keys `version` and `targets` |
| `cursor-body-length` | soft (3) | body at most 500 lines |

Conformance tests: `tests/core/hub/targets/test_cursor.py`, fixtures in `tests/core/hub/targets/fixtures/cursor/`.
