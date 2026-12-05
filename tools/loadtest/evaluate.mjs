#!/usr/bin/env node
// Auswertung eines Lasttests am Server (#126, ADR 0099). Maßgeblich sind die Messwerte der App in Prometheus, nicht die
// des Lastgenerators (der Netzweg zum Generator gehört nicht zur Antwortzeit). Fragt Prometheus für das Zeitfenster
// des Laufs ab, prüft die Schwellen aus docs/betrieb/leistung.md und schreibt einen Bericht (Markdown und JSON).
//
//   node evaluate.mjs --start <ISO> --end <ISO> --scenario mix|dauerlauf|sync-storm|nachholen|ai|rivals|nightly [--out <datei>]
//
// PROMETHEUS_URL: Prometheus direkt (lokal http://127.0.0.1:9090) oder über Grafana per SSH-Tunnel
// (http://127.0.0.1:3000/api/datasources/proxy/uid/prometheus mit PROMETHEUS_USER/PROMETHEUS_PASSWORD).
// Exitcode 1, wenn eine Schwelle verfehlt ist; 2 bei falschem Aufruf oder nicht erreichbarem Prometheus.
import { writeFileSync } from 'node:fs';
import { argv, env, exit } from 'node:process';
import { parseArgs } from 'node:util';

/** Lesende und schreibende Fachendpunkte; Ereignisströme (SSE) laufen absichtlich lange und zählen nicht mit. */
export const READ = 'method="GET",uri=~"/api/.+",uri!~".*/events"';
export const WRITE = 'method=~"POST|PUT|PATCH|DELETE",uri=~"/api/.+",uri!~".*/events"';

/** Anteil der Anfragen unter einer Grenze aus den SLO-Buckets (genauer als ein interpoliertes Quantil). */
const share = (selector, le, r) =>
  `sum(increase(http_server_requests_seconds_bucket{${selector},le=~"${le}(\\\\.0+)?"}[${r}])) / sum(increase(http_server_requests_seconds_count{${selector}}[${r}]))`;
const p95 = (selector, r, by = '') => `histogram_quantile(0.95, sum by (le${by ? `, ${by}` : ''}) (rate(http_server_requests_seconds_bucket{${selector}}[${r}])))`;

/** Lesende Seiten der Änderungsfolge (#257): ganze Seiten ab 0, eigene Schwelle statt der Lese-Schwelle. */
export const CHANGES = 'method="GET",uri="/api/sync/changes"';

/**
 * Nachholen (#257): Die Seiten sind groß (bis 500 Einheiten), deshalb gilt die Grenze für Schreiben (300 ms) statt der
 * für gewöhnliches Lesen. Fehler und Wartende auf DB-Verbindungen wie überall.
 */
function catchUpChecks() {
  return [
    { id: 'catch-up-p95', title: 'Nachholen: 95 % der Seiten unter 300 ms', query: (r) => share(CHANGES, '0.3', r), ok: (v) => v >= 0.95, unit: 'ratio' },
    { id: 'catch-up-p95-ms', title: 'Nachholen: p95 (interpoliert)', query: (r) => `${p95(CHANGES, r)} * 1000`, info: true, unit: 'ms' },
    {
      id: 'errors',
      title: 'Serverfehler (5xx) unter 0,5 %',
      query: (r) => `(sum(increase(http_server_requests_seconds_count{uri=~"/api/.+",status=~"5.."}[${r}])) or vector(0)) / sum(increase(http_server_requests_seconds_count{uri=~"/api/.+"}[${r}]))`,
      ok: (v) => v < 0.005,
      unit: 'ratio',
    },
    { id: 'db-pending', title: 'Wartende auf DB-Verbindung (Maximum)', query: (r) => `max(max_over_time(hikaricp_connections_pending[${r}]))`, ok: (v) => v < 5, unit: 'count' },
  ];
}

/**
 * Prüfungen je Szenario. `query` erhält das Fenster des Laufs als PromQL-Dauer; `ok` bekommt den Wert (null = keine
 * Daten). `optional` heißt: ohne Daten nicht bestanden, aber auch nicht durchgefallen (z. B. Chat im Mix ohne KI).
 */
