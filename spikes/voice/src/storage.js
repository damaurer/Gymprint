// Dauerhafte Ablage im Gerät (#40): Modelle und Aufnahmen im Origin Private File System (OPFS),
// Download mit Fortsetzen über HTTP-Range.

/** Schreiben in OPFS aus dem Hauptthread (createWritable); fehlt in älteren Safari-Versionen. */
export function canWriteOpfs() {
  return 'storage' in navigator && 'getDirectory' in navigator.storage && globalThis.FileSystemFileHandle && 'createWritable' in FileSystemFileHandle.prototype;
}

/** Rückfall ohne OPFS: Cache Storage, ohne Fortsetzen. */
async function downloadToCache(url, name, onProgress) {
  const cache = await caches.open('gp-voice-models');
  const cached = await cache.match(`/models-cache/${name}`);
  if (cached) return { file: new File([await cached.blob()], name), bytes: 0, resumed: false, store: 'cache' };
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Modell nicht ladbar: ${response.status}`);
  const total = Number(response.headers.get('Content-Length') ?? 0);
  const chunks = [];
  let loaded = 0;
  const reader = response.body.getReader();
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    chunks.push(value);
    loaded += value.length;
    onProgress?.({ file: name, loaded, total });
  }
  const blob = new Blob(chunks);
  await cache.put(`/models-cache/${name}`, new Response(blob));
  return { file: new File([blob], name), bytes: loaded, resumed: false, store: 'cache' };
}

async function directory(path) {
  let dir = await navigator.storage.getDirectory();
  for (const part of path.split('/').filter(Boolean)) dir = await dir.getDirectoryHandle(part, { create: true });
  return dir;
}

/**
 * Lädt eine Modelldatei nach OPFS. Ein abgebrochener Download wird ab der vorhandenen Größe mit
 * `Range` fortgesetzt; eine fertige Datei (Marker `.done`) wird nicht erneut geladen.
 */
export async function downloadModel(url, name, onProgress) {
  if (!canWriteOpfs()) return downloadToCache(url, name, onProgress);
  const dir = await directory('models');
  const handle = await dir.getFileHandle(name, { create: true });
  const done = await dir.getFileHandle(`${name}.done`).then(() => true, () => false);
  let existing = (await handle.getFile()).size;
  if (done) return { file: await handle.getFile(), bytes: 0, resumed: false, store: 'opfs' };

  const headers = existing > 0 ? { Range: `bytes=${existing}-` } : {};
  const response = await fetch(url, { headers });
  if (response.status === 416 && existing > 0) {
    // Vorher vollständig geladen, aber vor dem Marker abgebrochen
    await dir.getFileHandle(`${name}.done`, { create: true });
    return { file: await handle.getFile(), bytes: 0, resumed: true, store: 'opfs' };
  }
  if (!response.ok) throw new Error(`Modell nicht ladbar: ${response.status}`);
  const resumed = response.status === 206;
  if (!resumed) existing = 0;
  const total = existing + Number(response.headers.get('Content-Length') ?? 0);
  const writable = await handle.createWritable({ keepExistingData: resumed });
  if (resumed) await writable.seek(existing);
  let loaded = existing;
  const reader = response.body.getReader();
  for (;;) {
    const { done: finished, value } = await reader.read();
    if (finished) break;
    await writable.write(value);
    loaded += value.length;
    onProgress?.({ file: name, loaded, total });
  }
  await writable.close();
  await dir.getFileHandle(`${name}.done`, { create: true });
  return { file: await handle.getFile(), bytes: loaded - existing, resumed, store: 'opfs' };
}

export async function saveRecording(id, blob) {
  if (!canWriteOpfs()) {
    const cache = await caches.open('gp-voice-recordings');
    await cache.put(`/recordings/${id}`, new Response(blob, { headers: { 'Content-Type': blob.type } }));
    return;
  }
  const dir = await directory('recordings');
  for await (const name of dir.keys()) if (name.startsWith(`${id}.`)) await dir.removeEntry(name);
  const extension = blob.type.includes('mp4') ? 'm4a' : blob.type.includes('ogg') ? 'ogg' : 'webm';
  const handle = await dir.getFileHandle(`${id}.${extension}`, { create: true });
  const writable = await handle.createWritable();
  await writable.write(blob);
  await writable.close();
}

/** Alle Aufnahmen als Map id → File. */
export async function loadRecordings() {
  if (!canWriteOpfs()) {
    const cache = await caches.open('gp-voice-recordings');
    const files = new Map();
    for (const request of await cache.keys()) {
      const blob = await (await cache.match(request)).blob();
      files.set(new URL(request.url).pathname.split('/').pop(), new File([blob], 'aufnahme', { type: blob.type }));
    }
    return files;
  }
  const dir = await directory('recordings');
  const files = new Map();
  for await (const [name, handle] of dir.entries()) files.set(name.replace(/\.[^.]+$/, ''), await handle.getFile());
  return files;
}

export async function clearRecordings() {
  await caches.delete('gp-voice-recordings');
  const root = await navigator.storage.getDirectory();
  await root.removeEntry('recordings', { recursive: true }).catch(() => {});
}
