import { TestBed } from '@angular/core/testing';
import { TranslateService, provideTranslateService } from '@ngx-translate/core';

import { ICON_NAMES } from '../../shared/icon/icon-names';
import { DesignSystem } from './design-system';

describe('DesignSystem', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [DesignSystem],
      providers: [provideTranslateService()],
    });
  });

  it('shows every token section once per theme', async () => {
    const fixture = TestBed.createComponent(DesignSystem);
    await fixture.whenStable();
    const element = fixture.nativeElement as HTMLElement;

    const panels = Array.from(element.querySelectorAll<HTMLElement>('[data-theme]'));
    expect(panels.map((panel) => panel.dataset['theme'])).toEqual(['dark', 'light']);
    for (const panel of panels) {
      expect(panel.querySelectorAll('.color').length).toBe(18);
      expect(panel.querySelectorAll('.type-sample').length).toBe(8);
      expect(panel.querySelectorAll('.radius').length).toBe(5);
      expect(panel.querySelector('.gp-ring')).not.toBeNull();
      expect(panel.querySelectorAll('.icons gp-icon').length).toBe(ICON_NAMES.length);
      expect(panel.querySelector('gp-logo')).not.toBeNull();
    }
  });

  it('uses only token values for swatches', async () => {
    const fixture = TestBed.createComponent(DesignSystem);
    await fixture.whenStable();
    const swatch = (fixture.nativeElement as HTMLElement).querySelector<HTMLElement>('.swatch');
    expect(swatch?.style.background).toBe('var(--gp-color-ground)');
  });

  it('takes every type sample from the translations', async () => {
    const translate = TestBed.inject(TranslateService);
    translate.setTranslation('en', { design: { sample: { 'text-metric-xl': '62.5' } } });
    translate.use('en');
    const fixture = TestBed.createComponent(DesignSystem);
    await fixture.whenStable();
    const sample = (fixture.nativeElement as HTMLElement).querySelector('.type-sample');
    expect(sample?.textContent?.trim()).toBe('62.5');
  });
});
