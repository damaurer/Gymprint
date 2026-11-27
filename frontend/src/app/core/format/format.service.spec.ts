import { TestBed } from '@angular/core/testing';

import { provideTestTranslations } from '../../../testing/translations';
import { PreferencesService } from '../preferences/preferences.service';
import { FormatService } from './format.service';

/** ICU setzt je Einheit mal ein normales, mal ein geschütztes Leerzeichen. */
const plain = (text: string) => text.replace(/[\u00a0\u202f]/g, ' ');

describe('FormatService', () => {
  let format: FormatService;
  const now = new Date('2026-11-12T12:00:00Z');

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({ providers: [provideTestTranslations()] });
    format = TestBed.inject(FormatService);
  });

  function inLanguage(lang: 'de' | 'en') {
    TestBed.inject(PreferencesService).language.set(lang);
    TestBed.tick();
  }

  it.each([
    ['de', '18.640', '82,5 kg', '181,9 lb'],
    ['en', '18,640', '82.5 kg', '181.9 lb'],
  ] as const)('formats numbers and weights in %s', (lang, volume, kg, lb) => {
    inLanguage(lang);
    expect(format.number(18640)).toBe(volume);
    expect(format.weight(82.5)).toBe(kg);
    expect(format.weight(82.5, 'lb')).toBe(lb);
    expect(format.weight(80)).toBe('80 kg');
  });

  it.each([
    ['de', '2.500 kcal', '112,5 g', '750 ml', '1,5 l'],
    ['en', '2,500 kcal', '112.5 g', '750 mL', '1.5 L'],
  ] as const)('formats nutrition values in %s (#93)', (lang, kcal, grams, ml, liters) => {
    inLanguage(lang);
    expect(plain(format.kcal(2500))).toBe(kcal);
    expect(plain(format.grams(112.5))).toBe(grams);
    expect(plain(format.water(750))).toBe(ml);
    expect(plain(format.water(1500))).toBe(liters);
  });

  it('follows the chosen weight unit immediately', () => {
    inLanguage('de');
    TestBed.inject(PreferencesService).weightUnit.set('lb');
    expect(format.weight(100)).toBe('220,5 lb');
  });

  it('formats durations the same in both languages', () => {
    for (const lang of ['de', 'en'] as const) {
      inLanguage(lang);
      expect(format.duration(45)).toBe('45 s');
      expect(format.duration(330)).toBe('5:30');
      expect(format.duration(3930)).toBe('1:05:30');
      expect(format.duration(-3)).toBe('0 s');
      expect(format.clock(5.9)).toBe('0:05');
      expect(format.clock(1421)).toBe('23:41');
      expect(format.clock(3930)).toBe('1:05:30');
    }
  });

  it.each([
    ['de', '850 m', '5,2 km', '12,0 km'],
    ['en', '850 m', '5.2 km', '12.0 km'],
  ] as const)('formats distances in %s', (lang, short, long, round) => {
    inLanguage(lang);
    expect(format.distance(850)).toBe(short);
    expect(format.distance(5240)).toBe(long);
    expect(format.distance(11_990)).toBe(round);
    expect(format.distance(999.6)).toBe(lang === 'de' ? '1,0 km' : '1.0 km');
  });

  it.each([
    ['de', 'vor 12 Min.', 'gestern', 'in 3 Std.', '5. Nov.'],
    ['en', '12 min. ago', 'yesterday', 'in 3 hr.', 'Nov 5'],
  ] as const)('formats relative times in %s', (lang, minutes, day, hours, date) => {
    inLanguage(lang);
    expect(format.relative(new Date(now.getTime() - 12 * 60_000), now)).toBe(minutes);
    expect(format.relative(new Date(now.getTime() - 86_400_000), now)).toBe(day);
    expect(format.relative(new Date(now.getTime() + 3 * 3_600_000), now)).toBe(hours);
    expect(format.relative(new Date('2026-11-05T12:00:00Z'), now)).toBe(date);
  });

  it.each([
    ['de', 'Donnerstag, 12. November', '12. November 2026', 'Do'],
    ['en', 'Thursday, November 12', 'November 12, 2026', 'Thu'],
  ] as const)('formats dates and weekdays in %s', (lang, long, year, weekday) => {
    inLanguage(lang);
    expect(format.date(now, 'long')).toBe(long);
    expect(format.date(now, 'year')).toBe(year);
    expect(format.date(now, 'weekday')).toBe(weekday);
  });
});
