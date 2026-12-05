import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { Router } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import type { Gym } from '../../core/gyms/gym';
import { type GymTemplate as Template, localized } from '../../core/gyms/equipment-catalog';
import { EquipmentCatalogService } from '../../core/gyms/equipment-catalog.service';
import { BackStackService } from '../../core/navigation/back-stack.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { SourceSheet, type SourceSheetData } from './source-sheet';

/**
 * Vorlage wählen (#135, Schritt 3 von 4, nur ohne Hersteller; FA-GYM-07, FA-GYM-30): die Vorlagen des Gerätekatalogs als
 * große Auswahlkarten (typisches Fitnessstudio, kleines Studio, Homegym), dazu „Als Kopie eines anderen Gyms starten“
 * aus dem MVP und „Ohne Vorlage“. Die Vorlagen kommen aus dem Spiegel des Katalogs und gehen auch offline.
 */
@Component({
  selector: 'gp-gym-template',
  imports: [Button, Icon, TranslatePipe],
  template: `
    <p class="step">{{ 'gyms.new.step' | translate: { step: 3, total: 4 } }}</p>
    <h2 class="title">{{ 'gyms.template.title' | translate }}</h2>
    <p class="sub">{{ 'gyms.template.text' | translate }}</p>
    <ul class="cards" data-testid="templates">
      @for (template of templates(); track template.id) {
        <li>
          <button
            type="button"
            class="card"
            [attr.data-testid]="'template-' + template.id"
            (click)="choose(template)"
          >
            <span class="name">{{ name(template) }}</span>
            <span class="text">{{ description(template) }}</span>
            <span class="count">
              {{ 'gyms.template.types' | translate: { count: template.items.length } }}
            </span>
          </button>
        </li>
      } @empty {
        <li class="sub" role="note">{{ 'gyms.template.unavailable' | translate }}</li>
      }
    </ul>
    <div class="more">
      <button gpButton="secondary" type="button" data-testid="gym-copy" (click)="copy()">
        <gp-icon name="copy" />{{ 'gyms.new.copy' | translate }}
      </button>
      <button gpButton="text" type="button" data-testid="template-none" (click)="none()">
        {{ 'gyms.template.none' | translate }}
      </button>
    </div>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
      max-width: 48rem;
    }

    .step {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .sub,
    .text,
    .count {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .cards {
      display: grid;
      gap: var(--gp-space-3);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    @media (min-width: 600px) {
      .cards {
        grid-template-columns: repeat(auto-fill, minmax(14rem, 1fr));
      }
    }

    .card {
      display: grid;
      gap: var(--gp-space-1);
      width: 100%;
      height: 100%;
      min-height: 6rem;
      padding: var(--gp-space-4);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
      color: var(--gp-color-text);
      text-align: start;
      cursor: pointer;
    }

    .card:hover {
      border-color: var(--gp-color-action);
    }

    .name {
      font: var(--gp-text-title-m);
    }

    .more {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-3);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GymTemplate {
  private readonly catalog = inject(EquipmentCatalogService);
  private readonly sheets = inject(SheetService);
  private readonly backStack = inject(BackStackService);
  private readonly router = inject(Router);
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);

  /** Routenparameter. */
  readonly id = input.required<string>();

  protected readonly templates = computed(() => this.catalog.catalog()?.templates ?? []);

  protected name(template: Template): string {
    return localized(template.nameDe, template.nameEn, this.format.language());
  }

  protected description(template: Template): string {
    return localized(template.descriptionDe, template.descriptionEn, this.format.language());
  }

  protected async choose(template: Template): Promise<void> {
    await this.router.navigate(['/gyms', this.id(), 'stock'], {
      queryParams: { template: template.id },
    });
  }

  protected async copy(): Promise<void> {
    const chosen = await this.sheets.open<Gym, SourceSheetData>(SourceSheet, {
      label: this.translate.instant('gyms.copy.title') as string,
      data: { excludeId: this.id() },
    }).result;
    if (!chosen) return;
    await this.backStack.beforeNavigation();
    await this.router.navigate(['/gyms', this.id(), 'copy', chosen.id]);
  }

  protected async none(): Promise<void> {
    await this.router.navigate(['/gyms', this.id(), 'setup']);
  }
}
