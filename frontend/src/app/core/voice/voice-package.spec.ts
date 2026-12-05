import {
  INSTALLED_KEY,
  PART_BYTES,
  VOICE_CACHE,
  VOICE_PARTS_CACHE,
  VoicePackage,
  VoicePackageError,
  VoicePackageStore,
  VoiceProgress,
  combinePackage,
  packageSize,
} from './voice-package';

const ORIGIN = 'http://localhost';

/** Cache Storage im Speicher; Schlüssel ohne Herkunft wie bei `cache.put('/pfad', …)`. */
class FakeCaches {
  readonly stores = new Map<string, Map<string, Response>>();

  async open(name: string): Promise<Cache> {
    if (!this.stores.has(name)) this.stores.set(name, new Map());
    const store = this.stores.get(name)!;
    const key = (request: RequestInfo | URL) => {
      const url = new URL(
        typeof request === 'string' ? request : 'url' in request ? request.url : request.href,
        ORIGIN,
      );
      return url.pathname + url.search;
    };
    return {
      put: async (request: RequestInfo, response: Response) =>
        void store.set(key(request), response.clone()),
      match: async (request: RequestInfo) => store.get(key(request))?.clone(),
      delete: async (request: RequestInfo) => store.delete(key(request)),
      keys: async () => [...store.keys()].map((path) => new Request(ORIGIN + path)),
    } as unknown as Cache;
  }

  async delete(name: string): Promise<boolean> {
    return this.stores.delete(name);
  }
}

