import { Injectable, inject, signal } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import { ProgramService } from '../../core/program/program.service';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { ProgramProposalSheet, type ProposalSheetChoice } from './proposal-sheet';

/**
 * Ablauf „Programm erstellen lassen“ bzw. „Jetzt aktualisieren“ (#107): Gyms laden, im Bottom Sheet bestätigen,
 * anfordern; Fehler als Hinweis. Geteilt von Leerzustand, Dashboard und Aktualisierung im Programm.
 */
@Injectable({ providedIn: 'root' })
export class ProposalRequestFlow {
  private readonly programs = inject(ProgramService);
  private readonly sheets = inject(SheetService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);

  /** Läuft gerade eine Anforderung (Schaltflächen sperren). */
  readonly busy = signal(false);

  async start(source: 'initial' | 'manual'): Promise<boolean> {
    if (this.busy()) return false;
    this.busy.set(true);
    try {
      const gyms = await this.programs.proposalGyms();
      if (!gyms) {
        this.toasts.show(this.t('programProposal.error.offline'));
        return false;
      }
      const choice = await this.sheets.open<ProposalSheetChoice>(ProgramProposalSheet, {
        label: this.t('programProposal.sheet.title'),
        data: gyms,
      }).result;
      if (!choice) return false;
      const result = await this.programs.requestProposal({ ...choice, source });
      if ('error' in result) {
        this.toasts.show(this.t(`programProposal.error.${result.error}`));
        return false;
      }
      return true;
    } finally {
      this.busy.set(false);
    }
  }

  private t(key: string): string {
    return this.translate.instant(key) as string;
  }
}
