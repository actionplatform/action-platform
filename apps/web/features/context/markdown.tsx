import type { ReactNode } from "react";

const INLINE = /`([^`]+)`|\*\*(\S(?:[^*]*\S)?)\*\*|(?<![A-Za-z0-9])__(\S(?:[^_]*\S)?)__(?![A-Za-z0-9])|\*(\S(?:[^*]*\S)?)\*|(?<![A-Za-z0-9])_(\S(?:[^_]*\S)?)_(?![A-Za-z0-9])|\[([^\]]+)\]\(([^)\s]+)\)/g;
const HEADING = /^(#{1,6})\s+(.*)$/;
const RULE = /^(-{3,}|\*{3,}|_{3,})$/;
const BULLET = /^\s*[-*+]\s+(.*)$/;
const NUMBERED = /^\s*\d+[.)]\s+(.*)$/;
const QUOTE = /^>\s?(.*)$/;
const FENCE = /^```/;

const HEADING_CLASS = ["text-xl", "text-lg", "text-base", "text-sm", "text-sm", "text-sm"];

function safeUrl(raw: string): string | null {
  if (!/^https?:\/\//i.test(raw)) return null;

  try {
    return new URL(raw).href;
  } catch {
    return null;
  }
}

function inline(text: string, key: string): ReactNode[] {
  const out: ReactNode[] = [];
  let last = 0;
  let n = 0;

  for (const m of text.matchAll(INLINE)) {
    const at = m.index ?? 0;
    const id = `${key}-${n++}`;

    if (at > last) out.push(text.slice(last, at));

    if (m[1] !== undefined) {
      out.push(<code key={id} className="rounded bg-surface-hover px-1 font-mono text-[0.9em]">{m[1]}</code>);
    } else if (m[2] !== undefined || m[3] !== undefined) {
      out.push(<strong key={id}>{inline(m[2] ?? m[3], id)}</strong>);
    } else if (m[4] !== undefined || m[5] !== undefined) {
      out.push(<em key={id}>{inline(m[4] ?? m[5], id)}</em>);
    } else {
      const href = safeUrl(m[7]);

      out.push(href
        ? <a key={id} href={href} target="_blank" rel="noopener noreferrer nofollow" className="underline underline-offset-2">{inline(m[6], id)}</a>
        : m[0]);
    }

    last = at + m[0].length;
  }

  if (last < text.length) out.push(text.slice(last));

  return out;
}

function special(line: string): boolean {
  return FENCE.test(line) || HEADING.test(line) || RULE.test(line.trim()) || BULLET.test(line) || NUMBERED.test(line) || QUOTE.test(line);
}

function blocks(source: string): ReactNode[] {
  const lines = source.replace(/\r\n?/g, "\n").split("\n");
  const out: ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];
    const key = `b${i}`;

    if (line.trim() === "") {
      i++;
      continue;
    }

    if (FENCE.test(line)) {
      const code: string[] = [];
      i++;

      while (i < lines.length && !FENCE.test(lines[i])) code.push(lines[i++]);

      i++;
      out.push(<pre key={key} className="overflow-x-auto rounded-md border border-border bg-surface-hover p-3 font-mono text-[13px] leading-5"><code>{code.join("\n")}</code></pre>);
      continue;
    }

    const heading = HEADING.exec(line);

    if (heading) {
      const level = heading[1].length;
      const Tag = `h${level}` as "h1";
      out.push(<Tag key={key} className={`${HEADING_CLASS[level - 1]} mt-2 font-semibold`}>{inline(heading[2], key)}</Tag>);
      i++;
      continue;
    }

    if (RULE.test(line.trim())) {
      out.push(<hr key={key} className="border-border" />);
      i++;
      continue;
    }

    const bullet = BULLET.test(line);
    const numbered = NUMBERED.test(line);

    if (bullet || numbered) {
      const pattern = bullet ? BULLET : NUMBERED;
      const items: ReactNode[] = [];

      while (i < lines.length && pattern.test(lines[i])) {
        items.push(<li key={`${key}-${i}`}>{inline(pattern.exec(lines[i])![1], `${key}-${i}`)}</li>);
        i++;
      }

      out.push(bullet
        ? <ul key={key} className="list-disc pl-5">{items}</ul>
        : <ol key={key} className="list-decimal pl-5">{items}</ol>);
      continue;
    }

    if (QUOTE.test(line)) {
      const quoted: string[] = [];

      while (i < lines.length && QUOTE.test(lines[i])) quoted.push(QUOTE.exec(lines[i++])![1]);

      out.push(<blockquote key={key} className="border-l-2 border-border pl-3 text-secondary">{inline(quoted.join(" "), key)}</blockquote>);
      continue;
    }

    const paragraph: string[] = [];

    while (i < lines.length && lines[i].trim() !== "" && (paragraph.length === 0 || !special(lines[i]))) paragraph.push(lines[i++]);

    out.push(<p key={key}>{inline(paragraph.join(" "), key)}</p>);
  }

  return out;
}

export function Markdown({ source, className }: { source: string; className?: string }) {
  return <div className={`flex flex-col gap-2 break-words text-sm leading-6 ${className ?? ""}`}>{blocks(source)}</div>;
}
