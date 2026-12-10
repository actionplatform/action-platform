# Hub target: gemini

Agent Skills for Gemini CLI. Verified against the official docs and the open source loader on 2026-12-10.

The docs note that Gemini CLI was replaced by Antigravity CLI on 2026-06-18 for unpaid-tier and Google One users; the skill format below is the Gemini CLI one and was not checked against Antigravity.

Sources:

- https://geminicli.com/docs/cli/skills/ (locations and precedence)
- https://geminicli.com/docs/cli/creating-skills/ (`SKILL.md` frontmatter)
- https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/skills/skillLoader.ts (the loader: what it reads)
- https://geminicli.com/docs/cli/gemini-md/ (context files)
- https://geminicli.com/docs/cli/custom-commands/ (commands)
- https://agentskills.io/specification (the Agent Skills standard)

## Layout

A skill is a folder with a required `SKILL.md` and optional `scripts/`, `references/` and `assets/`. When a skill is activated the model can read the whole folder.

| Scope | Install path |
| --- | --- |
| user | `~/.gemini/skills/<slug>/SKILL.md` |
| project (workspace) | `<repo>/.gemini/skills/<slug>/SKILL.md` |

`~/.agents/skills/` and `.agents/skills/` are accepted aliases and win over the `.gemini` folders. Precedence, lowest to highest: built-in, extension skills, user, workspace; a higher location overrides a lower one for the same name.

The canonical hub folder is already this layout, so `render` returns it unchanged (after the `variants/gemini/` overlay).

## Frontmatter

| Key | Rule |
| --- | --- |
| `name` | Required: the loader needs a string `name`. The docs say it "should match the directory name". The docs state no characters or length; the Agent Skills standard says at most 64 characters of lowercase letters, numbers and hyphens. |
| `description` | Required: the loader needs a string `description`. The docs call it critical, since Gemini picks the skill from it. The docs state no limit; the standard caps it at 1,024 characters. |
| `license`, `compatibility`, `metadata`, `allowed-tools` | Standard fields. The loader ignores them; `compatibility` is at most 500 characters in the standard. |
| any other key | Ignored by the loader. |

The loader reads only `name` and `description` and falls back to a line parser when the YAML does not load, so a description with a colon still works. Keep `SKILL.md` under 500 lines (the standard's recommendation).

## Reference: context files and commands

Not produced by this adapter. `GEMINI.md` is loaded from `~/.gemini/GEMINI.md`, from the workspace and its parents, and just in time from subdirectories; `context.fileName` in `settings.json` renames it; `@file.md` imports another file; the docs state no size limit. Custom commands are `.toml` files in `~/.gemini/commands/` or `<repo>/.gemini/commands/` with a required `prompt` and an optional `description`; subfolders become `:` namespaces.

## Rules

| Rule | Severity | Check |
| --- | --- | --- |
| `gemini-skill-md` | hard | `SKILL.md` at the root |
| `gemini-frontmatter` | hard | frontmatter parses |
| `gemini-name-present` | hard | not empty |
| `gemini-name-shape` | hard | at most 64 characters, `[a-z0-9-]` |
| `gemini-description-present` | hard | not empty |
| `gemini-description-length` | hard | at most 1,024 characters |
| `gemini-compatibility-length` | hard | at most 500 characters |
| `gemini-name-slug` | soft (2) | `name` equals the folder name (the slug) when it is known |
| `gemini-unknown-keys` | soft (2) | only the standard keys, plus the hub keys `version` and `targets` |
| `gemini-body-length` | soft (3) | body at most 500 lines |

Conformance tests: `tests/core/hub/targets/test_gemini.py`, fixtures in `tests/core/hub/targets/fixtures/gemini/`.
