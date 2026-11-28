"""One layout for every email: HTML and plain text rendered from the same content, table-based with inline CSS so mail clients render it alike."""

from __future__ import annotations

from dataclasses import dataclass
from html import escape
from typing import Optional, Sequence, Union
from urllib.parse import urlsplit

BRAND = "Action Platform"
FONT = "Inter,-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
MONO = "'SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace"


@dataclass(frozen=True)
class Strong:
    text: str


Part = Union[str, Strong]
Paragraph = Union[str, Sequence[Part]]


@dataclass(frozen=True)
class Action:
    label: str
    url: str


@dataclass(frozen=True)
class Content:
    title: str
    paragraphs: Sequence[Paragraph]
    preheader: str = ""
    action: Optional[Action] = None
    reason: str = ""
    ignore: str = ""
    instance: str = ""
    greeting: str = ""


def origin(url: str) -> str:
    """`scheme://host` of `url`, or an empty string when it has none."""
    parts = urlsplit(url)

    return f"{parts.scheme}://{parts.netloc}" if parts.scheme and parts.netloc else ""


def _parts(paragraph: Paragraph) -> Sequence[Part]:
    return [paragraph] if isinstance(paragraph, str) else paragraph


def _plain(paragraph: Paragraph) -> str:
    return "".join(p.text if isinstance(p, Strong) else p for p in _parts(paragraph))


def _markup(paragraph: Paragraph) -> str:
    return "".join(
        f'<strong style="color:#0a0a0a;font-weight:600;">{escape(p.text)}</strong>'
        if isinstance(p, Strong)
        else escape(p)
        for p in _parts(paragraph)
    )


def render_text(content: Content) -> str:
    blocks = [content.title]

    if content.greeting:
        blocks.append(content.greeting)

    blocks.extend(_plain(p) for p in content.paragraphs)

    if content.action:
        blocks.append(f"{content.action.label}:\n{content.action.url}")

    footer = [content.reason, content.ignore]
    blocks.extend(line for line in footer if line)

    if content.instance:
        blocks.append(f"{BRAND} · {content.instance}")

    return "\n\n".join(blocks) + "\n"


def render_html(content: Content) -> str:
    title = escape(content.title)
    body = "".join(
        f'<p class="ap-text" style="margin:0 0 16px;font-size:15px;line-height:24px;color:#404040;">{_markup(p)}</p>'
        for p in content.paragraphs
    )

    if content.greeting:
        body = (
            f'<p class="ap-text" style="margin:0 0 16px;font-size:15px;line-height:24px;color:#404040;">{escape(content.greeting)}</p>'
            + body
        )

    if content.action:
        url = escape(content.action.url, quote=True)
        label = escape(content.action.label)
        body += (
            '<table role="presentation" border="0" cellpadding="0" cellspacing="0" style="margin:8px 0 20px;"><tr>'
            '<td class="ap-button" bgcolor="#0a0a0a" style="border-radius:8px;background-color:#0a0a0a;">'
            f'<a href="{url}" class="ap-button-link" style="display:inline-block;padding:11px 22px;font-family:{FONT};'
            f'font-size:14px;font-weight:600;line-height:20px;color:#fafafa;text-decoration:none;border-radius:8px;">{label}</a>'
            "</td></tr></table>"
            '<p class="ap-muted" style="margin:0 0 4px;font-size:13px;line-height:20px;color:#737373;">'
            "Button not working? Paste this link into your browser:</p>"
            f'<p class="ap-muted" style="margin:0 0 8px;font-size:12px;line-height:18px;word-break:break-all;font-family:{MONO};">'
            f'<a href="{url}" class="ap-muted" style="color:#525252;text-decoration:underline;">{escape(content.action.url)}</a></p>'
        )

    footer = "".join(
        f'<p class="ap-muted" style="margin:0 0 8px;font-size:12px;line-height:18px;color:#737373;">{escape(line)}</p>'
        for line in (content.reason, content.ignore)
        if line
    )

    if content.instance:
        instance = escape(content.instance)
        footer += (
            '<p class="ap-muted" style="margin:0;font-size:12px;line-height:18px;color:#737373;">'
            f'{BRAND} · <a href="{escape(content.instance, quote=True)}" class="ap-muted" style="color:#737373;text-decoration:underline;">{instance}</a></p>'
        )

    preheader = (
        '<div style="display:none;max-height:0;overflow:hidden;opacity:0;color:transparent;mso-hide:all;">'
        f"{escape(content.preheader)}{'&#847;&zwnj;&nbsp;' * 40}</div>"
        if content.preheader
        else ""
    )

    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="color-scheme" content="light dark"><meta name="supported-color-schemes" content="light dark">'
        f"<title>{title}</title>"
        "<style>"
        "@media (prefers-color-scheme: dark){"
        ".ap-page{background-color:#0a0a0a !important}"
        ".ap-card{background-color:#141414 !important;border-color:#2a2a2a !important}"
        ".ap-title,.ap-brand{color:#f5f5f5 !important}"
        ".ap-text,.ap-text strong{color:#d4d4d4 !important}"
        ".ap-muted{color:#a3a3a3 !important}"
        ".ap-button{background-color:#f5f5f5 !important}"
        ".ap-button-link{color:#0a0a0a !important}"
        ".ap-rule{border-top-color:#2a2a2a !important}"
        "}"
        "@media (max-width:600px){.ap-card{padding:24px 20px !important}}"
        "</style></head>"
        f'<body class="ap-page" style="margin:0;padding:0;background-color:#f5f5f5;font-family:{FONT};">'
        f"{preheader}"
        '<table role="presentation" class="ap-page" width="100%" border="0" cellpadding="0" cellspacing="0" bgcolor="#f5f5f5" style="background-color:#f5f5f5;">'
        '<tr><td align="center" style="padding:32px 16px;">'
        '<table role="presentation" width="100%" border="0" cellpadding="0" cellspacing="0" style="max-width:560px;">'
        f'<tr><td class="ap-brand" style="padding:0 4px 20px;font-family:{FONT};font-size:16px;font-weight:600;color:#0a0a0a;letter-spacing:-0.2px;">{BRAND}</td></tr>'
        f'<tr><td class="ap-card" bgcolor="#ffffff" style="background-color:#ffffff;border:1px solid #e5e5e5;border-radius:8px;padding:32px;font-family:{FONT};">'
        f'<h1 class="ap-title" style="margin:0 0 16px;font-size:20px;line-height:28px;font-weight:600;color:#0a0a0a;letter-spacing:-0.2px;">{title}</h1>'
        f"{body}"
        "</td></tr>"
        f'<tr><td style="padding:20px 4px 0;font-family:{FONT};">{footer}</td></tr>'
        "</table></td></tr></table></body></html>"
    )


def render(content: Content) -> tuple[str, str]:
    """The plain-text and HTML bodies of `content`."""
    return render_text(content), render_html(content)
