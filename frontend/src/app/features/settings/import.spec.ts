import { HttpErrorResponse } from '@angular/common/http';
import { computed, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen } from '@testing-library/angular';

import {
  type ImportOptions,
  type ImportSummary,
  UserDataImportService,
} from '../../core/data/user-data-import.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { ImportSettings } from './import';

const none = { created: 0, existing: 0, conflicts: 0 };

function summary(overrides: Partial<ImportSummary> = {}): ImportSummary {
  return {
    format: 'gymprint',
    applied: false,
    settingsInFile: true,
    settingsApplicable: true,
    settingsIncluded: false,
    plans: { created: 12, existing: 1, conflicts: 0 },
    workouts: { created: 340, existing: 0, conflicts: 2 },
    exercises: { created: 25, existing: 0, conflicts: 0 },
    nutritionDays: { created: 120, existing: 0, conflicts: 0 },
    other: none,
    consents: 3,
    source: {
      version: 1,
      missing: [],
      libraryExercises: 0,
      weightUnit: 'kg',
      weightUnitQuestion: false,
      notices: [],
    },
    sections: [],
    ...overrides,
  };
}

async function setup(isOnline = true) {
  const online = signal(isOnline);
  const imports = {
    preview: vi.fn().mockResolvedValue(summary()),
    apply: vi.fn().mockResolvedValue(summary({ applied: true })),
  };
  const view = await render(ImportSettings, {
    providers: [
      provideTestTranslations(),
      { provide: UserDataImportService, useValue: imports },
      { provide: ConnectivityService, useValue: { online, offline: computed(() => !online()) } },
    ],
  });
  const component = view.fixture.componentInstance;
  return { view, imports, component, toasts: TestBed.inject(ToastService) };
}

const file = new File(['{}'], 'gymprint-export.json', { type: 'application/json' });

