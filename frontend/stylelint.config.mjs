/**
 * Stylelint (ADR 0007): feste Farbwerte nur in src/styles/tokens.scss, überall sonst Design-Tokens (--gp-*).
 * `pnpm lint:styles` prüft die SCSS-Dateien, tools/stylelint.test.mjs zusätzlich die Inline-Stile der Komponenten.
 */
export default {
  customSyntax: 'postcss-scss',
  ignoreFiles: ['src/styles/tokens.scss'],
  rules: {
    'color-no-hex': true,
    'color-named': 'never',
    'function-disallowed-list': [
      'rgb',
      'rgba',
      'hsl',
      'hsla',
      'hwb',
      'lab',
      'lch',
      'oklab',
      'oklch',
      'color',
    ],
  },
};
