"use client";

import { Activity, Download, LogOut, MailPlus, MailX, ShieldCheck, Trash2, UserCheck, UserCog, UserMinus, UserPlus } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Cell, DataTable, Inline } from "@/components/ui/data-table";
import type { Paged } from "@/lib/page";
import { relativeTime } from "@/lib/time";
import type { AuditEventRow } from "@/lib/v1";
import { auditDetail, auditSentence, auditStatus } from "./audit-text";

const ICON: Record<string, typeof Activity> = {
  "invitation.created": MailPlus,
  "invitation.accepted": UserCheck,
  "invitation.cancelled": MailX,
  "organization.imported": Download,
  "member.removed": UserMinus,
  "member.left": LogOut,
  "team.updated": UserCog,
  "team.deleted": Trash2,
  "team.member_added": UserPlus,
  "team.member_removed": UserMinus,
  "team.member_role_changed": UserCog,
  "protection.default_changed": ShieldCheck,
};

export function AuditTable({ page }: { page: Paged<AuditEventRow> }) {
  return (
    <DataTable
      title="Organization changes"
      rows={page.items}
      paging={page}
      pageKey="audit"
      rowKey={(e) => e.id}
      noun={["change", "changes"]}
      empty={{ icon: Activity, title: "No changes yet", text: "Invitations, imports, members leaving or removed, team changes and the default branch protection land here." }}
      columns={[
        {
          key: "event",
          label: "Change",
          width: 44,
          render: (e) => {
            const Icon = ICON[e.kind] ?? Activity;
            const sentence = auditSentence(e);
            return (
              <Inline>
                <Icon className="size-4 shrink-0 text-secondary" strokeWidth={1.75} aria-hidden />
                <span className="min-w-0 truncate font-medium" title={sentence}>{sentence}</span>
              </Inline>
            );
          },
        },
        { key: "detail", label: "Detail", width: 28, hideBelow: "md", render: (e) => <Cell muted>{auditDetail(e)}</Cell> },
        {
          key: "status",
          label: "Status",
          width: 14,
          render: (e) => {
            const status = auditStatus(e);
            return status ? <Badge tone={status.tone}>{status.label}</Badge> : null;
          },
        },
        { key: "when", label: "When", width: 14, numeric: true, render: (e) => <Cell muted>{relativeTime(e.at)}</Cell> },
      ]}
    />
  );
}
