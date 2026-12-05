import { TestBed } from '@angular/core/testing';
import { TranslateService } from '@ngx-translate/core';

import { provideTestTranslations } from '../../../testing/translations';
import { PreferencesService } from './preferences.service';

describe('PreferencesService', () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.removeAttribute('data-theme');
    TestBed.configureTestingModule({
      providers: [provideTestTranslations({ forceGerman: false })],
    });
  });

  it('applies language, unit and theme to the document right away', () => {
    const preferences = TestBed.inject(PreferencesService);
    preferences.language.set('en');
    preferences.theme.set('light');
    TestBed.tick();
    expect(document.documentElement.lang).toBe('en');
    expect(TestBed.inject(TranslateService).getCurrentLang()).toBe('en');
    expect(document.documentElement.getAttribute('data-theme')).toBe('light');

    preferences.theme.set('system');
    TestBed.tick();
    expect(document.documentElement.hasAttribute('data-theme')).toBe(false);
  });

  it('uses the stored language before the first change detection', () => {
    localStorage.setItem('gp.preferences', JSON.stringify({ language: 'en' }));
    TestBed.inject(PreferencesService);
    expect(TestBed.inject(TranslateService).getCurrentLang()).toBe('en');
    expect(document.documentElement.lang).toBe('en');
  });

  it('remembers the choice on this device', () => {
    const preferences = TestBed.inject(PreferencesService);
    preferences.weightUnit.set('lb');
    preferences.theme.set('dark');
    TestBed.tick();
    expect(JSON.parse(localStorage.getItem('gp.preferences') ?? '{}')).toEqual({
      language: preferences.language(),
      weightUnit: 'lb',
      theme: 'dark',
      reduceMotion: false,
      weekStart: 1,
    });
  });

  it('takes chosen values from the synchronised settings and keeps the rest', () => {
    const preferences = TestBed.inject(PreferencesService);
    preferences.language.set('en');
    preferences.applySynced({
      language: null,
      weightUnit: 'lb',
      theme: 'dark',
      reduceMotion: true,
      weekStart: 7,
    });
    TestBed.tick();
    expect(preferences.language()).toBe('en');
    expect(preferences.weightUnit()).toBe('lb');
    expect(preferences.weekStart()).toBe(7);
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark');
    expect(document.documentElement.getAttribute('data-motion')).toBe('reduce');

    preferences.applySynced({ reduceMotion: false, theme: null });
    TestBed.tick();
    expect(document.documentElement.hasAttribute('data-motion')).toBe(false);
    expect(preferences.theme()).toBe('dark');
  });

  it('starts from the stored choice and lets it win over account defaults', () => {
    localStorage.setItem(
      'gp.preferences',
      JSON.stringify({ language: 'en', weightUnit: 'lb', theme: 'bogus' }),
    );
    const preferences = TestBed.inject(PreferencesService);
    preferences.applyDefaults({ language: 'de', weightUnit: 'kg', theme: 'dark' });
    expect(preferences.language()).toBe('en');
    expect(preferences.weightUnit()).toBe('lb');
    expect(preferences.theme()).toBe('dark');
  });
});