async function sha(text: Uint8Array | string): Promise<string> {
  const data = typeof text === 'string' ? new TextEncoder().encode(text) : text;
  const digest = await crypto.subtle.digest('SHA-256', data as BufferSource);
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

/** Ein großes Modell (über zwei Stücke) und eine kleine Datei. */
const BIG = new Uint8Array(PART_BYTES * 2 + 1000).map((_, i) => i % 251);
const SMALL = 'worker code';

async function serverPackage(): Promise<{ runtime: object; model: object; pkg: VoicePackage }> {
  const runtime = {
    version: 'r1',
    worker: '/voice/runtime/w.js',
    worklet: '/voice/runtime/l.js',
    ortMjs: '/voice/runtime/o.mjs',
    ortWasm: '/voice/runtime/o.wasm',
    files: [{ url: '/voice/runtime/w.js', size: SMALL.length, sha256: await sha(SMALL) }],
  };
  const model = {
    version: 'm1',
    whisper: 'onnx-community/whisper-tiny',
    whisperDtype: 'q8',
    vad: 'onnx-community/silero-vad',
    files: [{ path: 'big.onnx', size: BIG.length, sha256: await sha(BIG) }],
  };
  return { runtime, model, pkg: combinePackage(runtime as never, model as never) };
}

interface Server {
  readonly fetch: typeof fetch;
  readonly requests: { url: string; range: string | null }[];
  /** Nach so vielen Bytes einer Antwort bricht die Verbindung ab. */
  breakAfter: number | null;
  ranges: boolean;
}

async function server(): Promise<Server> {
  const { runtime, model } = await serverPackage();
  const files: Record<string, Uint8Array> = {
    '/voice/runtime/w.js': new TextEncoder().encode(SMALL),
    '/voice/models/big.onnx': BIG,
  };
  const state: Server = {
    requests: [],
    breakAfter: null,
    ranges: true,
    fetch: async (input, init) => {
      const url = new URL(String(input), ORIGIN);
      const range = new Headers(init?.headers).get('Range');
      state.requests.push({ url: url.pathname + url.search, range });
      if (url.pathname === '/voice/runtime.json') return Response.json(runtime);
      if (url.pathname === '/voice/models/model.json') return Response.json(model);
      const file = files[url.pathname];
      if (!file) return new Response(null, { status: 404 });
      const start = range && state.ranges ? Number(/bytes=(\d+)-/.exec(range)![1]) : 0;
      const body = file.slice(start);
      const limit = state.breakAfter;
      // Stück für Stück (pull), damit ein Abbruch die schon gelieferten Bytes nicht verwirft
      let sent = 0;
      const stream = new ReadableStream<Uint8Array>({
        pull(controller) {
          if (sent >= body.length) {
            controller.close();
            return;
          }
          const chunk = body.slice(sent, sent + 1024 * 1024);
          if (limit !== null && sent + chunk.length > limit) {
            controller.error(new TypeError('network lost'));
            return;
          }
          controller.enqueue(chunk);
          sent += chunk.length;
        },
      });
      return new Response(stream, {
        status: start > 0 ? 206 : 200,
        headers: {
          'Content-Type': url.pathname.endsWith('.js')
            ? 'text/javascript'
            : 'application/octet-stream',
        },
      });
    },
  };
  return state;
}

describe('VoicePackageStore (FA-VOICE-06a)', () => {
  let caches: FakeCaches;
  let net: Server;
  let store: VoicePackageStore;

  beforeEach(async () => {
    caches = new FakeCaches();
    net = await server();
    store = new VoicePackageStore(caches as unknown as CacheStorage, net.fetch);
  });

  it('combines runtime and model from the own server', async () => {
    const pkg = await store.remote();
    expect(pkg?.version).toBe('r1-m1');
    expect(pkg?.files.map((file) => file.url)).toEqual([
      '/voice/runtime/w.js',
      '/voice/models/big.onnx',
    ]);
    expect(packageSize(pkg!)).toBe(SMALL.length + BIG.length);
  });

  it('reports a server without a model as unavailable', async () => {
    const without = new VoicePackageStore(caches as unknown as CacheStorage, async (input) =>
      String(input).endsWith('model.json') ? new Response(null, { status: 404 }) : net.fetch(input),
    );
    expect(await without.remote()).toBeNull();
  });

  it('downloads, verifies and installs all files under their URL', async () => {
    const { pkg } = await serverPackage();
    const progress: VoiceProgress[] = [];
    await store.download(pkg, new AbortController().signal, (p) => progress.push(p));
    expect(progress.at(-1)).toEqual({ loaded: packageSize(pkg), total: packageSize(pkg) });
    const done = caches.stores.get(VOICE_CACHE)!;
    expect([...done.keys()].sort()).toEqual(
      [INSTALLED_KEY, '/voice/models/big.onnx', '/voice/runtime/w.js'].sort(),
    );
    expect(done.get('/voice/runtime/w.js')!.headers.get('Content-Type')).toBe('text/javascript');
    const model = new Uint8Array(await done.get('/voice/models/big.onnx')!.clone().arrayBuffer());
    expect(await sha(model)).toBe(await sha(BIG));
    expect(caches.stores.has(VOICE_PARTS_CACHE)).toBe(false);
    expect((await store.installed())?.version).toBe('r1-m1');
    // Der Download geht mit Prüfsumme in der Adresse am Service Worker vorbei
    expect(net.requests.map((r) => r.url)).toContain(
      `/voice/models/big.onnx?sha=${pkg.files[1].sha256}`,
    );
  });

  it('resumes an interrupted download with Range from the stored parts', async () => {
    const { pkg } = await serverPackage();
    net.breakAfter = PART_BYTES + 1024 * 1024;
    await expect(
      store.download(pkg, new AbortController().signal, () => undefined),
    ).rejects.toEqual(new VoicePackageError('network'));
    expect(await store.installed()).toBeNull();
    expect(await store.stored(pkg)).toBe(SMALL.length + PART_BYTES);

    net.breakAfter = null;
    net.requests.length = 0;
    await store.download(pkg, new AbortController().signal, () => undefined);
    expect(net.requests).toEqual([
      { url: `/voice/models/big.onnx?sha=${pkg.files[1].sha256}`, range: `bytes=${PART_BYTES}-` },
    ]);
    expect((await store.installed())?.version).toBe('r1-m1');
    const model = caches.stores.get(VOICE_CACHE)!.get('/voice/models/big.onnx')!;
    expect(await sha(new Uint8Array(await model.clone().arrayBuffer()))).toBe(await sha(BIG));
  });

  it('starts over when the server ignores Range', async () => {
    const { pkg } = await serverPackage();
    net.breakAfter = PART_BYTES + 1024 * 1024;
    await store.download(pkg, new AbortController().signal, () => undefined).catch(() => undefined);
    net.breakAfter = null;
    net.ranges = false;
    await store.download(pkg, new AbortController().signal, () => undefined);
    expect((await store.installed())?.version).toBe('r1-m1');
  });

  it('pauses on abort and keeps finished parts', async () => {
    const { pkg } = await serverPackage();
    const abort = new AbortController();
    const download = store.download(pkg, abort.signal, (progress) => {
      if (progress.loaded > PART_BYTES + 2 * 1024 * 1024) abort.abort();
    });
    // Die Attrappe beachtet das Signal nicht; der Abbruch zeigt sich spätestens am Ende als fehlendes Paket
    await download.catch(() => undefined);
    expect(await store.stored(pkg)).toBeGreaterThanOrEqual(SMALL.length + PART_BYTES);
  });

  it('rejects files with a wrong checksum', async () => {
    const { pkg } = await serverPackage();
    const broken = { ...pkg, files: [{ ...pkg.files[0], sha256: 'falsch' }] };
    await expect(
      store.download(broken, new AbortController().signal, () => undefined),
    ).rejects.toEqual(new VoicePackageError('checksum'));
    expect(await store.installed()).toBeNull();
  });

  it('replaces an older version and removes everything on delete', async () => {
    const { pkg } = await serverPackage();
    await store.download(pkg, new AbortController().signal, () => undefined);
    const done = caches.stores.get(VOICE_CACHE)!;
    done.set('/voice/runtime/alt.js', new Response('alt'));
    await store.download(
      { ...pkg, version: 'r2-m1' },
      new AbortController().signal,
      () => undefined,
    );
    expect(done.has('/voice/runtime/alt.js')).toBe(false);
    expect((await store.installed())?.version).toBe('r2-m1');
    await store.remove();
    expect(caches.stores.size).toBe(0);
  });

  it('treats a package with a missing file as not installed', async () => {
    const { pkg } = await serverPackage();
    await store.download(pkg, new AbortController().signal, () => undefined);
    caches.stores.get(VOICE_CACHE)!.delete('/voice/models/big.onnx');
    expect(await store.installed()).toBeNull();
  });

  it('does not treat a package as installed once an aborted update replaced one of its files', async () => {
    const { pkg } = await serverPackage();
    await store.download(pkg, new AbortController().signal, () => undefined);
    // Das Update hat das Modell unter derselben URL schon ersetzt, dann wurde abgebrochen
    const done = caches.stores.get(VOICE_CACHE)!;
    done.set(
      '/voice/models/big.onnx',
      new Response('neu', { headers: { 'X-Gp-Sha256': 'andere-fassung' } }),
    );
    expect(await store.installed()).toBeNull();
  });
});
