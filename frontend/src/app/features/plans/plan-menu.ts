import { DOCUMENT } from '@angular/common';
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { Router } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { PLAN_LIMITS } from '../../core/plans/plan';
import { PlanFileService } from '../../core/plans/plan-file.service';
import { PlanService } from '../../core/plans/plan.service';
import { Icon } from '../../shared/icon/icon';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { ShareSheet, type ShareSheetData } from './share-sheet';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface PlanMenuData {
  readonly id: string;
  readonly name: string;
}

/**
 * Bildschirm `PlanMenue` (#59, docs/04 §5.4): Aktionen eines Plans als Sheet, ab 900 px als Dialog. Bearbeiten,
 * Duplizieren, Teilen per Link (#62, mit Verwaltung der eigenen Links), Exportieren als Plandatei (#63) und Löschen
 * (mit Rückfrage, FA-PLAN-07) gehen offline.
 */
@Component({
  selector: 'gp-plan-menu',
  imports: [Icon, TranslatePipe],
  template: `
    <p class="eyebrow">{{ 'plans.menu.label' | translate }}</p>
    <h2 class="title">{{ data.name }}</h2>
    <ul class="actions" role="list">
      <li>
        <button class="action" type="button" data-testid="plan-menu-edit" (click)="edit()">
          <span class="icon"><gp-icon name="edit" /></span>
          {{ 'plans.menu.edit' | translate }}
        </button>
      </li>
      <li>
        <button
          class="action"
          type="button"
          data-testid="plan-menu-duplicate"
          (click)="duplicate()"
        >
          <span class="icon"><gp-icon name="copy" /></span>
          {{ 'plans.menu.duplicate' | translate }}
        </button>
      </li>
      <li>
        <button class="action" type="button" data-testid="plan-menu-share" (click)="share()">
          <span class="icon"><gp-icon name="share" /></span>
          {{ 'plans.menu.share' | translate }}
        </button>
      </li>
      <li>
        <button class="action" type="button" data-testid="plan-menu-export" (click)="export()">
          <span class="icon"><gp-icon name="download" /></span>
          {{ 'plans.menu.export' | translate }}
        </button>
      </li>
      <li>
        <button
          class="action danger"
          type="button"
          data-testid="plan-menu-delete"
          (click)="remove()"
        >
          <span class="icon"><gp-icon name="trash" /></span>
          {{ 'plans.menu.delete' | translate }}
        </button>
      </li>
    </ul>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-2);
    }

    .eyebrow {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .title {
      margin-bottom: var(--gp-space-2);
      font: var(--gp-text-title-l);
      overflow-wrap: anywhere;
    }

    .actions {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .action {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      width: 100%;
      min-height: var(--gp-touch-min);
      padding: var(--gp-space-2) var(--gp-space-3);
      border: 0;
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text);
      font: var(--gp-text-body);
      text-align: start;
      cursor: pointer;
    }

    .action:hover {
      background:
        linear-gradient(var(--gp-color-action-tint), var(--gp-color-action-tint)),
        var(--gp-color-surface-alt);
    }

    .icon {
      display: grid;
      place-items: center;
      width: 32px;
      height: 32px;
      border-radius: var(--gp-radius-s);
      background: var(--gp-color-surface);
      --gp-icon-size: 18px;
    }

    .danger {
      color: var(--gp-color-error-text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PlanMenu {
  protected readonly data = inject<PlanMenuData>(SHEET_DATA);
  private readonly ref = inject(SheetRef);
  private readonly plans = inject(PlanService);
  private readonly router = inject(Router);
  private readonly confirmService = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  private readonly sheets = inject(SheetService);
  private readonly files = inject(PlanFileService);
  private readonly document = inject(DOCUMENT);

  protected edit(): void {
    void this.router.navigate(['/plans', this.data.id]);
  }

  protected async duplicate(): Promise<void> {
    const name = this.text('plans.menu.copyName', { name: this.data.name }).slice(
      0,
      PLAN_LIMITS.name,
    );
    this.ref.close();
    await this.plans.duplicate(this.data.id, name);
    this.toasts.show(this.text('plans.menu.duplicated', { name }));
  }

  protected share(): void {
    this.ref.close();
    this.sheets.open<unknown, ShareSheetData>(ShareSheet, {
      label: this.text('plans.share.title'),
      data: { planId: this.data.id, name: this.data.name },
    });
  }

  /**
   * Plandatei über das Teilen-Menü des Geräts (Web Share API mit Datei), sonst als Download. Abbrechen im Teilen-Menü
   * lädt nichts herunter.
   */
  protected async export(): Promise<void> {
    this.ref.close();
    let file: File;
    try {
      file = await this.files.export(this.data.id);
    } catch {
      this.toasts.show(this.text('plans.menu.exportFailed'));
      return;
    }
    const navigator = this.document.defaultView?.navigator;
    if (navigator?.canShare?.({ files: [file] })) {
      try {
        await navigator.share({ files: [file], title: this.data.name });
      } catch {
        // Abgebrochen oder nicht erlaubt
      }
      return;
    }
    const url = URL.createObjectURL(file);
    const link = this.document.createElement('a');
    link.href = url;
    link.download = file.name;
    link.hidden = true;
    this.document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    this.toasts.show(this.text('plans.menu.exported', { file: file.name }));
  }

  protected async remove(): Promise<void> {
    this.ref.close();
    const confirmed = await this.confirmService.confirm({
      title: this.text('plans.menu.deleteTitle'),
      message: this.text('plans.menu.deleteMessage', { name: this.data.name }),
      confirmLabel: this.text('plans.menu.deleteConfirm'),
      danger: true,
    });
    if (!confirmed) return;
    await this.plans.remove(this.data.id);
    this.toasts.show(this.text('plans.menu.deleted'));
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
