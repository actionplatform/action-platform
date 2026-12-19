import type { ServiceDefinition } from "./model";
import { secretsService } from "./secrets/definition";

export const SERVICES: readonly ServiceDefinition[] = [secretsService];

export function serviceById(id: string, services: readonly ServiceDefinition[] = SERVICES): ServiceDefinition | undefined {
  return services.find((s) => s.id === id);
}
