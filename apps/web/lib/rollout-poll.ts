export const FAST_POLL_MS = 4000;
export const WAITING_POLL_MS = 30000;

const WAITING = ["paused", "awaiting_approval"];

export function rolloutPollMs(statuses: string[]): number {
  return statuses.length > 0 && statuses.every((s) => WAITING.includes(s)) ? WAITING_POLL_MS : FAST_POLL_MS;
}
