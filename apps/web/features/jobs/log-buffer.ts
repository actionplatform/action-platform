export type LogLine = { seq: number; line: string };

export const MAX_LINES = 2000;
const SLACK = 500;

export class LogBuffer {
  lines: LogLine[] = [];
  dropped = 0;

  append(incoming: LogLine[]): void {
    for (const line of incoming) this.lines.push(line);
    if (this.lines.length <= MAX_LINES + SLACK) return;
    const extra = this.lines.length - MAX_LINES;
    this.lines.splice(0, extra);
    this.dropped += extra;
  }

  reset(): void {
    this.lines = [];
    this.dropped = 0;
  }

  get total(): number {
    return this.dropped + this.lines.length;
  }
}
