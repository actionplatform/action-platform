"use client";

import { ListFooter } from "@/components/ui/list-footer";
import { usePaged } from "@/lib/use-paged";

export type Entry = { role?: string; content?: string; tool?: string; arguments?: string; ok?: boolean; at?: number };

export function TranscriptEntries({ entries }: { entries: Entry[] }) {
  const page = usePaged(entries, "transcript");

  return (
    <>
      <ol className="flex flex-col gap-3">
        {page.items.map((e, i) => (
          <li key={`${page.page}-${i}`} className="flex flex-col gap-1">
            <span className="text-xs text-secondary">
              {e.role === "tool" ? <><span className="font-mono">{e.tool}</span>{e.ok === false && " · refused or failed"}</> : e.role === "assistant" ? `model${e.arguments ? ` · calls ${e.arguments}` : ""}` : "brief"}
              {typeof e.at === "number" && ` · ${e.at.toFixed(0)}s`}
            </span>
            {e.role === "tool" && e.arguments && <code className="font-mono text-xs text-secondary">{e.arguments}</code>}
            {e.content && <pre className="max-h-64 overflow-auto whitespace-pre-wrap rounded-md border px-3 py-2 font-mono text-xs">{e.content}</pre>}
          </li>
        ))}
      </ol>
      <ListFooter paging={page} shown={page.items.length} noun={["entry", "entries"]} pageKey="transcript" />
    </>
  );
}
