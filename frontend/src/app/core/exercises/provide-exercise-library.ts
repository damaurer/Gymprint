import { EnvironmentProviders, inject, provideAppInitializer } from '@angular/core';

import { ExerciseLibraryService } from './exercise-library.service';

/** Spiegelt die Übungsbibliothek, sobald Datenbank und Verbindung da sind (#55); lädt nur bei neuer Version. */
export function provideExerciseLibrary(): EnvironmentProviders {
  return provideAppInitializer(() => inject(ExerciseLibraryService).start());
}