export function checks(scenario) {
  if (scenario === 'nachholen') return catchUpChecks();
  const base = [
    { id: 'read-p95', title: 'Lesen: 95 % unter 200 ms', query: (r) => share(READ, '0.2', r), ok: (v) => v >= 0.95, unit: 'ratio' },
    { id: 'write-p95', title: 'Schreiben: 95 % unter 300 ms', query: (r) => share(WRITE, '0.3', r), ok: (v) => v >= 0.95, unit: 'ratio' },
    { id: 'read-p95-ms', title: 'Lesen: p95 (interpoliert)', query: (r) => `${p95(READ, r)} * 1000`, info: true, unit: 'ms' },
    { id: 'write-p95-ms', title: 'Schreiben: p95 (interpoliert)', query: (r) => `${p95(WRITE, r)} * 1000`, info: true, unit: 'ms' },
    {
      id: 'errors',
      title: 'Serverfehler (5xx) unter 0,5 %',
      query: (r) => `(sum(increase(http_server_requests_seconds_count{uri=~"/api/.+",status=~"5.."}[${r}])) or vector(0)) / sum(increase(http_server_requests_seconds_count{uri=~"/api/.+"}[${r}]))`,
      ok: (v) => v < 0.005,
      unit: 'ratio',
    },
    { id: 'db-pending', title: 'Wartende auf DB-Verbindung (Maximum)', query: (r) => `max(max_over_time(hikaricp_connections_pending[${r}]))`, ok: (v) => v < 5, unit: 'count' },
    { id: 'events-outbox', title: 'Ereignis-Outbox nie länger als 60 s im Rückstand', query: (r) => `max(max_over_time(gymprint_events_outbox_oldest_seconds[${r}]))`, ok: (v) => v < 60, unit: 's' },
    {
      id: 'ai-first-token',
      title: 'KI: erste Zeichen unter 3 s (95 %, ohne Warteschlange)',
      query: (r) =>
        `sum(increase(gymprint_ai_run_first_token_seconds_bucket{queued="no",le=~"3(\\\\.0+)?"}[${r}])) / sum(increase(gymprint_ai_run_first_token_seconds_count{queued="no"}[${r}]))`,
      ok: (v) => v >= 0.95,
      optional: true,
      unit: 'ratio',
    },
  ];
  const slowest = { id: 'slowest', title: 'Langsamste Endpunkte (p95)', table: (r) => `topk(10, ${p95('uri=~"/api/.+",uri!~".*/events"', r, 'method, uri')}) * 1000`, info: true, unit: 'ms' };
  const extra = {
    mix: [],
    'sync-storm': [],
    ai: [
      { id: 'ai-queued', title: 'KI: Läufe in der Warteschlange', query: (r) => `sum(increase(gymprint_ai_run_first_token_seconds_count{queued="yes"}[${r}]))`, ok: (v) => v > 0, unit: 'count' },
      { id: 'ai-errors', title: 'KI: Fehler der Läufe (Ausfallphase)', query: (r) => `sum(increase(gymprint_ai_run_errors_total[${r}]))`, info: true, unit: 'count' },
    ],
    rivals: [
      { id: 'rival-latency', title: 'Kontrahenten: Zustellung p95 unter 10 s', query: (r) => `max(max_over_time(gymprint_rival_push_latency_seconds{quantile="0.95"}[${r}]))`, ok: (v) => v < 10, unit: 's' },
      { id: 'rival-outbox', title: 'Kontrahenten-Outbox nie länger als 60 s im Rückstand', query: (r) => `max(max_over_time(gymprint_rival_outbox_oldest_seconds[${r}]))`, ok: (v) => v < 60, unit: 's' },
    ],
    nightly: [
      { id: 'nightly-late', title: 'Nachtlauf: keine Entscheidung nach 7 Uhr', query: (r) => `sum(increase(gymprint_program_nightly_late_total[${r}])) or vector(0)`, ok: (v) => v === 0, unit: 'count' },
      { id: 'nightly-decisions', title: 'Nachtlauf: Entscheidungen', query: (r) => `sum(increase(gymprint_program_nightly_decisions_total[${r}]))`, info: true, unit: 'count' },
      { id: 'proposal-max', title: 'Programmvorschlag: längste Erstellung unter 120 s', query: (r) => `max(max_over_time(gymprint_program_proposal_duration_seconds_max[${r}]))`, ok: (v) => v < 120, unit: 's' },
    ],
    dauerlauf: [
      // Wachstum: Mittel der letzten 30 Minuten gegen das der ersten 30 Minuten (nach dem Aufwärmen)
      { id: 'heap-growth', title: 'Dauerlauf: Live-Heap nach GC wächst unter 20 %', growth: 'max(jvm_gc_live_data_size_bytes)', ok: (v) => v < 1.2, unit: 'factor' },
      { id: 'threads-growth', title: 'Dauerlauf: Threads wachsen unter 20 %', growth: 'sum(jvm_threads_live_threads)', ok: (v) => v < 1.2, unit: 'factor' },
      { id: 'files-growth', title: 'Dauerlauf: offene Dateien wachsen unter 20 %', growth: 'sum(process_files_open_files)', ok: (v) => v < 1.2, unit: 'factor' },
      { id: 'latency-growth', title: 'Dauerlauf: Lese-p95 der letzten halben Stunde höchstens 20 % über der ersten', growth: p95(READ, '30m'), raw: true, ok: (v) => v < 1.2, unit: 'factor' },
    ],
  }[scenario];
  if (!extra) throw new Error(`Unbekanntes Szenario ${scenario}`);
  return [...base, ...extra, slowest];
}

