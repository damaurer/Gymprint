import { type Page } from '@playwright/test';

import { expect, expectAccessible, signInOtherPerson, signedIn, test } from './fixtures';
import { SCREENS } from './screens';

/**
 * Barrierefreiheit über die ganze App (#127, ADR 0100, docs/qualitaet/barrierefreiheit.md). Jede Screen-ID mit
 * Route besucht dieser Test direkt; die übrigen prüfen die Fachtests aus `screens.ts`.
 */

const SIGNED_IN = [...new Set(SCREENS.filter((s) => s.path && !s.signedOut).map((s) => s.path!))];
const SIGNED_OUT = [...new Set(SCREENS.filter((s) => s.path && s.signedOut).map((s) => s.path!))];

async function open(page: Page, path: string): Promise<void> {
  await page.goto(path);
  await expect(page.locator('h1').first()).toBeVisible();
  // Nachgeladene Bereiche und Übersetzungen abwarten
  await page.waitForLoadState('networkidle');
}

/** Verdoppelt alle Schrift-Tokens `--gp-text-*` (200 % Text). */
async function doubleText(page: Page): Promise<void> {
  // Über das CSSOM statt eines Stil-Elements, das die CSP der App (zu Recht) blockiert
  await page.evaluate(() => {
    const root = document.documentElement;
    const names = new Set<string>();
    for (const sheet of [...document.styleSheets]) {
      let rules: CSSRuleList;
      try {
        rules = sheet.cssRules;
      } catch {
        continue;
      }
      const visit = (list: CSSRuleList) => {
        for (const rule of [...list]) {
          if (rule instanceof CSSStyleRule) {
            for (const name of [...rule.style]) if (name.startsWith('--gp-text-')) names.add(name);
          }
          if ('cssRules' in rule) visit((rule as CSSGroupingRule).cssRules);
        }
      };
      visit(rules);
    }
    const computed = getComputedStyle(root);
    for (const name of names) {
      const value = computed.getPropertyValue(name);
      root.style.setProperty(
        name,
        value.replace(/(\d+(?:\.\d+)?)px/, (_, size: string) => `${Number(size) * 2}px`),
      );
    }
  });
}

/**
 * Umbruch statt Bildlauf, wie beim Vergrößern im Browser: 320 CSS-Pixel (WCAG 1.4.10, 1280 px bei 400 %) und
 * 200 % Text bei 640 CSS-Pixeln (WCAG 1.4.4, 1280 px bei 200 %; alle Schrift-Tokens `--gp-text-*` doppelt so
 * groß). Kein waagerechter Bildlauf der Seite und kein abgeschnittener Text (außer bewusst gekürzt mit „…“).
 * Waagerecht scrollende Leisten (Chips) sind erlaubt, solange die Seite selbst nicht scrollt.
 */
async function expectReflow(page: Page, path: string, width: 320 | 640): Promise<void> {
  await page.setViewportSize({ width, height: 700 });
  await open(page, path);
  if (width === 640) await doubleText(page);
  const result = await page.evaluate(() => {
    const root = document.documentElement;
    const clipped: string[] = [];
    for (const element of document.querySelectorAll<HTMLElement>('main *, header *, nav *')) {
      const style = getComputedStyle(element);
      if (element.offsetParent === null || !element.textContent?.trim()) continue;
      // Nur für Screenreader (gp-sr-only): absichtlich unsichtbar, kein Inhaltsverlust
      if (element.closest('.gp-sr-only') || element.getBoundingClientRect().width <= 1) continue;
      if (element.children.length > 0) continue;
      const hidden = ['hidden', 'clip'].includes(style.overflowX);
      if (
        hidden &&
        element.scrollWidth > element.clientWidth + 1 &&
        style.textOverflow !== 'ellipsis'
      ) {
        clipped.push(
          `${element.tagName.toLowerCase()}.${element.className}: ${element.textContent.trim().slice(0, 40)}`,
        );
      }
    }
    return { overflow: root.scrollWidth - root.clientWidth, clipped };
  });
  expect(result.overflow, `${path}: waagerechter Bildlauf`).toBeLessThanOrEqual(0);
  expect(result.clipped, `${path}: abgeschnitten`).toEqual([]);
}

