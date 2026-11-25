// Mess- und Prototypseite für den Sprach-Spike #40. Kein Produktionscode.
import { MicVAD } from '@ricky0123/vad-web';

import { decodeTo16k, mixAtSnr } from './audio.js';
import { DTYPES, createEngine } from './engines.js';
import { extractCommands, extractNumbers, score, summarize } from './score.js';
import { canWriteOpfs, clearRecordings, loadRecordings, saveRecording } from './storage.js';

const $ = (id) => document.getElementById(id);
const state = { catalog: null, engine: null, engineInfo: null, recordings: new Map(), noise: null, runs: [], items: [], live: [], endurance: [], device: {} };

function log(message) {
  const entry = document.createElement('li');
  entry.textContent = `${new Date().toLocaleTimeString()} ${message}`;
  $('log').prepend(entry);
}

document.addEventListener('securitypolicyviolation', (event) => {
  log(`CSP verletzt: ${event.violatedDirective} ${event.blockedURI}`);
  (state.device.cspViolations ??= []).push(`${event.violatedDirective} ${event.blockedURI}`);
});

async function memoryMb() {
  try {
    if (globalThis.crossOriginIsolated && performance.measureUserAgentSpecificMemory) {
      return (await performance.measureUserAgentSpecificMemory()).bytes / 1e6;
    }
  } catch {
    // nicht überall erlaubt
  }
  return performance.memory ? performance.memory.usedJSHeapSize / 1e6 : null;
}

async function deviceInfo() {
  const adapter = await navigator.gpu?.requestAdapter?.().catch(() => null);
  const estimate = await navigator.storage?.estimate?.();
  const info = {
    userAgent: navigator.userAgent,
    cores: navigator.hardwareConcurrency ?? null,
    deviceMemoryGb: navigator.deviceMemory ?? null,
    crossOriginIsolated: globalThis.crossOriginIsolated === true,
    webgpu: adapter ? [adapter.info?.vendor, adapter.info?.architecture].filter(Boolean).join(' ') || 'ja' : 'nein',
    opfsWritable: Boolean(canWriteOpfs()),
    standalone: matchMedia('(display-mode: standalone)').matches || navigator.standalone === true,
    persisted: (await navigator.storage?.persisted?.()) ?? null,
    storageQuotaMb: estimate ? Math.round(estimate.quota / 1e6) : null,
    storageUsageMb: estimate ? Math.round(estimate.usage / 1e6) : null,
  };
  state.device = { ...state.device, ...info };
  const list = $('device-info');
  list.replaceChildren();
  for (const [key, value] of Object.entries(info)) {
    const dt = document.createElement('dt');
    dt.textContent = key;
    const dd = document.createElement('dd');
    dd.textContent = String(value);
    list.append(dt, dd);
  }
}

function fillDtypes() {
  const select = $('dtype');
  select.replaceChildren(...DTYPES[$('runtime').value].map((d) => new Option(d, d)));
}

/** Anfangskontext aus dem Katalog, wenn eingeschaltet (nur transformers.js wertet ihn aus). */
function contextFor(lang) {
  return $('context').checked ? state.catalog.context[lang] : null;
}

function selectedLang(item) {
  return $('lang').value === 'catalog' ? item?.lang ?? 'de' : $('lang').value;
}

async function loadEngine() {
  state.engine?.dispose();
  state.engine = null;
  const options = { context: $('context').checked, runtime: $('runtime').value, model: $('model').value, dtype: $('dtype').value, local: $('source').value === 'local' };
  $('engine-status').textContent = 'Lade …';
  const engine = createEngine(options);
  try {
    let lastShown = 0;
    const result = await engine.load(({ file, loaded, total }) => {
      if (performance.now() - lastShown < 250) return;
      lastShown = performance.now();
      $('engine-status').textContent = `Lade ${file}: ${(loaded / 1e6).toFixed(1)} von ${total ? (total / 1e6).toFixed(1) : '?'} MB`;
    });
    state.engine = engine;
    state.engineInfo = { ...options, loadMs: result.ms, downloadMb: result.bytes / 1e6, memoryMb: await memoryMb(), resumed: result.resumed ?? null, store: result.store ?? null, simd: result.simd ?? null };
    $('engine-status').textContent = `Bereit: ${options.runtime} ${options.model} ${options.dtype} in ${(result.ms / 1000).toFixed(1)} s, Download ${(result.bytes / 1e6).toFixed(1)} MB.`;
    log(`Modell geladen: ${JSON.stringify(state.engineInfo)}`);
    await deviceInfo();
  } catch (error) {
    engine.dispose();
    $('engine-status').textContent = `Fehler: ${error.message}`;
    log(`Laden fehlgeschlagen: ${error.message}`);
  }
}

