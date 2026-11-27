/**
 * Sprachpaket (#73, ADR 0046): Laufzeit (Worker, AudioWorklet, ONNX Runtime) und Modelle (Whisper, Silero VAD), alle
 * vom eigenen Server. `tools/voice-build.mjs` schreibt `/voice/runtime.json`, `tools/voice-model.mjs` im Betrieb
 * `/voice/models/model.json`. Die Ablage im Gerät ist Cache Storage: fertige, geprüfte Dateien in `gp-voice` unter
 * ihrer URL (der Service Worker liefert sie von dort, auch offline), angefangene Downloads stückweise in
 * `gp-voice-parts`, damit sie über HTTP-Range fortgesetzt werden können. Keine Aufnahmen, nur Programmdateien.
 */

export const VOICE_CACHE = 'gp-voice';
export const VOICE_PARTS_CACHE = 'gp-voice-parts';
/** Unter diesem Schlüssel steht in `gp-voice` das vollständig geladene Paket. */
export const INSTALLED_KEY = '/voice/installed.json';
export const RUNTIME_URL = '/voice/runtime.json';
export const MODEL_PATH = '/voice/models/';
export const MODEL_URL = MODEL_PATH + 'model.json';
/** Größe der gespeicherten Stücke eines Downloads; so viel geht bei einem Abbruch höchstens verloren. */
export const PART_BYTES = 4 * 1024 * 1024;
const SHA_HEADER = 'X-Gp-Sha256';

export interface VoiceFile {
  readonly url: string;
  readonly size: number;
  readonly sha256: string;
}

export interface VoicePackage {
  readonly version: string;
  readonly worker: string;
  readonly worklet: string;
  readonly ortMjs: string;
  readonly ortWasm: string;
  readonly modelPath: string;
  readonly whisper: string;
  readonly whisperDtype: string;
  readonly vad: string;
  readonly files: readonly VoiceFile[];
}

interface RuntimeJson {
  readonly version: string;
  readonly worker: string;
  readonly worklet: string;
  readonly ortMjs: string;
  readonly ortWasm: string;
  readonly files: readonly VoiceFile[];
}

interface ModelJson {
  readonly version: string;
  readonly whisper: string;
  readonly whisperDtype: string;
  readonly vad: string;
  readonly files: readonly {
    readonly path: string;
    readonly size: number;
    readonly sha256: string;
  }[];
}

export function packageSize(pkg: VoicePackage): number {
  return pkg.files.reduce((sum, file) => sum + file.size, 0);
}

/** Fügt Laufzeit und Modell zu einem Paket zusammen. */
export function combinePackage(runtime: RuntimeJson, model: ModelJson): VoicePackage {
  return {
    version: `${runtime.version}-${model.version}`,
    worker: runtime.worker,
    worklet: runtime.worklet,
    ortMjs: runtime.ortMjs,
    ortWasm: runtime.ortWasm,
    modelPath: MODEL_PATH,
    whisper: model.whisper,
    whisperDtype: model.whisperDtype,
    vad: model.vad,
    files: [
      ...runtime.files,
      ...model.files.map((file) => ({
        url: MODEL_PATH + file.path,
        size: file.size,
        sha256: file.sha256,
      })),
    ],
  };
}

/** Fehler, deren Ursache die Oberfläche benennt. */
export class VoicePackageError extends Error {
  constructor(readonly reason: 'unavailable' | 'network' | 'checksum' | 'storage') {
    super(reason);
  }
}

/** Fortschritt in Bytes über alle Dateien. */
export interface VoiceProgress {
  readonly loaded: number;
  readonly total: number;
}

/**
 * Ablage und Download des Pakets. `fetchFn` und `caches` sind austauschbar (Tests); im Browser die globalen.
 */
export class VoicePackageStore {
  constructor(
    private readonly storage: CacheStorage,
    private readonly fetchFn: typeof fetch,
  ) {}

  /** Paket des Servers; `null`, wenn der Server kein Modell bereitstellt (404). */
  async remote(): Promise<VoicePackage | null> {
    const [runtime, model] = await Promise.all([
      this.json<RuntimeJson>(RUNTIME_URL),
      this.json<ModelJson>(MODEL_URL),
    ]);
    return runtime && model ? combinePackage(runtime, model) : null;
  }

