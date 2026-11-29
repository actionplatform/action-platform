"""Known vulnerabilities in a repository's dependencies.

- `lockfiles`: the files that pin dependencies and their parsers (`LOCKFILES`)
- `packages`: `Package` named for OSV.dev, version order, dependency paths
- `osv`: `OsvClient` (querybatch, vulns/{id})
- `advisory`: severity, CVSS score and fixed versions of one record for one package
- `scanner`: `Scanner.inventory(ref)` read from the host without a clone, `findings`
- `toolchain`: the runtimes and package managers CI installs (`detect`, `Toolchain`)
- `remedy`: `bumps` from open findings, `Remedy(root).apply` edits manifests and relocks in a working copy
"""

from action_platform.core.vulnerabilities.advisory import LEVELS, Advisory, advisory
from action_platform.core.vulnerabilities.osv import Hit, OsvClient
from action_platform.core.vulnerabilities.packages import Package
from action_platform.core.vulnerabilities.scanner import (
    Finding,
    Inventory,
    Scanner,
    findings,
)

__all__ = [
    "LEVELS",
    "Advisory",
    "Finding",
    "Hit",
    "Inventory",
    "OsvClient",
    "Package",
    "Scanner",
    "advisory",
    "findings",
]
