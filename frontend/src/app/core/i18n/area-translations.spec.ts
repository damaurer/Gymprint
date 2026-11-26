import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { TranslateService } from '@ngx-translate/core';

import { AreaTranslationLoader } from './area-translations';
import { provideI18n } from './i18n.config';

describe('AreaTranslationLoader', () => {
  let http: HttpTestingController;
  let translate: TranslateService;
  let loader: AreaTranslationLoader;

  const base = (lang: string) => ({ nav: { home: `home-${lang}` } });
  const area = (lang: string) => ({ settings: { title: `settings-${lang}` } });

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), provideI18n()],
    });
    http = TestBed.inject(HttpTestingController);
    translate = TestBed.inject(TranslateService);
    loader = TestBed.inject(AreaTranslationLoader);
  });

  afterEach(() => http.verify());

  function expectBoth(lang: string) {
    expect(translate.instant('nav.home')).toBe(`home-${lang}`);
    expect(translate.instant('settings.title')).toBe(`settings-${lang}`);
  }

  it('adds an area to a language that is already loaded', async () => {
    http.expectOne('/i18n/de.json').flush(base('de'));
    const registered = loader.register('settings', translate);
    http.expectOne('/i18n/settings/de.json').flush(area('de'));
    await registered;
    expectBoth('de');
  });

  // Direkteinstieg auf /settings: Der Bereich meldet sich, während die Grunddatei noch lädt.
  it('keeps the area when the base file arrives after it', async () => {
    const base$ = http.expectOne('/i18n/de.json');
    const registered = loader.register('settings', translate);
    http.expectOne('/i18n/settings/de.json').flush(area('de'));
    await registered;
    base$.flush(base('de'));
    expectBoth('de');
  });

  it('keeps the area when the base file arrives before it', async () => {
    const base$ = http.expectOne('/i18n/de.json');
    const registered = loader.register('settings', translate);
    base$.flush(base('de'));
    http.expectOne('/i18n/settings/de.json').flush(area('de'));
    await registered;
    expectBoth('de');
  });

  it('includes the area in a language switch that was already under way', async () => {
    http.expectOne('/i18n/de.json').flush(base('de'));
    translate.use('en');
    const en$ = http.expectOne('/i18n/en.json');
    const registered = loader.register('settings', translate);
    http.expectOne('/i18n/settings/de.json').flush(area('de'));
    http.expectOne('/i18n/settings/en.json').flush(area('en'));
    await registered;
    en$.flush(base('en'));
    expectBoth('en');
  });

  it('loads registered areas with every later language', async () => {
    http.expectOne('/i18n/de.json').flush(base('de'));
    const registered = loader.register('settings', translate);
    http.expectOne('/i18n/settings/de.json').flush(area('de'));
    await registered;
    translate.use('en');
    http.expectOne('/i18n/en.json').flush(base('en'));
    http.expectOne('/i18n/settings/en.json').flush(area('en'));
    expectBoth('en');
  });

  it('tries a missing area file again with the next language', async () => {
    http.expectOne('/i18n/de.json').flush(base('de'));
    const registered = loader.register('settings', translate);
    http
      .expectOne('/i18n/settings/de.json')
      .flush(null, { status: 504, statusText: 'Gateway Timeout' });
    await registered;
    expect(translate.instant('settings.title')).toBe('settings.title');
    translate.use('en');
    http.expectOne('/i18n/en.json').flush(base('en'));
    http.expectOne('/i18n/settings/en.json').flush(area('en'));
    expectBoth('en');
  });

  it('lets a second route wait for the same area instead of passing early', async () => {
    http.expectOne('/i18n/de.json').flush(base('de'));
    let secondDone = false;
    const first = loader.register('settings', translate);
    const second = loader.register('settings', translate).then(() => (secondDone = true));
    await Promise.resolve();
    expect(secondDone).toBe(false);
    http.expectOne('/i18n/settings/de.json').flush(area('de'));
    await Promise.all([first, second]);
    expectBoth('de');
  });
});
