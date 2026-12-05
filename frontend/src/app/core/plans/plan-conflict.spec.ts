import { ApplicationInitStatus } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { TranslateService } from '@ngx-translate/core';

import { libraryExercise } from '../../../testing/exercises';
import { provideTestTranslations } from '../../../testing/translations';
import { ExerciseLibraryService } from '../exercises/exercise-library.service';
import { CONFLICT_PRESENTERS } from '../offline/conflict-presenter';
import { PLAN_ENTITY } from './plan';

describe('planConflictPresenter', () => {
  it('shows both plan versions readably for the conflict sheet', async () => {
    TestBed.configureTestingModule({
      providers: [
        provideTestTranslations(),
        {
          provide: ExerciseLibraryService,
          useValue: { exercises: () => [libraryExercise({ id: 'squat' })] },
        },
      ],
    });
    await TestBed.inject(ApplicationInitStatus).donePromise;
    TestBed.inject(TranslateService).use('de');
    const presenter = TestBed.inject(CONFLICT_PRESENTERS).find(
      (item) => item.entity === PLAN_ENTITY,
    )!;

    expect(presenter.label('exercises')).toBe('Übungen');
    expect(presenter.display('tags', ['strength', 'legs'])).toBe('Kraft, Beine');
    expect(presenter.display('origin', 'ai_plan')).toBe('KI Plan');
    expect(
      presenter.display('exercises', [
        { id: 'a', exerciseId: 'squat', sets: [{}, {}, {}] },
        { id: 'b', exerciseId: 'missing', sets: [{}] },
      ]),
    ).toBe('Kniebeuge · Sätze: 3\nUnbekannte Übung · Sätze: 1');
    expect(presenter.display('description', null)).toBe('–');
    TestBed.resetTestingModule();
  });
});
