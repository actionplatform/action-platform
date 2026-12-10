# Hub target: qwen

Agent Skills for Qwen Code, the coding agent from Alibaba's Qwen team. Verified against the official docs on 2026-12-10.

Sources:

- https://qwenlm.github.io/qwen-code-docs/en/users/features/skills/ (locations and frontmatter)
- https://agentskills.io/specification (the Agent Skills standard, used for the portable limits)

## Layout

A skill is a folder with a required `SKILL.md` and optional supporting files.

| Scope | Install path |
| --- | --- |
| user (personal) | `~/.qwen/skills/<slug>/SKILL.md` |
| project | `<repo>/.qwen/skills/<slug>/SKILL.md` |

`~/.agents/skills/` and `.agents/skills/` are read too; when both hold a skill of the same name, the `.qwen` one wins. Extra folders come from the `skills.directories` setting. When names collide the first match wins: project, personal (including custom folders), extension, bundled. Extension skills are registered as `<extension>:<name>`; the prefix is added at load time.

The canonical hub folder is already this layout, so `render` returns it unchanged (after the `variants/qwen/` overlay).

## Frontmatter

| Key | Rule |
| --- | --- |
| `name` | Required: a non-empty string matching `/^[\p{L}\p{N}_:.-]+$/u`; whitespace, slashes and brackets are rejected at parse time. Lowercase ASCII with hyphens is recommended for shared names. |
| `description` | Required: a non-empty string. Say what the skill does and when to use it. |
| `priority` | Optional finite number. Higher sorts earlier in the `/skills` listing only; invalid or missing counts as 0. |
| `paths` | Optional glob patterns relative to the project root; the skill stays hidden from the model until a matching file is touched. |
| `user-invocable: false` | Hides the skill from `/<skill-name>` and the picker, not from the model. |
| `disable-model-invocation: true` | Hides the skill from the model, not from the user. |
| `hooks` | Optional frontmatter hooks such as `PreToolUse`; read for project, user and bundled skills, not extension skills. |
| `allowedTools` | Read by Qwen Code. An `allowed-tools` field written for another agent is ignored. |
| `license`, `compatibility`, `metadata` | Standard fields; the docs do not list them. |

The docs state no length limit on any field. The portable limits (name 64 characters of lowercase letters, numbers and single hyphens; description 1,024; compatibility 500) come from the Agent Skills standard and are soft here so a Qwen-only skill is not rejected for them. Keep `SKILL.md` under 500 lines (the standard's recommendation). The docs page does not cover the `QWEN.md` context file, so it is not produced.

## Rules

| Rule | Severity | Check |
| --- | --- | --- |
| `qwen-skill-md` | hard | `SKILL.md` at the root |
| `qwen-frontmatter` | hard | frontmatter parses |
| `qwen-name-present` | hard | not empty |
| `qwen-name-chars` | hard | only letters, numbers, `_`, `:`, `.` and `-` |
| `qwen-description-present` | hard | not empty |
| `qwen-priority` | hard | a finite number when present |
| `qwen-name-portable` | soft (2) | at most 64 characters, lowercase letters, numbers and single hyphens |
| `qwen-description-length` | soft (2) | at most 1,024 characters |
| `qwen-compatibility-length` | soft (2) | at most 500 characters |
| `qwen-allowed-tools` | soft (1) | `allowed-tools` is ignored; use `allowedTools` (it is not reported twice as unknown) |
| `qwen-name-slug` | soft (2) | `name` equals the folder name (the slug) when it is known |
| `qwen-unknown-keys` | soft (2) | only the standard keys, the Qwen keys above and the hub keys `version` and `targets` |
| `qwen-body-length` | soft (3) | body at most 500 lines |

Conformance tests: `tests/core/hub/targets/test_qwen.py`, fixtures in `tests/core/hub/targets/fixtures/qwen/`.
