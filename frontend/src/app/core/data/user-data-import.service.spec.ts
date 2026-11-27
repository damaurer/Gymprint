import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { SyncService } from '../offline/sync.service';
import {
  IMPORT_PREVIEW_URL,
  IMPORT_URL,
  type ImportSummary,
  UserDataImportService,
  importErrorOf,
  importParts,
} from './user-data-import.service';
import { UserDataService } from './user-data.service';
import { HttpErrorResponse } from '@angular/common/http';

const none = { created: 0, existing: 0, conflicts: 0 };
const result: ImportSummary = {
  format: 'gymprint',
  applied: true,
  settingsInFile: false,
  settingsApplicable: false,
  settingsIncluded: false,
  plans: { created: 2, existing: 0, conflicts: 0 },
  workouts: none,
  exercises: none,
  nutritionDays: { created: 0, existing: 4, conflicts: 0 },
  other: none,
  consents: 1,
  source: {
    version: 1,
    missing: [],
    libraryExercises: 0,
    weightUnit: 'kg',
    weightUnitQuestion: false,
    notices: [],
  },
  sections: [],
};

describe('UserDataImportService', () => {
  function setup() {
    const sync = { sync: vi.fn().mockResolvedValue(undefined) };
    const userData = { refreshMirror: vi.fn().mockResolvedValue(undefined) };
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: SyncService, useValue: sync },
        { provide: UserDataService, useValue: userData },
      ],
    });
    return {
      service: TestBed.inject(UserDataImportService),
      http: TestBed.inject(HttpTestingController),
      sync,
      userData,
    };
  }

  it('uploads the file for the preview without syncing', async () => {
    const { service, http, sync } = setup();
    const file = new Blob(['{}'], { type: 'application/json' });

    const preview = service.preview(file, { includeSettings: false });
    const request = http.expectOne((req) => req.url === IMPORT_PREVIEW_URL);
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toBe(file);
    expect(request.request.params.get('includeSettings')).toBe('false');
    expect(request.request.params.has('weightUnit')).toBe(false);
    request.flush({ ...result, applied: false });

    expect((await preview).applied).toBe(false);
    expect(sync.sync).not.toHaveBeenCalled();
  });

  it('imports and fetches the new data afterwards', async () => {
    const { service, http, sync, userData } = setup();

    const applied = service.apply(new Blob(['{}']), { includeSettings: true, weightUnit: 'lb' });
    const request = http.expectOne((req) => req.url === IMPORT_URL);
    expect(request.request.params.get('includeSettings')).toBe('true');
    expect(request.request.params.get('weightUnit')).toBe('lb');
    request.flush(result);

    expect((await applied).applied).toBe(true);
    expect(sync.sync).toHaveBeenCalled();
    expect(userData.refreshMirror).toHaveBeenCalledWith({ force: true });
  });

  it('lists only categories with a count', () => {
    expect(importParts(result, 'created')).toEqual([{ category: 'plans', count: 2 }]);
    expect(importParts(result, 'existing')).toEqual([{ category: 'nutritionDays', count: 4 }]);
    expect(importParts(result, 'conflicts')).toEqual([]);
  });

  it('turns server problems into translation keys', () => {
    expect(
      importErrorOf(
        new HttpErrorResponse({ status: 400, error: { errorKey: 'error.import.unknownFormat' } }),
      ).key,
    ).toBe('error.import.unknownFormat');
    expect(importErrorOf(new HttpErrorResponse({ status: 0 })).key).toBe('settings.import.offline');
    expect(importErrorOf(new Error('x')).key).toBe('settings.import.failed');
    expect(
      importErrorOf(
        new HttpErrorResponse({
          status: 413,
          error: { errorKey: 'error.import.tooLarge', maxBytes: 52_428_800 },
        }),
      ).params,
    ).toMatchObject({ maxMb: 50 });
  });
});