/** PromQL-Dauer in Sekunden (ganzzahlig, mindestens eine Minute). */
export const window = (start, end) => `${Math.max(60, Math.round((end - start) / 1000))}s`;

async function query(prometheus, auth, promql, time) {
  const url = `${prometheus}/api/v1/query?${new URLSearchParams({ query: promql, time: (time / 1000).toFixed(0) })}`;
  const response = await fetch(url, { headers: auth ? { authorization: auth } : {} });
  if (!response.ok) throw new Error(`Prometheus antwortet ${response.status} auf ${promql}`);
  const body = await response.json();
  return body.data.result;
}

const scalar = (result) => {
  const value = result.length ? Number(result[0].value[1]) : null;
  return value === null || Number.isNaN(value) ? null : value;
};

export function format(value, unit) {
  if (value === null || value === undefined) return 'keine Daten';
  if (unit === 'ratio') return `${(value * 100).toFixed(2)} %`;
  if (unit === 'ms') return `${Math.round(value)} ms`;
  if (unit === 's') return `${value.toFixed(1)} s`;
  if (unit === 'factor') return `× ${value.toFixed(2)}`;
  return String(Math.round(value * 100) / 100);
}

export async function evaluate({ prometheus, auth, start, end, scenario }) {
  const r = window(start, end);
  const results = [];
  for (const check of checks(scenario)) {
    let value = null;
    let rows;
    if (check.table) {
      rows = (await query(prometheus, auth, check.table(r), end)).map((row) => ({ route: `${row.metric.method} ${row.metric.uri}`, value: Number(row.value[1]) }));
    } else if (check.growth) {
      const half = 30 * 60_000;
      const promql = check.raw ? check.growth : `avg_over_time((${check.growth})[30m:1m])`;
      // erste halbe Stunde nach 30 Minuten Aufwärmen gegen die letzte
      const first = scalar(await query(prometheus, auth, promql, start + 2 * half));
      const last = scalar(await query(prometheus, auth, promql, end));
      value = first && last !== null ? last / first : null;
    } else {
      value = scalar(await query(prometheus, auth, check.query(r), end));
    }
    const status = check.info || check.table ? 'info' : value === null ? (check.optional ? 'ohne Daten' : 'durchgefallen') : check.ok(value) ? 'bestanden' : 'durchgefallen';
    results.push({ id: check.id, title: check.title, value, unit: check.unit, status, rows });
  }
  return results;
}

export function markdown({ scenario, start, end, results }) {
  const lines = [
    `# Lasttest ${scenario}`,
    '',
    `Zeitfenster: ${new Date(start).toISOString()} bis ${new Date(end).toISOString()} (Messung am Server)`,
    '',
    '| Prüfung | Wert | Ergebnis |',
    '|---|---|---|',
  ];
  for (const result of results.filter((x) => !x.rows)) lines.push(`| ${result.title} | ${format(result.value, result.unit)} | ${result.status} |`);
  for (const result of results.filter((x) => x.rows)) {
    lines.push('', `## ${result.title}`, '', '| Endpunkt | p95 |', '|---|---|');
    for (const row of result.rows) lines.push(`| \`${row.route}\` | ${format(row.value, result.unit)} |`);
  }
  return `${lines.join('\n')}\n`;
}

async function main() {
  const { values } = parseArgs({
    args: argv.slice(2),
    options: { start: { type: 'string' }, end: { type: 'string' }, scenario: { type: 'string', default: 'mix' }, out: { type: 'string' } },
  });
  const start = Date.parse(values.start ?? '');
  const end = values.end ? Date.parse(values.end) : Date.now();
  if (Number.isNaN(start) || Number.isNaN(end) || end <= start) {
    console.error('Aufruf: node evaluate.mjs --start <ISO> [--end <ISO>] --scenario <name> [--out <datei ohne Endung>]');
    exit(2);
  }
  const prometheus = (env.PROMETHEUS_URL ?? 'http://127.0.0.1:9090').replace(/\/$/, '');
  const auth = env.PROMETHEUS_USER ? `Basic ${Buffer.from(`${env.PROMETHEUS_USER}:${env.PROMETHEUS_PASSWORD ?? ''}`).toString('base64')}` : undefined;
  let results;
  try {
    results = await evaluate({ prometheus, auth, start, end, scenario: values.scenario });
  } catch (error) {
    console.error(`Auswertung nicht möglich: ${error.message}`);
    exit(2);
  }
  const text = markdown({ scenario: values.scenario, start, end, results });
  console.log(text);
  if (values.out) {
    writeFileSync(`${values.out}.md`, text);
    writeFileSync(`${values.out}.json`, `${JSON.stringify({ scenario: values.scenario, start, end, results }, null, 2)}\n`);
  }
  exit(results.some((x) => x.status === 'durchgefallen') ? 1 : 0);
}

if (import.meta.url === `file://${argv[1]}`) await main();
