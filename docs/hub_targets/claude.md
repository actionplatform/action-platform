# Hub target: claude

Agent Skills for Claude Code, claude.ai and the Claude API. Verified against the official docs on 2026-12-10.

Sources:

- https://code.claude.com/docs/en/skills
- https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview

## Layout

A skill is a folder with a required `SKILL.md` (YAML frontmatter plus instructions) and optional files (`reference.md`, `examples.md`, `scripts/`).

| Scope | Install path |
| --- | --- |
| user | `~/.claude/skills/<slug>/SKILL.md` |
| project | `.claude/skills/<slug>/SKILL.md` |

The canonical hub folder is already this layout, so `render` returns it unchanged (after the `variants/claude/` overlay).

## Frontmatter

| Key | Rule |
| --- | --- |
| `name` | API and uploads: required, at most 64 characters, only lowercase letters, numbers and hyphens, no XML tags, no reserved words `anthropic` and `claude`. Claude Code: defaults to the directory name; reserves `anthropic-skills` and `synced`. |
| `description` | API and uploads: required, not empty, at most 1,024 characters, no XML tags. Must say what the skill does and when to use it. Claude Code: combined with `when_to_use`, cut at 1,536 characters in the skill listing. |
| `compatibility` | String of at most 500 characters. |
| `license`, `metadata`, `allowed-tools` | Accepted everywhere. |
| `when_to_use`, `argument-hint`, `arguments`, `disable-model-invocation`, `user-invocable`, `disallowed-tools`, `model`, `effort`, `context`, `agent`, `background`, `hooks`, `paths`, `shell` | Claude Code extensions. claude.ai and the Skills API reject them on upload. |
| any other key | Ignored by Claude Code. Rejected on upload. |

`SKILL.md` should stay under 500 lines (a recommendation, not a hard limit).

## Rules

The adapter applies the strictest of Claude Code and the upload surfaces, so a skill that passes installs everywhere.

| Rule | Severity | Check |
| --- | --- | --- |
| `claude-skill-md` | hard | `SKILL.md` at the root |
| `claude-frontmatter` | hard | frontmatter parses |
| `claude-name-shape` | hard | at most 64 characters, `[a-z0-9-]` |
| `claude-name-reserved` | hard | no `anthropic`, `claude`, `synced` |
| `claude-description-present` | hard | not empty |
| `claude-description-length` | hard | at most 1,024 characters |
| `claude-no-xml` | hard | no XML tags in name or description |
| `claude-compatibility-length` | hard | at most 500 characters |
| `claude-listing-length` | soft (3) | description plus `when_to_use` at most 1,536 characters |
| `claude-unknown-keys` | soft (2) | only keys Claude knows, plus the hub keys `version` and `targets` |
| `claude-upload-keys` | soft (2) | Claude Code and hub keys are rejected by claude.ai and the Skills API |
| `claude-body-length` | soft (3) | body at most 500 lines |

Conformance tests: `tests/core/hub/targets/test_claude.py`, fixtures in `tests/core/hub/targets/fixtures/claude/`.
