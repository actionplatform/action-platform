import { ExternalLink } from "lucide-react";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import type { AiFixRunRow as AiFixRun, AiFixTranscriptRow as AiFixTranscript } from "@/lib/v1";
import { AiFixTimeline, STATUS } from "./timeline";

const number = new Intl.NumberFormat("en-US");

type Entry = { role?: string; content?: string; tool?: string; arguments?: string; ok?: boolean; at?: number };

export function AiFixTranscriptView({ run, transcript }: { run: AiFixRun; transcript: AiFixTranscript }) {
  const entries = transcript.entries as Entry[];

  return (
    <div className="space-y-4">
      <Panel>
        <PanelHeader
          title={<>{run.kind === "ci_fix_ai" ? "Fix with AI · CI run" : "Fix with AI · Security"}<span className="font-normal text-secondary"> · {STATUS[run.status]}</span></>}
          aside={run.pull_request && (
            <a href={run.pull_request.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-[13px] underline-offset-4 hover:underline">
              PR #{run.pull_request.number}<ExternalLink className="size-3.5" aria-hidden />
            </a>
          )}
        />
        <PanelBody>
          <dl className="grid grid-cols-2 gap-x-6 gap-y-3 text-sm md:grid-cols-4">
            <div><dt className="text-xs text-secondary">Model</dt><dd className="font-mono">{run.provider ? `${run.provider}/${run.model}` : "—"}</dd></div>
            <div><dt className="text-xs text-secondary">Branch</dt><dd className="font-mono">{run.branch ?? "—"}{run.base && <span className="text-secondary"> → {run.base}</span>}</dd></div>
            <div><dt className="text-xs text-secondary">{run.mode === "ci" ? "Mode" : "Sandbox"}</dt><dd>{run.mode === "ci" ? "CI: nothing ran on the platform" : (run.isolation ?? "—")}</dd></div>
            <div><dt className="text-xs text-secondary">Turns · tokens</dt><dd>{run.steps} · {number.format(run.usage.input_tokens + run.usage.output_tokens)}</dd></div>
          </dl>
          <div className="mt-3"><AiFixTimeline run={run} /></div>
          {run.issue && <p className="mt-3 text-sm">Issue <a href={run.issue.url} target="_blank" rel="noreferrer" className="underline underline-offset-4">#{run.issue.number}</a></p>}
          {run.reason && <p className="mt-3 text-sm">{run.reason}</p>}
          {run.summary && <p className="mt-3 whitespace-pre-wrap text-sm">{run.summary}</p>}
        </PanelBody>
      </Panel>
      <Panel>
        <PanelHeader title="Transcript" />
        <PanelBody>
          {entries.length === 0 ? (
            <p className="text-sm text-secondary">Nothing recorded yet.</p>
          ) : (
            <ol className="flex flex-col gap-3">
              {entries.map((e, i) => (
                <li key={i} className="flex flex-col gap-1">
                  <span className="text-xs text-secondary">
                    {e.role === "tool" ? <><span className="font-mono">{e.tool}</span>{e.ok === false && " · refused or failed"}</> : e.role === "assistant" ? `model${e.arguments ? ` · calls ${e.arguments}` : ""}` : "brief"}
                    {typeof e.at === "number" && ` · ${e.at.toFixed(0)}s`}
                  </span>
                  {e.role === "tool" && e.arguments && <code className="font-mono text-xs text-secondary">{e.arguments}</code>}
                  {e.content && <pre className="max-h-64 overflow-auto whitespace-pre-wrap rounded-md border px-3 py-2 font-mono text-xs">{e.content}</pre>}
                </li>
              ))}
            </ol>
          )}
        </PanelBody>
      </Panel>
    </div>
  );
}
