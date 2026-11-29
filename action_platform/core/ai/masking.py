"""What leaves the platform for a model: known secret shapes masked, files that hold secrets by name never sent."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from pathlib import PurePosixPath

from action_platform.abc.ai import AIInput
from action_platform.core.security.redact import MASK, redact

SECRET_NAMES = re.compile(
    r"(?ix)^(?:"
    r"\.env(?:\..+)?|.+\.env|\.envrc|\.npmrc|\.pypirc|\.netrc|\.git-credentials"
    r"|credentials(?:\.json)?|secrets?\.(?:ya?ml|json|toml)|.*\.tfvars(?:\.json)?"
    r"|id_(?:rsa|dsa|ecdsa|ed25519)|.+\.(?:pem|key|p12|pfx|jks|keystore|kdbx)"
    r")$"
)
EXAMPLES = re.compile(r"(?i)\.(?:example|sample|template|dist)$")
ASSIGNED = re.compile(
    r"(?im)^(\s*(?:export\s+)?[A-Z0-9_]*(?:SECRET|TOKEN|PASSWORD|PASSWD|API_KEY|PRIVATE_KEY|ACCESS_KEY)[A-Z0-9_]*\s*[:=]\s*)(['\"]?)([^\s'\"$#{}]{8,})\2"
)


@dataclass(frozen=True)
class Masked:
    inputs: list[AIInput]
    skipped: list[str]


class SecretMasker:
    """One masker for every AI path and every brief: `redact` for text, `secret_file` for names, `mask` for a request's inputs."""

    def redact(self, text: str) -> str:
        return ASSIGNED.sub(
            lambda m: m.group(1) + m.group(2) + MASK + m.group(2), redact(text)
        )

    def secret_file(self, path: str) -> bool:
        name = PurePosixPath(path).name

        return bool(SECRET_NAMES.match(name)) and not EXAMPLES.search(name)

    def mask(self, inputs: list[AIInput]) -> Masked:
        kept: list[AIInput] = []
        skipped: list[str] = []

        for item in inputs:
            if item.kind == "file" and self.secret_file(item.name):
                skipped.append(item.name)
                continue

            kept.append(replace(item, content=self.redact(item.content)))

        return Masked(kept, skipped)


__all__ = ["MASK", "Masked", "SecretMasker", "redact"]
