// Tests für das Vorabladen je Route (#278, ADR 0114): Routen aus dem Quelltext und Chunks aus der Build-Statistik.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { collectRoutes, routeModules } from './route-preload.mjs';

test('liest die Routen der App mit Bereichen und Anmeldung', () => {
  const routes = collectRoutes();
  const byPath = (path) => routes.find((route) => route.path === path);

  assert.equal(byPath('welcome')?.guarded, false);
  assert.equal(byPath('workout')?.guarded, true);
  const gym = byPath('gyms/:id');
  assert.ok(gym, 'gyms/:id fehlt');
  assert.ok(gym.areas.includes('gyms'));
  assert.ok(gym.sources.some((source) => source.startsWith('src/app/features/gyms/')));
  assert.ok(routes.length > 50);
});

test('sammelt je Route die statisch nachgezogenen Chunks ohne den Start', () => {
  const stats = {
    outputs: {
      'out/main-A.js': { entryPoint: 'src/main.ts', imports: [{ path: 'out/chunk-shared.js', kind: 'import-statement' }] },
      'out/chunk-shared.js': { imports: [] },
      'out/chunk-page.js': {
        entryPoint: 'src/app/features/page/page.ts',
        imports: [
          { path: 'out/chunk-shared.js', kind: 'import-statement' },
          { path: 'out/chunk-util.js', kind: 'import-statement' },
          { path: 'out/chunk-later.js', kind: 'dynamic-import' },
        ],
      },
      'out/chunk-util.js': { imports: [{ path: 'out/chunk-page.js', kind: 'import-statement' }] },
      'out/chunk-later.js': { entryPoint: 'src/app/features/page/later.ts', imports: [] },
      'out/styles.css': { imports: [] },
    },
  };
  const routes = [{ path: 'page', guarded: true, areas: ['page'], sources: ['src/app/features/page/page.ts'] }];

  assert.deepEqual(routeModules(routes, stats), [
    { path: 'page', guarded: true, areas: ['page'], modules: ['chunk-page.js', 'chunk-util.js'] },
  ]);
  assert.throws(() => routeModules([{ ...routes[0], sources: ['src/fehlt.ts'] }], stats), /Keine Ausgabedatei/);
});
