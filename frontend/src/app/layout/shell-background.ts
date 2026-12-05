import { Injector, effect, runInInjectionContext, untracked } from '@angular/core';

import { AccountService } from '../core/auth/account.service';
import { CoachService } from '../core/coach/coach.service';
import { ExerciseProposalService } from '../core/coach/exercise-proposal.service';
import { CurrentGymService } from '../core/gyms/current-gym.service';
import { ProgramService } from '../core/program/program.service';
import { RivalOverviewService } from '../core/rivals/rival-overview.service';
import { RivalReactionService } from '../core/rivals/rival-reaction.service';
import { RivalService } from '../core/rivals/rival.service';

/** Grund der gelben KI-Schaltfläche bei offenem Planvorschlag (#108). */
export const PROGRAM_PROPOSAL_ACTION = 'program-proposal';

/**
 * Hintergrundaufgaben des Rahmens (#278, ADR 0114): aktuelles Gym, KI-Store, Kontrahenten, offene Vorschläge. Sie
 * zeigen beim Start nichts, das für das erste Bild nötig ist; `Shell` lädt diese Datei deshalb erst nach der ersten Seite
 * (`FirstRenderService`) nach. So gehören die Fachdienste (Training, Programm, Trainer, Kontrahenten, Gyms) nicht
 * mehr zum main-Bundle, und ihre Startarbeit fällt nicht auf den Weg zum ersten Bild.
 */
export function startShellBackground(injector: Injector): void {
  runInInjectionContext(injector, () => {
    // Aktuelles Gym (#86): mit Zustimmung einmal beim Öffnen bestimmen, im Hintergrund (auch offline; die
    // Bestimmung wartet auf die Datenbank der Person)
    const currentGym = injector.get(CurrentGymService);
    injector
      .get(AccountService)
      .ensureLoaded()
      .catch(() => undefined)
      .finally(() => currentGym.start());
    // KI-Store (#101): laufende Antwort wieder aufnehmen, Zustand der KI-Schaltfläche, Toast
    const coach = injector.get(CoachService);
    coach.start();
    // Kontrahenten-Modus (#115): Eintrag in der Navigation nur bei eingeschaltetem Modus
    injector.get(RivalService).start();
    // Reaktionen (#119): Toast während des Trainings und Stand aus dem Service Worker
    injector.get(RivalReactionService).start();
    // Übersicht (#120): Kontrahenten laden, Punkt und Zähler „ungelesen“
    injector.get(RivalOverviewService).start();
    // Offene Übungsvorschläge des Trainers (#102) melden „Aktion nötig“
    injector.get(ExerciseProposalService);
    // Offener Planvorschlag (#108, FA-PROG-16): gelbe KI-Schaltfläche, bis entschieden ist
    const programs = injector.get(ProgramService);
    effect(() => {
      const open = programs.openProposal() !== null;
      untracked(() => {
        if (open)
          coach.requireAction(PROGRAM_PROPOSAL_ACTION, {
            reason: 'programProposal.action.reason',
            target: '/program/proposal',
          });
        else coach.resolveAction(PROGRAM_PROPOSAL_ACTION);
      });
    });
  });
}
