import { Routes } from '@angular/router';

import { signedInGuard } from '../auth/auth.guard';
import { SESSION_HINT_KEY, hasSessionHint, rememberSession } from '../auth/session-hint';
import { withAreaTranslations } from '../i18n/area-translations';
import { warmUpRoute } from './route-warmup';

class Page {}

function routes(load: (name: string) => void): Routes {
  const lazy = (name: string) => () => {
    load(name);
    return Promise.resolve(Page);
  };
  return [
    { path: 'workout', canMatch: [signedInGuard], loadComponent: lazy('workout') },
    { path: 'welcome', loadComponent: lazy('welcome') },
    {
      path: '',
      canMatch: [signedInGuard],
      loadComponent: lazy('shell'),
      children: [
        { path: '', pathMatch: 'full', loadComponent: lazy('home') },
        {
          path: 'gyms',
          canMatch: [withAreaTranslations('gyms')],
          loadChildren: () => {
            load('gyms.routes');
            return Promise.resolve([
              { path: 'new', loadComponent: lazy('gym-new') },
              { path: ':id', loadComponent: lazy('gym-page') },
            ] satisfies Routes);
          },
        },
      ],
    },
    { path: '**', redirectTo: '' },
  ];
}

async function warmed(path: string, signedIn = true) {
  const loaded: string[] = [];
  const areas: string[] = [];
  await warmUpRoute(
    routes((name) => loaded.push(name)),
    path,
    {
      signedIn: () => signedIn,
      onArea: (area) => areas.push(area),
    },
  );
  return { loaded, areas };
}

describe('warmUpRoute', () => {
  it('loads the frame and the start page together', async () => {
    expect((await warmed('/')).loaded).toEqual(['shell', 'home']);
  });

  it('follows lazy child routes and their parameters, with the area texts', async () => {
    expect(await warmed('/gyms/b7c1e0f0?tab=equipment')).toEqual({
      loaded: ['shell', 'gyms.routes', 'gym-page'],
      areas: ['gyms'],
    });
    expect((await warmed('/gyms/new')).loaded).toEqual(['shell', 'gyms.routes', 'gym-new']);
  });

  it('takes the first matching route like the router', async () => {
    expect((await warmed('/workout')).loaded).toEqual(['workout']);
  });

  it('loads nothing behind the sign-in guard without the session hint', async () => {
    expect((await warmed('/', false)).loaded).toEqual([]);
    expect((await warmed('/welcome', false)).loaded).toEqual(['welcome']);
  });

  it('ignores unknown paths and failing loaders', async () => {
    expect((await warmed('/unknown/deep')).loaded).toEqual(['shell']);
    const failing: Routes = [
      { path: 'x', loadComponent: () => Promise.reject(new Error('offline')) },
    ];
    await expect(warmUpRoute(failing, '/x', { signedIn: () => true })).resolves.toBeUndefined();
  });
});

describe('session hint', () => {
  // Andere Dateien im selben Worker können den Merker stehen lassen (Reihenfolge der Dateien ist nicht fest)
  beforeEach(() => localStorage.removeItem(SESSION_HINT_KEY));
  afterEach(() => localStorage.removeItem(SESSION_HINT_KEY));

  it('remembers a sign-in on this device until sign-out', () => {
    expect(hasSessionHint()).toBe(false);
    rememberSession(true);
    expect(hasSessionHint()).toBe(true);
    rememberSession(false);
    expect(hasSessionHint()).toBe(false);
  });
});