// --- Aufnahme des Katalogs -------------------------------------------------------------

let recIndex = 0;
let recorder = null;

function showPrompt() {
  const item = state.catalog.items[recIndex];
  $('rec-id').textContent = item.id;
  $('rec-text').textContent = item.text;
  $('rec-count').textContent = `${state.recordings.size} von ${state.catalog.items.length} aufgenommen${state.recordings.has(item.id) ? ', dieser Satz ist vorhanden' : ''}`;
}

async function toggleRecording() {
  if (recorder) {
    recorder.stop();
    return;
  }
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const chunks = [];
  recorder = new MediaRecorder(stream);
  const item = state.catalog.items[recIndex];
  recorder.ondataavailable = (event) => chunks.push(event.data);
  recorder.onstop = async () => {
    stream.getTracks().forEach((track) => track.stop());
    const blob = new Blob(chunks, { type: recorder.mimeType });
    recorder = null;
    $('rec').textContent = 'Aufnahme starten';
    $('rec').setAttribute('aria-pressed', 'false');
    await saveRecording(item.id, blob);
    state.recordings.set(item.id, blob);
    recIndex = Math.min(recIndex + 1, state.catalog.items.length - 1);
    showPrompt();
  };
  recorder.start();
  $('rec').textContent = 'Aufnahme beenden';
  $('rec').setAttribute('aria-pressed', 'true');
}

// --- Auswertung des Katalogs -----------------------------------------------------------

function percentile(values, p) {
  if (!values.length) return null;
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.min(sorted.length - 1, Math.floor(p * sorted.length))];
}

const pct = (value) => (value === null ? '–' : `${(value * 100).toFixed(1)} %`);

function addResultRow(item, snr, text, result, ms) {
  const row = $('results').tBodies[0].insertRow();
  for (const [value, bad] of [
    [item.id, false],
    [snr === null ? '–' : `${snr} dB`, false],
    [item.text, false],
    [text, !result.correct],
    [`${result.numbersHit}/${result.numbersExpected}${result.extraNumbers ? ` +${result.extraNumbers}` : ''}`, result.numbersHit < result.numbersExpected || result.extraNumbers > 0],
    [`${result.commandsHit}/${result.commandsExpected}`, result.commandsHit < result.commandsExpected],
    [Math.round(ms), false],
  ]) {
    const cell = row.insertCell();
    cell.textContent = String(value);
    if (bad) cell.className = 'bad';
  }
}

function addRun(run) {
  state.runs.push(run);
  const row = $('runs').tBodies[0].insertRow();
  for (const value of [
    run.device, `${run.runtime}${run.context ? ' + Kontext' : ''}`, `${run.model} ${run.dtype}`, run.snr === null ? 'ohne' : `${run.snr} dB`, pct(run.rate), pct(run.numberRate), pct(run.commandRate),
    run.medianMs === null ? '–' : Math.round(run.medianMs), run.p90Ms === null ? '–' : Math.round(run.p90Ms),
    (run.loadMs / 1000).toFixed(1), run.downloadMb.toFixed(1), run.memoryMb === null ? '–' : run.memoryMb.toFixed(0),
  ]) {
    row.insertCell().textContent = String(value);
  }
}

async function runCatalog() {
  if (!state.engine) return void ($('run-status').textContent = 'Zuerst ein Modell laden.');
  const items = state.catalog.items.filter((item) => state.recordings.has(item.id));
  if (!items.length) return void ($('run-status').textContent = 'Keine Aufnahmen vorhanden.');
  const levels = $('all-snr').checked ? [null, 10, 5, 0] : [$('snr').value === '' ? null : Number($('snr').value)];
  if (levels.some((l) => l !== null) && !state.noise) return void ($('run-status').textContent = 'Für Lärmpegel zuerst eine Lärmdatei wählen.');

  const decoded = new Map();
  for (const item of items) decoded.set(item.id, await decodeTo16k(await state.recordings.get(item.id).arrayBuffer()));

  for (const snr of levels) {
    const scores = [];
    const times = [];
    for (const [index, item] of items.entries()) {
      $('run-status').textContent = `${snr === null ? 'ohne Lärm' : `${snr} dB`}: ${index + 1} von ${items.length}`;
      const clean = decoded.get(item.id);
      const audio = snr === null ? clean : mixAtSnr(clean, state.noise, snr, index * 7919);
      const { text, ms } = await state.engine.transcribe(audio, selectedLang(item), contextFor(selectedLang(item)));
      const result = score(item, text);
      scores.push(result);
      times.push(ms);
      state.items.push({ device: $('device-name').value, ...state.engineInfo, snr, id: item.id, expected: item.text, text, ms, ...result });
      addResultRow(item, snr, text, result, ms);
    }
    const summary = summarize(scores);
    addRun({
      device: $('device-name').value || '–', context: $('context').checked, runtime: state.engineInfo.runtime, model: state.engineInfo.model, dtype: state.engineInfo.dtype, snr, ...summary,
      medianMs: percentile(times, 0.5), p90Ms: percentile(times, 0.9), loadMs: state.engineInfo.loadMs, downloadMb: state.engineInfo.downloadMb,
      memoryMb: await memoryMb(), at: new Date().toISOString(),
    });
  }
  $('run-status').textContent = 'Fertig.';
}

