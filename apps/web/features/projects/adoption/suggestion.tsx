import { Badge } from "@/components/ui/badge";

export type Suggested = { value: string; why: string; confidence: number; evidence: string[] };
export type Proposal = {
  summary: string;
  type: Suggested | null;
  language: Suggested | null;
  ci: Suggested | null;
  deploy_targets: { kind: string; why: string; confidence: number; evidence: string[] }[];
  build: { step: string; command: string; why: string; evidence: string[] }[];
  ci_jobs: { file: string; job: string; platform_check: string; keep: boolean; why: string; evidence: string[] }[];
};
export type Rationale = Partial<Record<"type" | "language" | "ci", Suggested>>;

export function proposalOf(value: Record<string, unknown>): Proposal {
  const v = value as Partial<Proposal>;
  return { summary: v.summary ?? "", type: v.type ?? null, language: v.language ?? null, ci: v.ci ?? null, deploy_targets: v.deploy_targets ?? [], build: v.build ?? [], ci_jobs: v.ci_jobs ?? [] };
}

export function settingOf(p: Proposal): { patch: Partial<Record<"type" | "language" | "ci", string>>; rationale: Rationale } {
  const patch: Partial<Record<"type" | "language" | "ci", string>> = {};
  const rationale: Rationale = {};
  for (const key of ["type", "language", "ci"] as const) {
    const s = p[key];
    if (s?.value) {
      patch[key] = s.value;
      rationale[key] = s;
    }
  }
  return { patch, rationale };
}

export function percent(confidence: number): string {
  return `${Math.round(Math.min(Math.max(confidence, 0), 1) * 100)}%`;
}

export function Why({ s }: { s?: Suggested }) {
  if (!s) return null;
  return <p className="mt-1 text-[12px] text-secondary">AI, {percent(s.confidence)}: {s.why} <span className="font-mono">({s.evidence.join(", ")})</span></p>;
}

export function ProposalView({ proposal }: { proposal: Proposal }) {
  return (
    <div className="space-y-3 rounded-md border border-border px-3 py-2 text-[13px]">
      {proposal.summary && <p>{proposal.summary}</p>}
      {proposal.ci_jobs.length > 0 && (
        <div>
          <p className="text-[12px] text-secondary">Existing CI jobs</p>
          <ul className="mt-1 space-y-1">
            {proposal.ci_jobs.map((j) => (
              <li key={`${j.file}:${j.job}`} className="flex flex-wrap items-baseline gap-2">
                <span className="font-mono">{j.file} · {j.job}</span>
                <Badge tone={j.platform_check === "none" ? "neutral" : "ok"}>{j.platform_check === "none" ? "no platform check" : `covered by ${j.platform_check}`}</Badge>
                {j.keep && <Badge>stays as is</Badge>}
                <span className="text-secondary">{j.why}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {(proposal.deploy_targets.length > 0 || proposal.build.length > 0) && (
        <div>
          <p className="text-[12px] text-secondary">Deploy targets and build commands it found. The install does not add them; set them later in the app&apos;s configuration.</p>
          <ul className="mt-1 space-y-1">
            {proposal.deploy_targets.map((t) => <li key={`d-${t.kind}`}><span className="font-mono">{t.kind}</span> <span className="text-secondary">({percent(t.confidence)}) {t.why}</span></li>)}
            {proposal.build.map((b) => <li key={`b-${b.step}-${b.command}`}><span className="text-secondary">{b.step}:</span> <span className="font-mono">{b.command}</span></li>)}
          </ul>
        </div>
      )}
    </div>
  );
}
