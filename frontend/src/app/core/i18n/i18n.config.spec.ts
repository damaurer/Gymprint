import { detectLanguage } from './i18n.config';

describe('detectLanguage', () => {
  it('uses a supported browser language', () => {
    expect(detectLanguage('en-US')).toBe('en');
    expect(detectLanguage('de-AT')).toBe('de');
  });

  it('falls back to German', () => {
    expect(detectLanguage('fr-FR')).toBe('de');
    expect(detectLanguage(undefined)).toBe('de');
  });
});