/**
 * Fokus nicht verdeckt (WCAG 2.4.11): Jedes Element, das per Tab den Fokus bekommt, ist wenigstens teilweise
 * zu sehen und nicht ganz unter Kopfzeile, Aktionsleiste, schwebendem Knopf oder Bottom-Navigation.
 */
async function expectFocusVisible(page: Page, path: string, steps = 40): Promise<void> {
  const hidden: string[] = [];
  for (let i = 0; i < steps; i++) {
    await page.keyboard.press('Tab');
    const problem = await page.evaluate(() => {
      const element = document.activeElement as HTMLElement | null;
      if (!element || element === document.body) return null;
      const rect = element.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) return null;
      // Mitte und vier Punkte nahe den Ecken; verdeckt heißt: keiner davon ist zu sehen (Stufe AA)
      const points = [
        [0.5, 0.5],
        [0.1, 0.1],
        [0.9, 0.1],
        [0.1, 0.9],
        [0.9, 0.9],
      ].map(([fx, fy]) => [
        Math.min(Math.max(rect.left + rect.width * fx, 0), window.innerWidth - 1),
        Math.min(Math.max(rect.top + rect.height * fy, 0), window.innerHeight - 1),
      ]);
      let top: Element | null = null;
      const visible = points.some(([x, y]) => {
        top = document.elementFromPoint(x, y);
        return !!top && (element === top || element.contains(top) || top.contains(element));
      });
      const cover = top as Element | null;
      return visible
        ? null
        : `${element.getAttribute('aria-label') ?? element.textContent?.trim().slice(0, 40)} unter ${cover?.tagName.toLowerCase()}.${cover?.getAttribute('class')}`;
    });
    if (problem) hidden.push(problem);
  }
  expect(hidden, `${path}: verdeckter Fokus`).toEqual([]);
}

test.describe('Jede Screen-ID mit Route', () => {
  test.describe('angemeldet', () => {
    test.use(signedIn);
    for (const path of SIGNED_IN) {
      test(`${path}: axe hell und dunkel, Fokus sichtbar`, async ({ page }) => {
        await open(page, path);
        await expectAccessible(page);
        await expectFocusVisible(page, path);
      });
    }
  });

  test.describe('ohne Anmeldung', () => {
    for (const path of SIGNED_OUT) {
      test(`${path}: axe hell und dunkel, Fokus sichtbar`, async ({ page }) => {
        await open(page, path);
        await expectAccessible(page);
        await expectFocusVisible(page, path, 10);
      });
    }
  });
});

test.describe('320 px und 200 % Text', () => {
  test.skip(
    ({ browserName, isMobile }) => browserName !== 'chromium' || isMobile,
    'einmal je Route genügt: Desktop-Chromium',
  );
  test.use(signedIn);

  for (const width of [320, 640] as const) {
    const label = width === 320 ? '320 px' : '200 % Text';
    for (const path of SIGNED_IN) {
      test(`${path} bei ${label} ohne waagerechten Bildlauf und ohne Verlust`, async ({ page }) => {
        await expectReflow(page, path, width);
      });
    }

    test(`/welcome bei ${label} ohne waagerechten Bildlauf und ohne Verlust`, async ({
      browser,
    }) => {
      const context = await browser.newContext();
      const page = await context.newPage();
      await expectReflow(page, '/welcome', width);
      await context.close();
    });
  }
});