// --- Zuhören wie im Training -----------------------------------------------------------

let vad = null;
let frames = 0;
let beepUntil = 0;
const beepStats = { beeps: 0, speechStartsDuringBeep: 0, misfires: 0 };

function liveLog(message) {
  const entry = document.createElement('li');
  entry.textContent = message;
  $('live-log').prepend(entry);
}

async function toggleListening() {
  if (vad) {
    vad.destroy();
    vad = null;
    $('listen').setAttribute('aria-pressed', 'false');
    $('listen').textContent = 'Zuhören starten';
    return;
  }
  // Ohne Modell nur die Sprachaktivitätserkennung (z. B. für den Signalton-Test)
  const redemptionMs = Number($('redemption').value);
  vad = await MicVAD.new({
    model: $('vad-model').value,
    baseAssetPath: '/vad/',
    onnxWASMBasePath: '/vad-ort/',
    redemptionMs,
    onFrameProcessed: () => frames++,
    onSpeechStart: () => {
      if (performance.now() < beepUntil) beepStats.speechStartsDuringBeep++;
    },
    onVADMisfire: () => beepStats.misfires++,
    onSpeechEnd: async (audio) => {
      const speechEnd = performance.now();
      const lang = selectedLang();
      if (!state.engine) {
        liveLog(`Sprache erkannt: ${(audio.length / 16_000).toFixed(1)} s (kein Modell geladen)`);
        return;
      }
      const { text, ms } = await state.engine.transcribe(audio, lang, contextFor(lang));
      const latency = performance.now() - speechEnd;
      const entry = { at: new Date().toISOString(), text, ms, latencyMs: latency, redemptionMs, numbers: extractNumbers(text, lang), commands: extractCommands(text, lang), audioS: audio.length / 16_000 };
      state.live.push(entry);
      liveLog(`${Math.round(latency)} ms (+${redemptionMs} ms Wartezeit): „${text}“ → Zahlen ${entry.numbers.join(', ') || '–'}, Befehle ${entry.commands.join(', ') || '–'}`);
    },
  });
  vad.start();
  $('listen').setAttribute('aria-pressed', 'true');
  $('listen').textContent = 'Zuhören beenden';
  $('live-status').textContent = 'Hört zu.';
}

function playBeep() {
  const context = new AudioContext();
  const oscillator = context.createOscillator();
  oscillator.frequency.value = 880;
  oscillator.connect(context.destination);
  oscillator.start();
  oscillator.stop(context.currentTime + 0.15);
  beepUntil = performance.now() + 600;
  beepStats.beeps++;
  setTimeout(() => {
    $('live-status').textContent = `Signaltöne: ${beepStats.beeps}, als Sprache erkannt: ${beepStats.speechStartsDuringBeep}, verworfene Fehlauslöser gesamt: ${beepStats.misfires}`;
    void context.close();
  }, 700);
}

let enduranceTimer = null;