describe('ImportSettings', () => {
  it('shows a preview with what is taken over, what exists and what is never taken over', async () => {
    const { view, imports, component } = await setup();

    await component.preview(file);
    view.fixture.detectChanges();

    expect(imports.preview).toHaveBeenCalledWith(
      file,
      { includeSettings: false },
      expect.any(Function),
    );
    expect(screen.queryByTestId('settings-import-source')).toBeNull();
    expect(screen.queryByTestId('settings-import-weight-unit')).toBeNull();
    const preview = screen.getByTestId('settings-import-preview');
    expect(preview.textContent).toContain(
      '12 Pläne, 340 Einheiten, 25 eigene Übungen, 120 Ernährungstage',
    );
    expect(preview.textContent).toContain('Schon vorhanden: 1 Pläne');
    expect(preview.textContent).toContain('dein Stand bleibt: 2 Einheiten');
    expect(preview.textContent).toContain('Kontrahenten-Verbindungen, Einwilligungen');
    await expectNoA11yViolations(view.container);
  });

  it('imports with settings only when requested and summarises the result', async () => {
    const { view, imports, component, toasts } = await setup();
    const show = vi.spyOn(toasts, 'show');
    await component.preview(file);
    view.fixture.detectChanges();

    fireEvent.click(screen.getByRole('switch', { name: /Einstellungen übernehmen/ }));
    fireEvent.click(screen.getByRole('button', { name: 'Importieren' }));

    await vi.waitFor(() => {
      view.fixture.detectChanges();
      expect(screen.getByTestId('settings-import-done').textContent).toContain(
        'Importiert: 12 Pläne',
      );
    });
    expect(imports.apply).toHaveBeenCalledWith(
      file,
      { includeSettings: true, weightUnit: undefined },
      expect.any(Function),
    );
    expect(show).toHaveBeenCalledWith('Import abgeschlossen.');
  });

  it('describes a LOCALlift backup and asks for the unit when it mentions pounds', async () => {
    const { view, imports, component } = await setup();
    imports.preview.mockResolvedValue(
      summary({
        format: 'localift',
        settingsInFile: false,
        settingsApplicable: false,
        source: {
          version: 1,
          missing: ['settings', 'nutrition'],
          libraryExercises: 120,
          weightUnit: 'lb',
          weightUnitQuestion: true,
          notices: ['nutrition-utc-date'],
        },
      }),
    );
    await component.preview(file);
    view.fixture.detectChanges();

    expect(
      screen.getByTestId('settings-import-source').textContent?.replace(/\s+/g, ' '),
    ).toContain('LOCALlift-Sicherung (Fassung 1). 120 Übungen werden der Bibliothek zugeordnet.');
    expect(screen.getByTestId('settings-import-missing').textContent).toContain(
      'Einstellungen, Ernährung',
    );
    expect(screen.getByTestId('settings-import-notice-nutrition-utc-date').textContent).toContain(
      'UTC',
    );
    const pounds = screen.getByRole('radio', { name: 'lb' });
    expect(pounds.getAttribute('aria-checked')).toBe('true');
    await expectNoA11yViolations(view.container);

    // Eine andere Einheit rechnet die Vorschau neu (bei einem zweiten Import hängt „schon vorhanden“ davon ab)
    const first = imports.preview.mock.calls.length;
    imports.preview.mockImplementationOnce(async (_file: Blob, options: ImportOptions) =>
      summary({
        format: 'localift',
        source: {
          version: 1,
          missing: ['settings', 'nutrition'],
          libraryExercises: 120,
          weightUnit: options.weightUnit ?? 'lb',
          weightUnitQuestion: true,
          notices: [],
        },
      }),
    );
    fireEvent.click(screen.getByRole('radio', { name: 'kg' }));
    await vi.waitFor(() => expect(imports.preview).toHaveBeenCalledTimes(first + 1));
    expect(imports.preview).toHaveBeenLastCalledWith(
      file,
      { includeSettings: false, weightUnit: 'kg' },
      expect.any(Function),
    );
    view.fixture.detectChanges();
    await vi.waitFor(() =>
      expect(screen.getByRole('radio', { name: 'kg' }).getAttribute('aria-checked')).toBe('true'),
    );
    fireEvent.click(screen.getByRole('button', { name: 'Importieren' }));
    await vi.waitFor(() =>
      expect(imports.apply).toHaveBeenCalledWith(
        file,
        { includeSettings: false, weightUnit: 'kg' },
        expect.any(Function),
      ),
    );
  });

  it('cannot import when nothing would be taken over', async () => {
    const { view, imports, component } = await setup();
    imports.preview.mockResolvedValue(
      summary({
        settingsInFile: false,
        settingsApplicable: false,
        plans: { ...none, existing: 3 },
        workouts: none,
        exercises: none,
        nutritionDays: none,
      }),
    );
    await component.preview(file);
    view.fixture.detectChanges();

    expect(screen.getByTestId('settings-import-preview').textContent).toContain('nichts Neues');
    expect(screen.getByRole('button', { name: 'Importieren' }).hasAttribute('disabled')).toBe(true);
  });

  it('offers no settings switch when the own settings stay', async () => {
    const { view, imports, component } = await setup();
    imports.preview.mockResolvedValue(
      summary({
        settingsApplicable: false,
        plans: none,
        workouts: none,
        exercises: none,
        nutritionDays: none,
      }),
    );
    await component.preview(file);
    view.fixture.detectChanges();

    expect(screen.queryByRole('switch', { name: /Einstellungen übernehmen/ })).toBeNull();
    expect(screen.getByTestId('settings-import-settings-kept').textContent).toContain(
      'schon eigene gespeichert',
    );
    expect(screen.getByRole('button', { name: 'Importieren' }).hasAttribute('disabled')).toBe(true);
  });

  it('explains rejected files', async () => {
    const { view, imports, component } = await setup();
    imports.preview.mockRejectedValue(
      new HttpErrorResponse({
        status: 413,
        error: { errorKey: 'error.import.tooLarge', maxBytes: 50 * 1024 * 1024 },
      }),
    );
    await component.preview(file);
    view.fixture.detectChanges();

    expect(screen.getByRole('alert').textContent).toContain('höchstens 50 MB');
    expect(screen.getByRole('button', { name: 'Datei wählen' })).toBeTruthy();
  });

  it('blocks the import when the connection drops after the preview', async () => {
    const { view, component } = await setup();
    await component.preview(file);
    view.fixture.detectChanges();
    const online = TestBed.inject(ConnectivityService).online as ReturnType<typeof signal<boolean>>;
    online.set(false);
    view.fixture.detectChanges();

    expect(screen.getByRole('button', { name: 'Importieren' }).hasAttribute('disabled')).toBe(true);
    expect(screen.getByText('Importieren geht nur mit Verbindung.')).toBeTruthy();
  });

  it('is disabled and explained without a connection', async () => {
    const { view } = await setup(false);
    view.fixture.detectChanges();

    expect(screen.getByRole('button', { name: 'Datei wählen' }).hasAttribute('disabled')).toBe(
      true,
    );
    expect(screen.getByText('Importieren geht nur mit Verbindung.')).toBeTruthy();
  });
});
