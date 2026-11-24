import { CdkDialogContainer, DialogRef } from '@angular/cdk/dialog';
import { CdkPortalOutlet } from '@angular/cdk/portal';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

/** Ab dieser Zugstrecke nach unten schließt das Sheet beim Loslassen (px). */
const SWIPE_CLOSE_DISTANCE = 96;

/**
 * Hülle für Sheets und Dialoge auf Basis des CDK-Dialogs (Fokusfalle, Fokus zurück, Esc, aria-modal).
 * Oben ein Griff: Antippen schließt, Ziehen nach unten schließt als Abkürzung. Ab Stufe L ist
 * dieselbe Hülle ein zentrierter Dialog (sheet.scss, SheetService).
 */
@Component({
  selector: 'gp-sheet-container',
  imports: [CdkPortalOutlet, TranslatePipe],
  template: `
    <button
      type="button"
      class="handle"
      [attr.aria-label]="'ui.sheet.close' | translate"
      (click)="onHandleClick()"
      (pointerdown)="dragStart($event)"
      (pointermove)="dragMove($event)"
      (pointerup)="dragEnd()"
      (pointercancel)="dragCancel()"
    >
      <span class="grip"></span>
    </button>
    <div class="content">
      <ng-template cdkPortalOutlet />
    </div>
  `,
  styleUrl: './sheet-container.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    class: 'gp-sheet',
    '[style.transform]': "offset() ? 'translateY(' + offset() + 'px)' : null",
    '[class.dragging]': 'dragging()',
  },
})
export class SheetContainer extends CdkDialogContainer {
  private readonly dialogRef = inject(DialogRef);
  protected readonly offset = signal(0);
  protected readonly dragging = signal(false);
  private dragOrigin: number | null = null;
  private dragged = false;

  protected onHandleClick(): void {
    if (this.dragged) {
      this.dragged = false;
      return;
    }
    this.dialogRef.close();
  }

  protected dragStart(event: PointerEvent): void {
    this.dragOrigin = event.clientY;
    this.dragging.set(true);
    this.dragged = false;
    (event.currentTarget as HTMLElement).setPointerCapture?.(event.pointerId);
  }

  protected dragMove(event: PointerEvent): void {
    if (this.dragOrigin === null) return;
    const distance = Math.max(0, event.clientY - this.dragOrigin);
    if (distance > 4) this.dragged = true;
    this.offset.set(distance);
  }

  protected dragEnd(): void {
    if (this.dragOrigin === null) return;
    const close = this.offset() >= SWIPE_CLOSE_DISTANCE;
    this.dragCancel();
    if (close) this.dialogRef.close();
  }

  protected dragCancel(): void {
    this.dragOrigin = null;
    this.dragging.set(false);
    this.offset.set(0);
  }
}
