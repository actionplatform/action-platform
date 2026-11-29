"""CLI smoke test: the commands a new user runs first, on whatever OS the runner is."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "Smoke",
    "GIT_AUTHOR_EMAIL": "smoke@example.com",
    "GIT_COMMITTER_NAME": "Smoke",
    "GIT_COMMITTER_EMAIL": "smoke@example.com",
}


def run(args: list[str], cwd: Path, expect: int = 0) -> str:
    print(f"$ {' '.join(args)}", flush=True)
    result = subprocess.run(
        args,
        cwd=cwd,
        env=ENV,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    output = result.stdout + result.stderr
    print(output, flush=True)

    if (result.returncode == 0) != (expect == 0):
        sys.exit(
            f"exit code {result.returncode}, expected {'0' if expect == 0 else 'non-zero'}"
        )

    return output


def ap(*args: str, cwd: Path, expect: int = 0) -> str:
    return run([sys.executable, "-m", "action_platform", *args], cwd, expect)


def git(*args: str, cwd: Path, expect: int = 0) -> str:
    return run(["git", *args], cwd, expect)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    root = Path(tempfile.mkdtemp(prefix="ap-smoke-"))

    ap("--help", cwd=root)

    ap(
        "init",
        "library",
        "python",
        "poetry",
        "--name",
        "demo",
        "--ci",
        "github",
        "--license",
        "mit",
        "--author",
        "Smoke",
        "--no-push",
        "--output",
        str(root),
        cwd=root,
    )
    project = root / "demo"
    assert (project / "platform.toml").is_file(), "init wrote no platform.toml"
    assert "eol=lf" in (project / ".gitattributes").read_text(encoding="utf-8")

    origin = root / "origin.git"
    repo = root / "repo"
    git("init", "-q", "--bare", "-b", "main", str(origin), cwd=root)
    git("init", "-q", "-b", "main", str(repo), cwd=root)
    git("remote", "add", "origin", origin.as_posix(), cwd=repo)
    (repo / "README.md").write_text("smoke\n", encoding="utf-8")
    git("add", "README.md", cwd=repo)
    git("commit", "-q", "-m", "chore: bootstrap", cwd=repo)
    git("push", "-q", "origin", "main", cwd=repo)

    ap("install", "--type", "library", "--language", "python", "--ci", "none", cwd=repo)
    for name in ("pre-commit", "commit-msg", "pre-push"):
        assert (repo / ".git" / "hooks" / name).is_file(), f"no {name} hook"
    git("add", "-A", cwd=repo)
    git("commit", "-q", "-m", "chore(platform): install action-platform", cwd=repo)
    git("push", "-q", "origin", "main", cwd=repo)

    (repo / "direct.txt").write_text("direct\n", encoding="utf-8")
    git("add", "direct.txt", cwd=repo)
    refused = git("commit", "-q", "-m", "feat: commit on main", cwd=repo, expect=1)
    assert "main" in refused, "the commit on main was not refused by the hook"
    git("reset", "-q", "HEAD", "direct.txt", cwd=repo)
    (repo / "direct.txt").unlink()

    ap("branch", "feature", "7", "smoke", "--no-push", cwd=repo)
    branch = git("branch", "--show-current", cwd=repo).strip()
    assert branch == "feature/7-smoke", f"on {branch!r}"

    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    git("add", "a.txt", cwd=repo)
    refused = git("commit", "-q", "-m", "bad message", cwd=repo, expect=1)
    assert "conventional commit" in refused, "the bad commit message was not refused"
    git("commit", "-q", "-m", "feat: add a", cwd=repo)

    ap("gitflow", "audit", cwd=repo)
    preview = ap("pr", "--dry-run", cwd=repo)
    assert "feature/7-smoke" in preview, "pr --dry-run did not name the branch"

    git("push", "-q", "origin", "feature/7-smoke", cwd=repo)

    print("smoke ok")


if __name__ == "__main__":
    main()
