# Hub target: copilot

Agent Skills for GitHub Copilot. Verified against the official GitHub docs on 2026-12-10.

Sources:

- https://docs.github.com/en/copilot/concepts/agents/about-agent-skills (locations and surfaces)
- https://docs.github.com/en/copilot/how-tos/use-copilot-agents/coding-agent/create-skills (`SKILL.md` format)
- https://docs.github.com/en/copilot/how-tos/configure-custom-instructions/add-repository-instructions (custom instructions)
- https://agentskills.io/specification (the Agent Skills standard, used for the portable limits)

## Layout

A skill is a folder with a required `SKILL.md` (the file name must be exactly that) and optional scripts and resources; Copilot discovers every file in the folder when the skill is invoked.

| Scope | Install path |
| --- | --- |
| user (personal) | `~/.copilot/skills/<slug>/SKILL.md` |
| project | `<repo>/.github/skills/<slug>/SKILL.md` |

Copilot also reads `.claude/skills/` and `.agents/skills/` in the repository and `~/.agents/skills/` in the home folder. Skills work in the GitHub Copilot app, Copilot CLI, the cloud agent and code review on GitHub.com, and agent mode in VS Code, Visual Studio and JetBrains IDEs (by IDE version). Personal skills reach a cloud sandbox only through `.copilot/skills` in a dotfiles repository, so check the surface before assuming a personal skill is available.

The canonical hub folder is already this layout, so `render` returns it unchanged (after the `variants/copilot/` overlay).

## Frontmatter

| Key | Rule |
| --- | --- |
| `name` | Required: lowercase, hyphens for spaces; it typically matches the folder name. No length limit is stated; the Agent Skills standard caps it at 64 characters. |
| `description` | Required: what the skill does and when Copilot should use it. No limit is stated; the standard caps it at 1,024 characters. |
| `license` | Optional description of the license. |
| `allowed-tools` | Optional tools Copilot may use without confirmation, for example `shell`. |
| `compatibility`, `metadata` | Standard fields; the GitHub docs do not list them. `compatibility` is at most 500 characters in the standard. |

Keep `SKILL.md` under 500 lines (the standard's recommendation).

## Reference: custom instructions

Not produced by this adapter. Repository-wide instructions are `.github/copilot-instructions.md`; path-specific ones are `.github/instructions/NAME.instructions.md` with an `applyTo` glob in the frontmatter (on GitHub.com only for the cloud agent and code review); agent instructions are `AGENTS.md` files anywhere in the repository (the nearest wins), or a `CLAUDE.md` or `GEMINI.md` in the root. The docs state no size limit.

## Rules

| Rule | Severity | Check |
| --- | --- | --- |
| `copilot-skill-md` | hard | `SKILL.md` at the root |
| `copilot-frontmatter` | hard | frontmatter parses |
| `copilot-name-present` | hard | not empty |
| `copilot-name-shape` | hard | lowercase letters, numbers and hyphens only |
| `copilot-description-present` | hard | not empty |
| `copilot-name-length` | soft (2) | at most 64 characters |
| `copilot-description-length` | soft (2) | at most 1,024 characters |
| `copilot-compatibility-length` | soft (2) | at most 500 characters |
| `copilot-name-slug` | soft (2) | `name` equals the folder name (the slug) when it is known |
| `copilot-unknown-keys` | soft (2) | only the standard keys, plus the hub keys `version` and `targets` |
| `copilot-body-length` | soft (3) | body at most 500 lines |

Conformance tests: `tests/core/hub/targets/test_copilot.py`, fixtures in `tests/core/hub/targets/fixtures/copilot/`.
