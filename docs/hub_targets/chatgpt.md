# Hub target: chatgpt

Export target for ChatGPT: there is no on-disk install, the destination is a setting in the app. Verified against the official help center on 2026-12-10.

Sources:

- https://help.openai.com/en/articles/20001066 (Skills in ChatGPT: upload steps, scan, plans)
- https://help.openai.com/en/articles/8096356-chatgpt-custom-instructions (custom instructions limits)
- https://help.openai.com/en/articles/8554397-creating-a-gpt (GPT fields and file limits)
- https://help.openai.com/en/articles/10169521-using-projects-in-chatgpt (project instructions and file limits)
- https://learn.chatgpt.com/docs/build-skills (skills in the ChatGPT apps)
- https://agentskills.io/specification (the Agent Skills standard)

## What ChatGPT accepts

| Destination | What the docs say |
| --- | --- |
| Skills | Agent Skills (`SKILL.md` plus supporting files and code), uploaded from the Skills area (Add, then Upload from your computer). ChatGPT scans the upload; a skill can end as Needs Review or Blocked. Available to eligible Business, Enterprise, Healthcare and Edu users; admins control uploads with the "Enable skill uploading" permission. The docs give no upload container (folder or zip), no frontmatter limits and no size limits. |
| Custom instructions | One text field: at most 1,500 characters on Free and Go, at most 5,000 on Plus, Pro, Enterprise, Business and Education. |
| GPTs | Fields: name, description, conversation starters, instructions, knowledge, capabilities. At most 20 knowledge files of at most 512 MB each. The docs give no instructions limit. |
| Projects | An Instructions field with no stated limit; 5, 25 or 40 files by plan. |

Not pinned because no official page states them: the 8,000 characters people report for GPT and project instructions, any `SKILL.md` name or description limit, and the upload container.

## Export

`hub export --target chatgpt` renders two things from the canonical folder (after the `variants/chatgpt/` overlay):

| File | Use |
| --- | --- |
| `skill/<path>` | The skill folder, unchanged, to upload to Skills. |
| `custom-instructions.txt` | The description and the body of `SKILL.md`, frontmatter removed, to paste into custom instructions. |

`install_path` raises an error: a target with no on-disk install cannot be placed by `hub install`.

## Rules

The Skills path follows the Agent Skills standard, the only format the docs name.

| Rule | Severity | Check |
| --- | --- | --- |
| `chatgpt-skill-md` | hard | `SKILL.md` at the root |
| `chatgpt-frontmatter` | hard | frontmatter parses |
| `chatgpt-name-shape` | hard | at most 64 characters, `[a-z0-9-]`, no leading, trailing or doubled hyphen |
| `chatgpt-description-present` | hard | not empty |
| `chatgpt-description-length` | hard | at most 1,024 characters |
| `chatgpt-compatibility-length` | hard | at most 500 characters |
| `chatgpt-instructions-length` | soft (2) | `custom-instructions.txt` at most 5,000 characters |
| `chatgpt-instructions-free-length` | soft (1) | `custom-instructions.txt` at most 1,500 characters |
| `chatgpt-name-slug` | soft (2) | `name` equals the folder name (the slug) when it is known |
| `chatgpt-unknown-keys` | soft (2) | only the standard keys, plus the hub keys `version` and `targets` |
| `chatgpt-body-length` | soft (3) | body at most 500 lines |

The two length rules are soft because the skill upload does not depend on them.

Conformance tests: `tests/core/hub/targets/test_chatgpt.py`, fixtures in `tests/core/hub/targets/fixtures/chatgpt/`.
