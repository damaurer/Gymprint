import { HttpClient } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { firstValueFrom } from 'rxjs';

import type { ExerciseSource } from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { NumberPipe } from '../../core/format/format.pipes';
import { EquipmentCatalogService } from '../../core/gyms/equipment-catalog.service';
import { LocalStore } from '../../core/offline/local-store.service';
import { Icon } from '../../shared/icon/icon';
import { Card } from '../../shared/ui/card/card';

/** Ablage der Quellen im Lese-Cache, damit die Seite auch offline vollständig ist. */
const SOURCES_CACHE_KEY = 'exercise-sources';
const SOURCES_CACHE_MS = 365 * 24 * 60 * 60_000;
/** Lizenzwert für eigenen Bestand in Datei und Datenbank. */
const OWN_LICENSE = 'eigen';

/** Lizenztexte der Lizenzen, die im Grundbestand und bei den Schriften vorkommen. */
const LICENSE_URLS: Readonly<Record<string, string>> = {
  'CC-BY-SA 4.0': 'https://creativecommons.org/licenses/by-sa/4.0/',
  'CC-BY-SA 3.0': 'https://creativecommons.org/licenses/by-sa/3.0/',
  CC0: 'https://creativecommons.org/publicdomain/zero/1.0/',
  'Unlicense (Public Domain)': 'https://unlicense.org/',
  OFL: 'https://openfontlicense.org/',
  'CC BY 4.0': 'https://creativecommons.org/licenses/by/4.0/',
};

/** Modell der Animationen (ADR 0118); Namensnennung nach CC BY 4.0 mit Link, Lizenz und Hinweis auf Änderungen. */
const ANIMATION_MODEL_URL = 'https://github.com/MervinR07/open-anatomy-3d';

/**
 * „Über Gymprint“ unter Einstellungen → Hilfe und Rechtliches (#55, E-55): Quellen und Lizenzen der Übungen mit
 * Anzahl je Lizenz (wger CC BY-SA mit Namensnennung, Urheber je Übung im Detail),
 * Herstellerdaten mit Namensnennung (#133), Animationen der Übungen (ADR 0118), Schriften und Symbole. Die Quellen
 * kommen vom Server und liegen danach im Lese-Cache, damit die Seite auch offline vollständig ist.
 */
