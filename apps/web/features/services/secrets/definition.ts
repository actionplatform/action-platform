import { KeyRound } from "lucide-react";
import { pluralize, type ServiceCounts, type ServiceDefinition } from "../model";

export function secretsSummary(counts: ServiceCounts): string | null {
  if (counts.secrets === undefined) return null;

  if (counts.secrets === 0) return "No secrets yet";

  return `${pluralize(counts.secrets, "secret", "secrets")} · ${pluralize(counts.scopes ?? 0, "scope", "scopes")}`;
}

export const secretsService: ServiceDefinition = {
  id: "secrets",
  name: "Secrets",
  description: "Store and manage secrets across scopes.",
  category: "security",
  icon: KeyRound,
  route: "secrets",
  availability: "available",
  summarize: secretsSummary,
};
