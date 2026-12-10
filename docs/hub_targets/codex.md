# Hub target: codex

Agent Skills for OpenAI Codex (CLI, IDE extension, app). Verified against the official docs and the open source loader on 2026-12-10.

Sources:

- https://learn.chatgpt.com/docs/build-skills (the page `https://developers.openai.com/codex/skills` redirects here)
- https://github.com/openai/codex/blob/main/codex-rs/skills/src/parser.rs (the loader: frontmatter parsing and `name` limit)
- https://github.com/openai/codex/blob/main/codex-rs/skills/src/interface.rs (`agents/openai.yaml` limits)
- https://agentskills.io/specification (the Agent Skills standard Codex follows)

## Layout

A skill is a folder with a required `SKILL.md` (YAML frontmatter plus instructions) and optional `scripts/`, `references/`, `assets/` and `agents/openai.yaml` (appearance, invocation policy and tool dependencies).

| Scope | Install path |
| --- | --- |
| user | `~/.agents/skills/<slug>/SKILL.md` |
| project | `<repo>/.agents/skills/<slug>/SKILL.md` |

Codex also scans `.agents/skills` in every folder from the working directory up to the repository root, `/etc/codex/skills` (admin) and the skills bundled with Codex. Skills with the same `name` are not merged.

The canonical hub folder is already this layout, so `render` returns it unchanged (after the `variants/codex/` overlay).

## Frontmatter

| Key | Rule |
| --- | --- |
| `name` | Required by the docs. The loader defaults it to the folder name when empty, rejects more than 64 characters and does not check the characters. The Agent Skills standard adds: lowercase letters, numbers and hyphens only, no leading, trailing or doubled hyphen, equal to the folder name. |
| `description` | Required, not empty (the loader rejects an empty one). Codex collapses it to one line and shortens descriptions first when the skills list outgrows its budget. The standard caps it at 1,024 characters. The docs ask for the key use case and trigger words first. |
| `compatibility` | Standard field, at most 500 characters. |
| `license`, `metadata`, `allowed-tools` | Standard fields. Codex reads only `name`, `description` and `metadata.short-description`; other keys are ignored. |
| any other key | Ignored by Codex. |

The skills list Codex loads at startup (name, description and path of every skill) uses at most 2% of the context window, or 8,000 characters when the window is unknown. The docs set no character limit on `name` or `description` and no size limit on files. `SKILL.md` should stay under 500 lines (the standard's recommendation).

## Rules

The adapter applies the Codex loader plus the Agent Skills standard, so a skill that passes installs in Codex and in every other standard-compliant tool.

| Rule | Severity | Check |
| --- | --- | --- |
| `codex-skill-md` | hard | `SKILL.md` at the root |
| `codex-frontmatter` | hard | frontmatter parses |
| `codex-name-shape` | hard | at most 64 characters, `[a-z0-9-]`, no leading, trailing or doubled hyphen |
| `codex-description-present` | hard | not empty |
| `codex-description-length` | hard | at most 1,024 characters |
| `codex-compatibility-length` | hard | at most 500 characters |
| `codex-name-slug` | soft (2) | `name` equals the folder name (the slug) when it is known |
| `codex-unknown-keys` | soft (2) | only the standard keys, plus the hub keys `version` and `targets` |
| `codex-body-length` | soft (3) | body at most 500 lines |

Conformance tests: `tests/core/hub/targets/test_codex.py`, fixtures in `tests/core/hub/targets/fixtures/codex/`.