@Component({
  selector: 'gp-about',
  imports: [Card, Icon, NumberPipe, TranslatePipe],
  template: `
    <div class="page">
      <p class="intro">{{ 'settings.about.intro' | translate }}</p>

      <section class="group" aria-labelledby="about-exercises">
        <h2 id="about-exercises" class="group-title">
          {{ 'settings.about.exercises' | translate }}
        </h2>
        <p class="hint">{{ 'settings.about.exercisesIntro' | translate }}</p>
        @if (sources(); as sources) {
          <ul class="sources" role="list" data-testid="about-sources">
            @for (source of sources; track source.source) {
              <li>
                <gp-card class="source">
                  <h3 class="name">{{ sourceName(source) }}</h3>
                  <p class="hint">{{ scope(source) }}</p>
                  <ul class="licenses" role="list">
                    @for (license of source.licenses; track license.license) {
                      <li>
                        @if (licenseUrl(license.license); as url) {
                          <a
                            [href]="url"
                            target="_blank"
                            rel="noopener"
                            [attr.aria-label]="
                              'settings.about.licenseLink' | translate: { license: license.license }
                            "
                            >{{ license.license }}</a
                          >
                        } @else {
                          {{ licenseName(license.license) | translate }}
                        }
                        ·
                        {{
                          license.exercises === 1
                            ? ('settings.about.countOne' | translate)
                            : ('settings.about.count'
                              | translate: { count: license.exercises | gpNumber })
                        }}
                      </li>
                    }
                  </ul>
                  @if (source.url) {
                    <a class="link" [href]="source.url" target="_blank" rel="noopener">
                      {{ 'settings.about.website' | translate: { name: sourceName(source) } }}
                      <gp-icon name="arrow-up" class="external" />
                      <span class="gp-sr-only">{{ 'settings.help.newWindow' | translate }}</span>
                    </a>
                  }
                </gp-card>
              </li>
            }
          </ul>
        } @else {
          <p class="hint" role="status">{{ 'settings.about.sourcesOffline' | translate }}</p>
        }
        @if (library.mirror(); as mirror) {
          <p class="hint">
            {{ 'settings.about.libraryVersion' | translate: { version: mirror.version } }}
          </p>
        }
      </section>

      <section class="group" aria-labelledby="about-animations">
        <h2 id="about-animations" class="group-title">
          {{ 'settings.about.animations' | translate }}
        </h2>
        <gp-card class="source" data-testid="about-animations">
          <p>{{ 'settings.about.animationsText' | translate }}</p>
          <a class="link" [href]="animationModelUrl" target="_blank" rel="noopener">
            {{ 'settings.about.animationsModel' | translate }}
            <gp-icon name="arrow-up" class="external" />
            <span class="gp-sr-only">{{ 'settings.help.newWindow' | translate }}</span>
          </a>
          <a class="link" [href]="ccByUrl" target="_blank" rel="noopener">
            {{ 'settings.about.licenseLink' | translate: { license: 'CC BY 4.0' } }}
            <gp-icon name="arrow-up" class="external" />
            <span class="gp-sr-only">{{ 'settings.help.newWindow' | translate }}</span>
          </a>
        </gp-card>
      </section>

      <section class="group" aria-labelledby="about-fonts">
        <h2 id="about-fonts" class="group-title">{{ 'settings.about.fonts' | translate }}</h2>
        <gp-card class="source">
          <ul class="licenses" role="list">
            <li>{{ 'settings.about.fontInter' | translate }}</li>
            <li>{{ 'settings.about.fontSpaceGrotesk' | translate }}</li>
          </ul>
          <p class="hint">{{ 'settings.about.fontsHint' | translate }}</p>
          <a class="link" [href]="oflUrl" target="_blank" rel="noopener">
            {{ 'settings.about.licenseLink' | translate: { license: 'SIL OFL 1.1' } }}
            <gp-icon name="arrow-up" class="external" />
            <span class="gp-sr-only">{{ 'settings.help.newWindow' | translate }}</span>
          </a>
        </gp-card>
      </section>

      @if (manufacturers().length > 0) {
        <section class="group" aria-labelledby="about-manufacturers">
          <h2 id="about-manufacturers" class="group-title">
            {{ 'settings.about.manufacturers' | translate }}
          </h2>
          <p class="hint">{{ 'settings.about.manufacturersIntro' | translate }}</p>
          <ul class="sources" role="list" data-testid="about-manufacturers">
            @for (source of manufacturers(); track source.id) {
              <li>
                <gp-card class="source">
                  <h3 class="name">{{ source.manufacturer }}</h3>
                  <p>{{ source.attribution }}</p>
                </gp-card>
              </li>
            }
          </ul>
        </section>
      }

      <section class="group" aria-labelledby="about-icons">
        <h2 id="about-icons" class="group-title">{{ 'settings.about.icons' | translate }}</h2>
        <gp-card>
          <p>{{ 'settings.about.iconsText' | translate }}</p>
        </gp-card>
      </section>
    </div>
  `,
  styles: `
    .page,
    .group,
    .sources {
      display: grid;
      gap: var(--gp-space-4);
    }

    .page {
      gap: var(--gp-space-6);
      max-width: 48rem;
    }

    .group-title {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .sources,
    .licenses {
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .source {
      display: grid;
      gap: var(--gp-space-2);
    }

    .name {
      font: var(--gp-text-title-m);
    }

    .hint {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .licenses {
      display: grid;
      gap: var(--gp-space-1);
    }

    a {
      color: var(--gp-color-action-text);
    }

    .link {
      display: inline-flex;
      align-items: center;
      gap: var(--gp-space-2);
      min-height: var(--gp-touch-min);
    }

    .external {
      transform: rotate(45deg);
      --gp-icon-size: 16px;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class About {
  private readonly http = inject(HttpClient);
  private readonly store = inject(LocalStore);
  private readonly translate = inject(TranslateService);
  protected readonly library = inject(ExerciseLibraryService);
  protected readonly sources = signal<ExerciseSource[] | null>(null);
  private readonly equipmentCatalog = inject(EquipmentCatalogService);
  /** Herstellerquellen mit Namensnennung aus dem Spiegel des Gerätekatalogs (#133, ADR 0105), auch offline. */
  protected readonly manufacturers = computed(() =>
    (this.equipmentCatalog.catalog()?.sources ?? []).filter((source) => !!source.attribution),
  );
  protected readonly oflUrl = LICENSE_URLS['OFL'];
  protected readonly ccByUrl = LICENSE_URLS['CC BY 4.0'];
  protected readonly animationModelUrl = ANIMATION_MODEL_URL;

  constructor() {
    this.load();
  }

  protected sourceName(source: ExerciseSource): string {
    const key = `exercises.source.${source.source}`;
    const name = this.translate.instant(key) as string;
    return name === key ? source.name : name;
  }

  protected scope(source: ExerciseSource): string {
    const key = `settings.about.scope.${source.source}`;
    const text = this.translate.instant(key) as string;
    return text === key ? '' : text;
  }

  protected licenseUrl(license: string): string | null {
    return LICENSE_URLS[license] ?? null;
  }

  protected licenseName(license: string): string {
    return license === OWN_LICENSE ? 'settings.about.ownLicense' : license;
  }

  private load(): void {
    // Stand vom letzten Mal sofort, der aktuelle vom Server ersetzt ihn; beides unabhängig voneinander
    void this.store
      .cached<ExerciseSource[]>(SOURCES_CACHE_KEY)
      .then((cached) => {
        if (cached && this.sources() === null) this.sources.set(cached);
      })
      .catch(() => undefined);
    firstValueFrom(this.http.get<ExerciseSource[]>('/api/exercises/sources')).then(
      (fresh) => {
        this.sources.set(fresh);
        void this.store.cache(SOURCES_CACHE_KEY, fresh, SOURCES_CACHE_MS).catch(() => undefined);
      },
      // Offline oder Fehler: Stand aus dem Cache bleibt, sonst der Hinweis
      () => undefined,
    );
  }
}