  /**
   * Das vollständig geladene Paket dieses Geräts, wenn alle Dateien noch da sind und zu ihm gehören. Ein abgebrochenes
   * Update hat Modelldateien unter derselben URL schon durch die neue Fassung ersetzt; ein solches Gemisch gilt nicht
   * als installiert.
   */
  async installed(): Promise<VoicePackage | null> {
    const cache = await this.storage.open(VOICE_CACHE);
    const response = await cache.match(INSTALLED_KEY);
    if (!response) return null;
    const pkg = (await response.json()) as VoicePackage;
    for (const file of pkg.files) {
      if (!(await this.isComplete(cache, file))) return null;
    }
    return pkg;
  }

  /** Schon vorhandene Bytes eines Pakets (fertige Dateien und gespeicherte Stücke). */
  async stored(pkg: VoicePackage): Promise<number> {
    const done = await this.storage.open(VOICE_CACHE);
    const parts = await this.storage.open(VOICE_PARTS_CACHE);
    let bytes = 0;
    for (const file of pkg.files) {
      if (await this.isComplete(done, file)) bytes += file.size;
      else bytes += (await this.partsOf(parts, file)).bytes;
    }
    return bytes;
  }

  /**
   * Lädt alle fehlenden Dateien. Abbrechen über `signal` behält die fertigen Stücke; der nächste Aufruf setzt dort
   * fort. Erst wenn alles geladen und geprüft ist, gilt das Paket als installiert; ältere Dateien werden dann
   * gelöscht.
   */
  async download(
    pkg: VoicePackage,
    signal: AbortSignal,
    onProgress: (progress: VoiceProgress) => void,
  ): Promise<void> {
    const total = packageSize(pkg);
    const done = await this.storage.open(VOICE_CACHE);
    const parts = await this.storage.open(VOICE_PARTS_CACHE);
    let base = await this.stored(pkg);
    onProgress({ loaded: base, total });
    for (const file of pkg.files) {
      if (await this.isComplete(done, file)) continue;
      const existing = (await this.partsOf(parts, file)).bytes;
      base -= existing;
      await this.downloadFile(file, done, parts, signal, (bytes) =>
        onProgress({ loaded: base + bytes, total }),
      );
      base += file.size;
    }
    const keep = new Set([INSTALLED_KEY, ...pkg.files.map((file) => file.url)]);
    for (const request of await done.keys()) {
      if (!keep.has(new URL(request.url).pathname)) await done.delete(request);
    }
    await done.put(
      INSTALLED_KEY,
      new Response(JSON.stringify(pkg), { headers: { 'Content-Type': 'application/json' } }),
    );
    await this.storage.delete(VOICE_PARTS_CACHE);
  }

  /** Löscht das Paket und angefangene Downloads. */
  async remove(): Promise<void> {
    await this.storage.delete(VOICE_CACHE);
    await this.storage.delete(VOICE_PARTS_CACHE);
  }

  private async downloadFile(
    file: VoiceFile,
    done: Cache,
    parts: Cache,
    signal: AbortSignal,
    onBytes: (bytes: number) => void,
  ): Promise<void> {
    let { count, bytes } = await this.partsOf(parts, file);
    if (bytes >= file.size) {
      await this.assemble(file, done, parts, count);
      return;
    }
    let response: Response;
    try {
      // Mit Prüfsumme in der Anfrage: an der Ablage (Service Worker) vorbei, auch wenn eine ältere Fassung dort liegt
      response = await this.fetchFn(`${file.url}?sha=${file.sha256}`, {
        headers: bytes > 0 ? { Range: `bytes=${bytes}-` } : {},
        cache: 'no-store',
        credentials: 'same-origin',
        signal,
      });
    } catch (error) {
      if (signal.aborted) throw error;
      throw new VoicePackageError('network');
    }
    if (response.status === 404) throw new VoicePackageError('unavailable');
    if (!response.ok || !response.body) throw new VoicePackageError('network');
    if (bytes > 0 && response.status !== 206) {
      // Server ohne Range: von vorn
      await this.clearParts(parts, file, count);
      count = 0;
      bytes = 0;
    }
    const contentType = response.headers.get('Content-Type') ?? 'application/octet-stream';
    if (count === 0) await parts.put(this.typeKey(file), new Response(contentType));
    const reader = response.body.getReader();
    let pending: Uint8Array[] = [];
    let pendingBytes = 0;
    const flush = async () => {
      if (!pendingBytes) return;
      const part = new Uint8Array(pendingBytes);
      let at = 0;
      for (const chunk of pending) {
        part.set(chunk, at);
        at += chunk.length;
      }
      await parts.put(
        this.partKey(file, count),
        new Response(part, { headers: { 'Content-Length': String(part.length) } }),
      );
      count++;
      bytes += pendingBytes;
      pending = [];
      pendingBytes = 0;
    };
    try {
      for (;;) {
        const { done: finished, value } = await reader.read();
        if (finished) break;
        pending.push(value);
        pendingBytes += value.length;
        onBytes(bytes + pendingBytes);
        if (pendingBytes >= PART_BYTES) await flush();
      }
    } catch (error) {
      // Abgebrochen oder Verbindung weg: das angefangene Stück zählt nicht, die fertigen bleiben
      if (signal.aborted) throw error;
      throw new VoicePackageError('network');
    }
    await flush();
    await this.assemble(file, done, parts, count);
  }

