import { InjectionToken } from '@angular/core';

/**
 * Ereignisstrom eines Agentenlaufs (#98, #101, docs/02 §3.7.1) über `fetch` statt `EventSource`: so gehen Cookies und
 * `Last-Event-ID` wie bei allen Aufrufen mit, und ein Abbruch ist ein `AbortSignal`. Der Strom ist `text/event-stream`
 * aus `SseEmitter` (`id:`, `event:`, `data:`, Kommentare als Herzschlag).
 */
export interface RunStreamEvent {
  /** Fortlaufende ID je Lauf; `null` ohne `id:`-Zeile. */
  readonly id: number | null;
  readonly type: string;
  readonly data: Readonly<Record<string, unknown>>;
}

/** Austauschbares `fetch` (Tests spielen Ströme vor). */
export const COACH_FETCH = new InjectionToken<typeof fetch>('COACH_FETCH', {
  providedIn: 'root',
  factory: () => (input, init) => globalThis.fetch(input, init),
});

/** Antwort des Servers ohne Strom, z. B. 404 für einen gelöschten oder fremden Lauf. */
export class RunStreamError extends Error {
  constructor(readonly status: number) {
    super(`run stream ${status}`);
  }
}

/** Zerlegt Teilstücke eines `text/event-stream` in Ereignisse; Zeilen dürfen über Teilstücke hinweg reichen. */
export class SseParser {
  private rest = '';
  private id: number | null = null;
  private type = '';
  private data: string[] = [];

  feed(chunk: string): RunStreamEvent[] {
    const events: RunStreamEvent[] = [];
    const lines = (this.rest + chunk).split(/\r\n|\r|\n/);
    this.rest = lines.pop() ?? '';
    for (const line of lines) {
      if (line === '') {
        const event = this.dispatch();
        if (event) events.push(event);
        continue;
      }
      if (line.startsWith(':')) continue;
      const colon = line.indexOf(':');
      const field = colon < 0 ? line : line.slice(0, colon);
      let value = colon < 0 ? '' : line.slice(colon + 1);
      if (value.startsWith(' ')) value = value.slice(1);
      if (field === 'id') {
        const parsed = Number.parseInt(value, 10);
        this.id = Number.isFinite(parsed) ? parsed : null;
      } else if (field === 'event') this.type = value;
      else if (field === 'data') this.data.push(value);
    }
    return events;
  }

  private dispatch(): RunStreamEvent | null {
    const type = this.type || 'message';
    const raw = this.data.join('\n');
    const id = this.id;
    this.type = '';
    this.data = [];
    if (!raw && type === 'message') return null;
    return { id, type, data: parseData(raw) };
  }
}

function parseData(raw: string): Record<string, unknown> {
  if (!raw) return {};
  try {
    const value: unknown = JSON.parse(raw);
    return value && typeof value === 'object' ? (value as Record<string, unknown>) : {};
  } catch {
    return {};
  }
}

/**
 * Liest den Strom eines Laufs, bis der Server ihn schließt oder `signal` abbricht. Ohne Strom (z. B. 404) wirft er
 * {@link RunStreamError}; Netzfehler kommen als Fehler von `fetch` bzw. vom Leser.
 */
export async function* readRunEvents(
  fetchFn: typeof fetch,
  runId: string,
  lastEventId: number | null,
  signal: AbortSignal,
): AsyncGenerator<RunStreamEvent> {
  const headers: Record<string, string> = { Accept: 'text/event-stream' };
  if (lastEventId !== null) headers['Last-Event-ID'] = String(lastEventId);
  const response = await fetchFn(`/api/ai/runs/${encodeURIComponent(runId)}/events`, {
    headers,
    credentials: 'same-origin',
    cache: 'no-store',
    signal,
  });
  if (!response.ok || !response.body) throw new RunStreamError(response.status);
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  const parser = new SseParser();
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) return;
      yield* parser.feed(value);
    }
  } finally {
    // Auch bei vorzeitigem Ende (Abbruch, Fehler) die Verbindung schließen
    await reader.cancel().catch(() => undefined);
  }
}
