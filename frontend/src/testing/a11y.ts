import axe from 'axe-core';

/**
 * Prüft ein gerendertes Element mit axe (WCAG 2.2 A und AA). Kontraste prüft jsdom nicht;
 * dafür gibt es den Kontrasttest der Tokens (tools/contrast.test.mjs) und axe im E2E-Test (#39).
 */
export async function expectNoA11yViolations(element: Element): Promise<void> {
  const result = await axe.run(element, {
    runOnly: {
      type: 'tag',
      values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'],
    },
    rules: { 'color-contrast': { enabled: false }, region: { enabled: false } },
  });
  const violations = result.violations.map(
    (violation) => `${violation.id}: ${violation.nodes.map((node) => node.html).join(' | ')}`,
  );
  expect(violations, `axe: ${violations.join('; ')}`).toEqual([]);
}
