"""pom.xml: the dependencies it declares with a version it can resolve. Maven has no lockfile, so this is every direct dependency whose version is literal, a property of the pom or set in its dependencyManagement; transitive dependencies, parent POMs, BOM imports and version ranges are not resolved."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from action_platform.core.vulnerabilities.packages import MAVEN, Package, package

_PROPERTY = re.compile(r"\$\{([^}]+)\}")


def _strip(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child(node: ET.Element, name: str) -> ET.Element | None:
    return next((c for c in node if _strip(c.tag) == name), None)


def _text(node: ET.Element, name: str) -> str:
    found = _child(node, name)

    return (found.text or "").strip() if found is not None else ""


def _properties(root: ET.Element) -> dict[str, str]:
    props: dict[str, str] = {}
    parent = _child(root, "parent")

    for source, prefix in ((root, "project"), (parent, "project.parent")):
        if source is None:
            continue

        for key in ("groupId", "version"):
            if value := _text(source, key):
                props[f"{prefix}.{key}"] = value

    if parent is not None:
        props.setdefault("project.groupId", _text(parent, "groupId"))
        props.setdefault("project.version", _text(parent, "version"))

    section = _child(root, "properties")

    if section is not None:
        props |= {_strip(p.tag): (p.text or "").strip() for p in section}

    return props


def _resolve(value: str, props: dict[str, str]) -> str:
    for _ in range(5):
        new = _PROPERTY.sub(lambda m: props.get(m.group(1), m.group(0)), value)

        if new == value:
            break

        value = new

    return value


def _dependencies(node: ET.Element | None) -> list[ET.Element]:
    section = _child(node, "dependencies") if node is not None else None

    return (
        [d for d in section if _strip(d.tag) == "dependency"]
        if section is not None
        else []
    )


def pom_xml(path: str, text: str, companion: str | None = None) -> list[Package]:
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise ValueError("a pom with a DTD is not read")

    try:
        root = ET.fromstring(text)
    except ET.ParseError as error:
        raise ValueError(str(error)) from error

    props = _properties(root)
    managed: dict[tuple[str, str], str] = {}

    for dep in _dependencies(_child(root, "dependencyManagement")):
        group = _resolve(_text(dep, "groupId"), props)
        artifact = _resolve(_text(dep, "artifactId"), props)
        managed[(group, artifact)] = _resolve(_text(dep, "version"), props)

    out: dict[tuple[str, str], Package] = {}

    for dep in _dependencies(root):
        group = _resolve(_text(dep, "groupId"), props)
        artifact = _resolve(_text(dep, "artifactId"), props)
        version = _resolve(_text(dep, "version"), props) or managed.get(
            (group, artifact), ""
        )

        if (
            not group
            or not artifact
            or not version
            or version[0] in "[("
            or "${" in version
            or "${" in group + artifact
        ):
            continue

        out[(group, artifact)] = package(
            MAVEN,
            f"{group}:{artifact}",
            version,
            path,
            True,
            dev=_text(dep, "scope") == "test",
        )

    return list(out.values())