async function toggleEndurance() {
  if (enduranceTimer) {
    clearInterval(enduranceTimer);
    enduranceTimer = null;
    $('endurance').setAttribute('aria-pressed', 'false');
    return;
  }
  if (!vad) await toggleListening();
  if (!vad) return;
  const battery = await navigator.getBattery?.().catch(() => null);
  const start = { at: performance.now(), level: battery?.level ?? null, frames };
  const sample = { minute: 0, level: start.level, visibility: document.visibilityState, framesPerSecond: null };
  state.endurance.push({ ...sample, device: $('device-name').value });
  let lastFrames = frames;
  $('endurance').setAttribute('aria-pressed', 'true');
  enduranceTimer = setInterval(() => {
    const minute = (performance.now() - start.at) / 60_000;
    const entry = { device: $('device-name').value, minute: Number(minute.toFixed(1)), level: battery?.level ?? null, visibility: document.visibilityState, framesPerSecond: (frames - lastFrames) / 30, memoryMb: performance.memory ? performance.memory.usedJSHeapSize / 1e6 : null };
    lastFrames = frames;
    state.endurance.push(entry);
    liveLog(`Dauertest ${entry.minute} min: Akku ${entry.level === null ? 'unbekannt' : `${Math.round(entry.level * 100)} %`}, ${entry.framesPerSecond.toFixed(1)} Frames/s, ${entry.visibility}`);
    if (minute >= 10) void toggleEndurance();
  }, 30_000);
}

document.addEventListener('visibilitychange', () => liveLog(`Sichtbarkeit: ${document.visibilityState} (Frames bisher ${frames})`));

// --- Export ------------------------------------------------------------------------------

function download(name, type, content) {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([content], { type }));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

function exportJson() {
  const data = { device: { name: $('device-name').value, ...state.device }, engine: state.engineInfo, runs: state.runs, items: state.items, live: state.live, endurance: state.endurance, beeps: beepStats };
  download(`sprach-spike-${Date.now()}.json`, 'application/json', JSON.stringify(data, null, 2));
}

function exportCsv() {
  const columns = ['device', 'context', 'runtime', 'model', 'dtype', 'snr', 'items', 'itemsCorrect', 'rate', 'numberRate', 'commandRate', 'extraNumbers', 'medianMs', 'p90Ms', 'loadMs', 'downloadMb', 'memoryMb', 'at'];
  const escape = (value) => (value === null || value === undefined ? '' : /[",;\n]/.test(String(value)) ? `"${String(value).replaceAll('"', '""')}"` : String(value));
  const lines = [columns.join(';'), ...state.runs.map((run) => columns.map((c) => escape(run[c])).join(';'))];
  download(`sprach-spike-${Date.now()}.csv`, 'text/csv', lines.join('\n'));
}

// --- Start ---------------------------------------------------------------------------------

async function start() {
  state.catalog = await (await fetch('/catalog/katalog.json')).json();
  state.recordings = await loadRecordings().catch(() => new Map());
  fillDtypes();
  showPrompt();
  await deviceInfo();
  $('device-name').value = localStorage.getItem('gp-voice-device') ?? '';
  $('device-name').addEventListener('change', () => localStorage.setItem('gp-voice-device', $('device-name').value));
  $('runtime').addEventListener('change', fillDtypes);
  $('load').addEventListener('click', loadEngine);
  $('rec').addEventListener('click', () => toggleRecording().catch((e) => log(`Aufnahme: ${e.message}`)));
  $('rec-prev').addEventListener('click', () => ((recIndex = Math.max(0, recIndex - 1)), showPrompt()));
  $('rec-next').addEventListener('click', () => ((recIndex = Math.min(state.catalog.items.length - 1, recIndex + 1)), showPrompt()));
  $('files').addEventListener('change', () => {
    for (const file of $('files').files) state.recordings.set(file.name.replace(/\.[^.]+$/, ''), file);
    showPrompt();
  });
  $('noise').addEventListener('change', async () => {
    const [file] = $('noise').files;
    state.noise = file ? await decodeTo16k(await file.arrayBuffer()) : null;
    log(state.noise ? `Lärm geladen: ${(state.noise.length / 16_000).toFixed(1)} s` : 'Kein Lärm');
  });
  $('run').addEventListener('click', () => runCatalog().catch((e) => log(`Auswertung: ${e.message}`)));
  $('clear-recordings').addEventListener('click', async () => {
    await clearRecordings();
    state.recordings = new Map();
    showPrompt();
  });
  $('persist').addEventListener('click', async () => {
    log(`Dauerhafter Speicher: ${await navigator.storage?.persist?.()}`);
    await deviceInfo();
  });
  $('listen').addEventListener('click', () => toggleListening().catch((e) => log(`Zuhören: ${e.message}`)));
  $('beep').addEventListener('click', playBeep);
  $('endurance').addEventListener('click', () => toggleEndurance().catch((e) => log(`Dauertest: ${e.message}`)));
  $('export-json').addEventListener('click', exportJson);
  $('export-csv').addEventListener('click', exportCsv);
  log('Bereit.');
}

start().catch((error) => log(`Start fehlgeschlagen: ${error.message}`));
