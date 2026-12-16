import type { SourceLike } from "./use-live-stream";

export class FakeSource implements SourceLike {
  static all: FakeSource[] = [];
  closed = false;
  onopen: SourceLike["onopen"] = null;
  onerror: SourceLike["onerror"] = null;
  listeners: Record<string, ((event: MessageEvent<string>) => void)[]> = {};

  constructor(public url: string) {
    FakeSource.all.push(this);
  }

  static get last(): FakeSource {
    return FakeSource.all[FakeSource.all.length - 1];
  }

  addEventListener(type: string, listener: (event: MessageEvent<string>) => void) {
    (this.listeners[type] ??= []).push(listener);
  }

  close() {
    this.closed = true;
  }

  open() {
    this.onopen?.(new Event("open"));
  }

  fail() {
    this.onerror?.(new Event("error"));
  }

  emit(name: string, data: unknown, id = "") {
    for (const l of this.listeners[name] ?? []) l({ data: JSON.stringify(data), lastEventId: id } as MessageEvent<string>);
  }
}
