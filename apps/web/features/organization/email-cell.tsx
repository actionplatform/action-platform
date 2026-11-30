import { Cell } from "@/components/ui/data-table";

export function EmailCell({ email }: { email: string | null }) {
  return email ? <Cell muted title={email}>{email}</Cell> : <Cell muted>Hidden</Cell>;
}
