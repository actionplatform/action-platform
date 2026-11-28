import { Panel, PanelHeader } from "@/components/ui/panel";
import { Table, TBody, Td, Th } from "@/components/ui/table";
import { relativeTime } from "@/lib/time";
import { cn } from "@/lib/utils";
import { sourcesLabel } from "./format";
import type { AppSecurity } from "./types";

const COLUMNS = [{ width: 26 }, { width: 9 }, { width: 9 }, { width: 9 }, { width: 9 }, { width: 18 }, { width: 20 }];

function Count({ n, strong }: { n: number; strong: string }) {
  return <Td numeric className={cn("font-mono", n > 0 ? cn("font-semibold", strong) : "text-muted-foreground/60")}>{n}</Td>;
}

export function ByAppTable({ apps }: { apps: AppSecurity[] }) {
  return (
    <Panel>
      <PanelHeader title="By app" aside={<span className="text-[13px] text-secondary">{apps.length} {apps.length === 1 ? "app" : "apps"}</span>} />
      <div className="overflow-x-auto">
        <Table columns={COLUMNS} className="min-w-[720px]" aria-label="Vulnerabilities by app">
          <thead>
            <tr>
              <Th scope="col">App</Th>
              <Th scope="col" numeric>Critical</Th>
              <Th scope="col" numeric>High</Th>
              <Th scope="col" numeric>Medium</Th>
              <Th scope="col" numeric>Low</Th>
              <Th scope="col">Production</Th>
              <Th scope="col">Sources</Th>
            </tr>
          </thead>
          <TBody>
            {apps.map((a) => (
              <tr key={a.app_id} className="h-12">
                <Td>
                  <span className="block truncate font-medium">{a.name}</span>
                  {a.error ? (
                    <span title={a.error} className="block truncate text-xs text-muted-foreground">Scan problem: {a.error}</span>
                  ) : a.scanned_at ? (
                    <span suppressHydrationWarning className="block truncate text-xs text-muted-foreground">Scanned {relativeTime(a.scanned_at)}</span>
                  ) : null}
                </Td>
                <Count n={a.critical} strong="text-foreground" />
                <Count n={a.high} strong="text-foreground/85" />
                <Count n={a.medium} strong="text-foreground/70" />
                <Count n={a.low} strong="text-foreground/55" />
                <Td className="font-mono text-xs">{a.production ? `${a.production.scope} v${(a.production.version ?? "").replace(/^v/, "")}` : <span className="text-muted-foreground">not deployed</span>}</Td>
                <Td className="text-[13px] text-secondary">{sourcesLabel(a.sources)}</Td>
              </tr>
            ))}
          </TBody>
        </Table>
      </div>
    </Panel>
  );
}