test.describe('Tastatur', () => {
  test.use(signedIn);

  test('„Zum Inhalt springen“ ist der erste Tab-Halt und führt in den Inhalt', async ({ page }) => {
    await open(page, '/plans');
    await page.keyboard.press('Tab');
    const skip = page.getByRole('link', { name: 'Zum Inhalt springen' });
    await expect(skip).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(page.locator('#main')).toBeFocused();
  });

  test('Escape schließt die Übersicht, der Fokus kehrt zum Auslöser zurück', async ({ page }) => {
    await open(page, '/settings');
    const trigger = page.getByRole('button', { name: 'Tastaturkürzel anzeigen' });
    await trigger.focus();
    await page.keyboard.press('Enter');
    const dialog = page.getByRole('dialog', { name: 'Tastaturkürzel' });
    await expect(dialog).toBeVisible();
    // Alle Bereiche aus dem Katalog, auch die des Trainings
    await expect(dialog.getByRole('heading', { name: 'Training' })).toBeVisible();
    await expectAccessible(page);
    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
    await expect(trigger).toBeFocused();
  });
});

test.describe('Einzeltasten-Kürzel (WCAG 2.1.4)', () => {
  test('lassen sich abschalten; synchronisiert, Strg-Kürzel und Einstellungen bleiben', async ({
    browser,
  }) => {
    // Eigene Person, damit der Schalter keine anderen Tests trifft
    const { context, page } = await signInOtherPerson(browser);
    await page.goto('/plans');
    await expect(page.locator('h1').first()).toBeVisible();
    await page.keyboard.press('/');
    await expect(page).toHaveURL(/\/exercises$/);

    await page.goto('/settings');
    const toggle = page.getByRole('switch', { name: 'Einzeltasten-Kürzel' });
    await expect(toggle).toBeChecked();
    await toggle.click();
    await expect(toggle).not.toBeChecked();

    await page.goto('/plans');
    await expect(page.locator('h1').first()).toBeVisible();
    await page.keyboard.press('/');
    await page.keyboard.press('Shift+?');
    await expect(page).toHaveURL(/\/plans$/);
    await expect(page.getByRole('dialog', { name: 'Tastaturkürzel' })).toHaveCount(0);

    // Die Übersicht bleibt über die Einstellungen erreichbar und nennt den Schalter
    await page.goto('/settings');
    await page.getByRole('button', { name: 'Tastaturkürzel anzeigen' }).click();
    await expect(page.getByTestId('single-keys-off')).toBeVisible();
    await page.keyboard.press('Escape');

    // Auf einem zweiten Gerät derselben Person gilt der Schalter nach dem Abgleich ebenfalls
    const second = await context
      .browser()!
      .newContext({ storageState: await context.storageState() });
    const other = await second.newPage();
    await other.goto('/settings');
    await expect(other.getByRole('switch', { name: 'Einzeltasten-Kürzel' })).not.toBeChecked({
      timeout: 15_000,
    });
    await second.close();
    await context.close();
  });
});

test.describe('Bewegung reduzieren', () => {
  test.use(signedIn);

  for (const path of ['/', '/coach', '/settings']) {
    test(`${path}: keine endlos laufende Animation bei reduzierter Bewegung`, async ({ page }) => {
      await page.emulateMedia({ reducedMotion: 'reduce' });
      await open(page, path);
      const running = await page.evaluate(() =>
        document
          .getAnimations()
          .filter(
            (animation) =>
              animation.playState === 'running' &&
              animation.effect?.getComputedTiming().iterations === Infinity,
          )
          .map((animation) => (animation as CSSAnimation).animationName ?? 'animation'),
      );
      expect(running).toEqual([]);
    });
  }

  test('ohne Systemeinstellung: Animationen über 5 s nur mit Schalter in den Einstellungen', async ({
    page,
  }) => {
    await open(page, '/');
    // Lichteffekte laufen, solange die Einstellung sie erlaubt; „Bewegung reduzieren“ hält sie an
    await page.evaluate(() => document.documentElement.setAttribute('data-motion', 'reduce'));
    const running = await page.evaluate(
      () =>
        document
          .getAnimations()
          .filter(
            (animation) =>
              animation.playState === 'running' &&
              animation.effect?.getComputedTiming().iterations === Infinity,
          ).length,
    );
    expect(running).toBe(0);
  });
});