  /** Setzt die Stücke zusammen, prüft die Prüfsumme und legt die Datei unter ihrer URL ab. */
  private async assemble(file: VoiceFile, done: Cache, parts: Cache, count: number): Promise<void> {
    // Ganz in den Speicher: die Prüfsumme braucht ohnehin alle Bytes (Web Crypto rechnet nicht schrittweise)
    const buffers: Uint8Array[] = [];
    for (let i = 0; i < count; i++) {
      const part = await parts.match(this.partKey(file, i));
      if (!part) throw new VoicePackageError('storage');
      buffers.push(new Uint8Array(await part.arrayBuffer()));
    }
    const contentType =
      (await (await parts.match(this.typeKey(file)))?.text()) ?? 'application/octet-stream';
    const content = new Uint8Array(buffers.reduce((sum, buffer) => sum + buffer.length, 0));
    let offset = 0;
    for (const buffer of buffers) {
      content.set(buffer, offset);
      offset += buffer.length;
    }
    const actual = await sha256Hex(content);
    if (actual !== file.sha256 || content.length !== file.size) {
      await this.clearParts(parts, file, count);
      throw new VoicePackageError('checksum');
    }
    try {
      await done.put(
        file.url,
        new Response(content, {
          headers: {
            'Content-Type': contentType,
            'Content-Length': String(content.length),
            [SHA_HEADER]: file.sha256,
          },
        }),
      );
    } catch {
      throw new VoicePackageError('storage');
    }
    await this.clearParts(parts, file, count);
  }

  private async isComplete(done: Cache, file: VoiceFile): Promise<boolean> {
    const response = await done.match(file.url);
    return response?.headers.get(SHA_HEADER) === file.sha256;
  }

  private async partsOf(parts: Cache, file: VoiceFile): Promise<{ count: number; bytes: number }> {
    let count = 0;
    let bytes = 0;
    for (;;) {
      const part = await parts.match(this.partKey(file, count));
      if (!part) break;
      bytes += Number(part.headers.get('Content-Length') ?? (await part.arrayBuffer()).byteLength);
      count++;
    }
    return { count, bytes };
  }

  private async clearParts(parts: Cache, file: VoiceFile, count: number): Promise<void> {
    for (let i = 0; i < count; i++) await parts.delete(this.partKey(file, i));
    await parts.delete(this.typeKey(file));
  }

  /** Stücke sind an die Prüfsumme gebunden: eine neue Fassung derselben Datei beginnt von vorn. */
  private partKey(file: VoiceFile, index: number): string {
    return `${file.url}?sha=${file.sha256}&part=${index}`;
  }

  private typeKey(file: VoiceFile): string {
    return `${file.url}?sha=${file.sha256}&type`;
  }

  private async json<T>(url: string): Promise<T | null> {
    let response: Response;
    try {
      response = await this.fetchFn(url, { cache: 'no-cache', credentials: 'same-origin' });
    } catch {
      throw new VoicePackageError('network');
    }
    if (response.status === 404) return null;
    if (!response.ok) throw new VoicePackageError('network');
    return (await response.json()) as T;
  }
}

async function sha256Hex(data: Uint8Array<ArrayBuffer>): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', data);
  return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, '0')).join('');
}
