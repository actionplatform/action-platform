# Hub target: windsurf

Agent Skills for Windsurf (now Devin Desktop). Verified against the official docs on 2026-12-10.

`docs.windsurf.com` now redirects (HTTP 308) to `docs.devin.ai`: Windsurf became Devin Desktop, its Cascade agent is documented as legacy ("Devin Desktop no longer starts new Cascade conversations"), and new conversations use Devin Local. The Windsurf-era skills page (`docs.windsurf.com/windsurf/cascade/skills`) no longer exists, so the paths below are the ones the current docs name. The legacy Cascade global skills folder is not documented there and is not used.

Sources:

- https://docs.windsurf.com/windsurf/cascade/skills (308 to https://docs.devin.ai/desktop/cascade/skills, which serves the Devin Local customizations page)
- https://docs.devin.ai/desktop/devin-local/customizations.md (skills, rules, scopes)
- https://docs.devin.ai/desktop/cascade.md (legacy Cascade: workflows, 12,000 character limit)
- https://agentskills.io/specification (the Agent Skills standard, used for the portable limits)

## Layout

A skill is a folder with a required `SKILL.md` and supporting files (scripts, templates) alongside it. Skills use progressive disclosure: only `name` and `description` are shown to the model until the skill is invoked.

| Scope | Install path |
| --- | --- |
| user (global) | `~/.config/devin/skills/<slug>/SKILL.md` |
| project (workspace) | `<repo>/.devin/skills/<slug>/SKILL.md` |

Also read: `.agents/skills/` and the legacy `.windsurf/skills/` in the workspace, and `~/.agents/skills/` globally. Plugins can ship skills too.

The canonical hub folder is already this layout, so `render` returns it unchanged (after the `variants/windsurf/` overlay).

## Frontmatter

| Key | Rule |
| --- | --- |
| `name` | Required: unique identifier, lowercase letters, numbers and hyphens, used to invoke the skill. No length limit is stated; the Agent Skills standard caps it at 64 characters. |
| `description` | Required: what the skill does and when to invoke it. No limit is stated; the standard caps it at 1,024 characters. |
| `license`, `compatibility`, `metadata`, `allowed-tools` | Standard fields; the docs document only `name` and `description`. `compatibility` is at most 500 characters in the standard. |

Keep `SKILL.md` under 500 lines (the standard's recommendation).

## Reference: rules and workflows

Not produced by this adapter. Rules are one-per-file Markdown in `.devin/rules/*.md` (legacy `.windsurf/rules/*.md`) with optional `trigger` frontmatter (`always_on`, `glob` with `globs`, `model_decision`, `manual`); `.devin/global_rules.md`, `~/.devin/rules/` and `AGENTS.md` are always-on. The docs state no rule size limit. Workflows are Markdown files in `.devin/workflows/` (legacy `.windsurf/workflows/`, global `~/.codeium/windsurf/global_workflows/`), manual-only, limited to 12,000 characters each, and exist only in the legacy Cascade agent: Devin Local does not support them and the docs tell users to migrate them to skills.

## Rules

| Rule | Severity | Check |
| --- | --- | --- |
| `windsurf-skill-md` | hard | `SKILL.md` at the root |
| `windsurf-frontmatter` | hard | frontmatter parses |
| `windsurf-name-present` | hard | not empty |
| `windsurf-name-shape` | hard | lowercase letters, numbers and hyphens only |
| `windsurf-description-present` | hard | not empty |
| `windsurf-name-length` | soft (2) | at most 64 characters |
| `windsurf-description-length` | soft (2) | at most 1,024 characters |
| `windsurf-compatibility-length` | soft (2) | at most 500 characters |
| `windsurf-name-slug` | soft (2) | `name` equals the folder name (the slug) when it is known |
| `windsurf-unknown-keys` | soft (2) | only the standard keys, plus the hub keys `version` and `targets` |
| `windsurf-body-length` | soft (3) | body at most 500 lines |

Conformance tests: `tests/core/hub/targets/test_windsurf.py`, fixtures in `tests/core/hub/targets/fixtures/windsurf/`.
