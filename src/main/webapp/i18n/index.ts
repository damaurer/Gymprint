/* eslint-disable @typescript-eslint/ban-ts-comment */
// @ts-nocheck
const angularLanguages = {
  de: async (): Promise<void> => import('@angular/common/locales/de'),
  en: async (): Promise<void> => import('@angular/common/locales/en'),
  // jhipster-needle-i18n-language-angular-loader - JHipster will add languages in this object
};

const languagesData = {
  de: async (): Promise<any> => import('i18n/de.json').catch(),
  en: async (): Promise<any> => import('i18n/en.json').catch(),
  // jhipster-needle-i18n-language-loader - JHipster will add languages in this object
};

export const loadLocale = (locale: keyof typeof angularLanguages): Promise<any> => {
  angularLanguages[locale]();
  return languagesData[locale]();
};
