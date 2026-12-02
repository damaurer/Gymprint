// Kontrasttest der Design-Tokens (#32, NFA-07): läuft mit `pnpm test:tokens` im Maven-Build und in der CI.
// Die Paare bilden die Verwendung aus dem Artboard „Tokens“ ab. Ein neues Text- oder Flächen-Token
// gehört hier mit seinem Hintergrund dazu.
// Bewusst nicht geprüfte Paare (helles action, notice, ai-working, chart-*) begründet ADR 0007.
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { loadThemes, ratio } from './contrast.mjs';

const BACKGROUNDS = ['ground', 'surface', 'surface-alt'];

/** [Vordergrund, Hintergründe, Mindestkontrast, Begründung] */
const PAIRS = [
  // Text 4,5:1 (WCAG 1.4.3)
  [['text', 'text-secondary', 'text-muted'], BACKGROUNDS, 4.5, 'Text'],
  [['action-text', 'ai-text', 'notice-text', 'error-text'], BACKGROUNDS, 4.5, 'farbiger Text'],
  [['text', 'text-secondary'], ['control'], 4.5, 'Text auf Bedienflächen'],
  [['on-action'], ['action', 'notice'], 4.5, 'Text auf Aktions- und Hinweisfläche'],
  [['action-text'], ['action-tint/surface'], 4.5, 'Text auf getönter Fläche'],
  [['ai-text'], ['ai-tint/surface'], 4.5, 'KI-Text auf getönter Fläche'],
  [['notice-text'], ['notice-tint/surface'], 4.5, 'Hinweis auf getönter Fläche'],
  // QR-Code zum Verbinden: Lesbarkeit für Kameras und Text auf der ausgeblendeten Fläche (#117)
  [['code-module'], ['code-surface'], 7, 'QR-Module'],
  [['code-hidden-text'], ['code-hidden'], 4.5, 'Text auf ausgeblendetem Code'],
  // Große Schrift, Symbole und Bedienelemente 3:1 (WCAG 1.4.3, 1.4.11)
  [['ai', 'error'], ['ground', 'surface'], 3, 'Symbole, Rahmen und Flächen'],
  // Fokusring (outline in styles/_base.scss) 3:1 gegen jeden Grund, auch auf Bedienflächen (WCAG 2.4.13, #127)
  [['action-text'], [...BACKGROUNDS, 'control'], 3, 'Fokusring'],
  [['ai-text', 'notice-text', 'error-text'], ['control'], 4.5, 'farbiger Text auf Bedienflächen'],
  // Kennzahlen im Training 7:1 (docs/04 §2)
  [['text-strong'], ['ground', 'surface'], 7, 'Kennzahlen im Training'],
];

const { dark, light, overrides } = loadThemes();

for (const [theme, tokens] of Object.entries({ dark, light })) {
  describe(`Kontraste im Design ${theme}`, () => {
    for (const [foregrounds, backgrounds, minimum, purpose] of PAIRS) {
      for (const foreground of foregrounds) {
        for (const background of backgrounds) {
          it(`${foreground} auf ${background} erreicht ${minimum}:1 (${purpose})`, () => {
            const actual = ratio(tokens, foreground, background);
            assert.ok(actual >= minimum, `${actual.toFixed(2)}:1 statt mindestens ${minimum}:1`);
          });
        }
      }
    }
  });
}

describe('Token-Quelle', () => {
  it('kennt im hellen Design kein Token, das im dunklen fehlt', () => {
    // Sonst setzt [data-theme='dark'] den Wert nicht zurück (dunkles Mixin muss vollständig sein).
    assert.deepEqual(Object.keys(overrides).filter((name) => !(name in dark)), []);
  });

  it('erkennt einen zu schwachen Kontrast', () => {
    const weak = { 'color-text': '#777777', 'color-ground': '#888888' };
    assert.ok(ratio(weak, 'text', 'ground') < 1.5);
  });
});
