import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { REJECTION_REASONS, type RejectionReason } from '../../core/program/proposal-review';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { Field, Input } from '../../shared/ui/form/field';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

const SHEET_STYLES = `
  .form {
    display: grid;
    gap: var(--gp-space-4);
  }
  .title {
    margin: 0;
    font: var(--gp-text-title-l);
    color: var(--gp-color-text-strong);
  }
  .text {
    margin: 0;
    font: var(--gp-text-body-m);
    color: var(--gp-color-text);
    white-space: pre-line;
  }
  .hint {
    margin: 0;
    font: var(--gp-text-body-s);
    color: var(--gp-color-text-secondary);
  }
  .chips {
    display: flex;
    flex-wrap: wrap;
    gap: var(--gp-space-2);
    margin: 0;
    padding: 0;
    border: 0;
  }
  .legend {
    margin-bottom: var(--gp-space-2);
    font: var(--gp-text-label);
    letter-spacing: var(--gp-tracking-label);
    text-transform: uppercase;
    color: var(--gp-color-text-secondary);
  }
  .actions {
    display: grid;
    gap: var(--gp-space-2);
  }
  textarea {
    min-height: 96px;
  }
`;

/** Ganze Erklärung eines Vorschlags (docs/04 §5.16 Punkt 2) als Bottom Sheet. */
@Component({
  selector: 'gp-proposal-explanation-sheet',
  imports: [Button, TranslatePipe],
  template: `
    <div class="form">
      <h2 class="title">{{ 'programProposal.review.explanationTitle' | translate }}</h2>
      <p class="text" data-testid="proposal-explanation-full">{{ text }}</p>
      <div class="actions">
        <button gpButton="secondary" type="button" (click)="ref.close()">
          {{ 'programProposal.review.close' | translate }}
        </button>
      </div>
    </div>
  `,
  styles: SHEET_STYLES,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ProposalExplanationSheet {
  protected readonly text = inject<string>(SHEET_DATA);
  protected readonly ref = inject<SheetRef<void>>(SheetRef);
}

/** Antwort von `PlanAblehnen`: Gründe und Freitext, beides freiwillig. */
export interface RejectChoice {
  readonly reasons: readonly RejectionReason[];
  readonly text: string;
}

/** Sheet `PlanAblehnen` (#108): Gründe als Chips, Freitext; das bisherige Programm bleibt. */
@Component({
  selector: 'gp-proposal-reject-sheet',
  imports: [Button, Chip, Field, Input, TranslatePipe],
  template: `
    <form class="form" novalidate (submit)="$event.preventDefault(); confirm()">
      <h2 class="title">{{ 'programProposal.reject.title' | translate }}</h2>
      <p class="hint">{{ 'programProposal.reject.text' | translate }}</p>
      <fieldset class="chips" data-testid="proposal-reject-reasons">
        <legend class="legend">{{ 'programProposal.reject.reasons' | translate }}</legend>
        @for (reason of reasons; track reason) {
          <button
            gpChip
            type="button"
            [selected]="chosen().has(reason)"
            [attr.data-reason]="reason"
            (click)="toggle(reason)"
          >
            {{ 'programProposal.rejectReason.' + reason | translate }}
          </button>
        }
      </fieldset>
      <gp-field [label]="'programProposal.reject.note' | translate">
        <textarea
          gpInput
          maxlength="500"
          data-testid="proposal-reject-text"
          [value]="text()"
          (input)="text.set($any($event.target).value)"
        ></textarea>
      </gp-field>
      <div class="actions">
        <button gpButton="danger" type="submit" data-testid="proposal-reject-confirm">
          {{ 'programProposal.reject.confirm' | translate }}
        </button>
        <button gpButton="secondary" type="button" (click)="ref.close()">
          {{ 'programProposal.review.cancel' | translate }}
        </button>
      </div>
    </form>
  `,
  styles: SHEET_STYLES,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ProposalRejectSheet {
  protected readonly ref = inject<SheetRef<RejectChoice>>(SheetRef);
  protected readonly reasons = REJECTION_REASONS;
  protected readonly chosen = signal<ReadonlySet<RejectionReason>>(new Set());
  protected readonly text = signal('');

  protected toggle(reason: RejectionReason): void {
    const next = new Set(this.chosen());
    if (next.has(reason)) next.delete(reason);
    else next.add(reason);
    this.chosen.set(next);
  }

  protected confirm(): void {
    this.ref.close({
      reasons: REJECTION_REASONS.filter((reason) => this.chosen().has(reason)),
      text: this.text(),
    });
  }
}

/** „Rückfrage stellen“ (FA-PROG-13): Wunsch an den Trainer; das Mikrofon folgt mit #114. */
@Component({
  selector: 'gp-proposal-ask-sheet',
  imports: [Button, Field, Input, TranslatePipe],
  template: `
    <form class="form" novalidate (submit)="$event.preventDefault(); confirm()">
      <h2 class="title">{{ 'programProposal.ask.title' | translate }}</h2>
      <p class="hint">{{ 'programProposal.ask.text' | translate }}</p>
      <gp-field [label]="'programProposal.ask.label' | translate">
        <textarea
          gpInput
          maxlength="500"
          data-testid="proposal-ask-text"
          [placeholder]="'programProposal.ask.placeholder' | translate"
          [value]="text()"
          (input)="text.set($any($event.target).value)"
        ></textarea>
      </gp-field>
      <div class="actions">
        <button
          gpButton="primary"
          type="submit"
          data-testid="proposal-ask-confirm"
          [disabled]="text().trim().length === 0"
        >
          {{ 'programProposal.ask.confirm' | translate }}
        </button>
        <button gpButton="secondary" type="button" (click)="ref.close()">
          {{ 'programProposal.review.cancel' | translate }}
        </button>
      </div>
    </form>
  `,
  styles: SHEET_STYLES,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ProposalAskSheet {
  protected readonly ref = inject<SheetRef<string>>(SheetRef);
  protected readonly text = signal('');

  protected confirm(): void {
    const text = this.text().trim();
    if (text) this.ref.close(text);
  }
}
