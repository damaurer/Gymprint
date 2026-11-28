import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import { LocalStore } from '../offline/local-store.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { provideTestTranslations } from '../../../testing/translations';
import { RivalReactionService } from './rival-reaction.service';
import type { RivalReactionOptions, RivalReactionRecord } from './rival-reactions';

const OPTIONS: RivalReactionOptions = {
  eventId: 'e1',
  recipient: 'Sam',
  kind: 'record',
  event: 'neue Bestleistung',
  occurredAt: '2026-11-28T10:00:00Z',
  options: [{ templateId: 't1', emoji: '👏', text: 'Respekt!' }],
  chosen: null,
};

function setup(records: RivalReactionRecord[] = []) {
  const rows = new Map(records.map((record) => [record.id, record]));
  const mirror = signal(records);
  const write = vi.fn(
    async (change: { id: string; op: string; patch?: { templateId: string } }) => {
      if (change.op === 'DELETE') rows.delete(change.id);
      else rows.set(change.id, { id: change.id, templateId: change.patch!.templateId });
      mirror.set([...rows.values()]);
    },
  );
  const db = { records: () => ({ get: async (id: string) => rows.get(id) }) };
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideTestTranslations(),
      {
        provide: LocalStore,
        useValue: { live: () => mirror, write, database: async () => db, refresh: vi.fn() },
      },
    ],
  });
  return {
    service: TestBed.inject(RivalReactionService),
    write,
    http: TestBed.inject(HttpTestingController),
    toasts: vi.spyOn(TestBed.inject(ToastService), 'show'),
  };
}

describe('RivalReactionService (#119)', () => {
  it('setzt, ändert und nimmt die Reaktion über die Warteschlange zurück', async () => {
    const { service, write } = setup();
    expect(await service.react('e1', 't1')).toBeNull();
    expect(write).toHaveBeenLastCalledWith({
      entity: 'rival-reaction',
      id: 'e1',
      op: 'CREATE',
      patch: { templateId: 't1' },
    });
    expect(service.chosen().get('e1')).toBe('t1');

    expect(await service.react('e1', 't2')).toBe('t1');
    expect(write).toHaveBeenLastCalledWith(expect.objectContaining({ op: 'UPDATE' }));

    // Dieselbe noch einmal: nichts schreiben
    await service.react('e1', 't2');
    expect(write).toHaveBeenCalledTimes(2);

    // Rückgängig: vorige wieder setzen; ohne vorige zurücknehmen
    await service.restore('e1', 't1');
    expect(service.chosen().get('e1')).toBe('t1');
    await service.restore('e1', null);
    expect(write).toHaveBeenLastCalledWith({ entity: 'rival-reaction', id: 'e1', op: 'DELETE' });
    expect(service.chosen().has('e1')).toBe(false);

    await service.withdraw('e1');
    expect(write).toHaveBeenCalledTimes(4);
  });

  it('lädt die Auswahl und nutzt sie ohne Netz aus der Sitzung', async () => {
    const { service, http } = setup();
    const first = service.options('e1', 'de');
    http.expectOne('/api/rivals/events/e1/reaction-options?language=de').flush(OPTIONS);
    expect(await first).toEqual(OPTIONS);
    expect(service.cachedOption('e1', 't1')?.text).toBe('Respekt!');

    const second = service.options('e1', 'de');
    http
      .expectOne('/api/rivals/events/e1/reaction-options?language=de')
      .error(new ProgressEvent('offline'), { status: 0 });
    expect(await second).toEqual(OPTIONS);

    const unknown = service.options('e2', 'de');
    http
      .expectOne('/api/rivals/events/e2/reaction-options?language=de')
      .flush(null, { status: 404, statusText: 'Not Found' });
    await expect(unknown).rejects.toMatchObject({ status: 404 });
  });
});
