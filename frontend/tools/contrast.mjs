// Liest die Farb-Tokens beider Designs aus src/styles/tokens.scss und berechnet Kontraste nach WCAG 2.2.
import { readFileSync } from 'node:fs';

const TOKENS = new URL('../src/styles/tokens.scss', import.meta.url);

function mixinBody(source, name) {
  const start = source.indexOf(`@mixin ${name} {`);
  if (start < 0) throw new Error(`Mixin ${name} fehlt in tokens.scss`);
  let depth = 0;
  for (let i = source.indexOf('{', start); i < source.length; i++) {
    if (source[i] === '{') depth++;
    if (source[i] === '}' && --depth === 0) return source.slice(start, i);
  }
  throw new Error(`Mixin ${name} ist nicht geschlossen`);
}

function declarations(body) {
  const result = {};
  for (const match of body.matchAll(/--gp-([\w-]+)\s*:\s*([^;]+);/g)) {
    result[match[1]] = match[2].trim();
  }
  return result;
}

/** Tokens je Design; hell übernimmt alles, was es nicht selbst setzt, aus dunkel. */
export function loadThemes(source = readFileSync(TOKENS, 'utf8')) {
  const dark = declarations(mixinBody(source, 'dark-theme'));
  const overrides = declarations(mixinBody(source, 'light-theme'));
  return { dark, light: { ...dark, ...overrides }, overrides };
}

export function parseColor(value) {
  const hex = value.match(/^#([0-9a-f]{6})$/i);
  if (hex) {
    const n = parseInt(hex[1], 16);
    return { r: (n >> 16) & 255, g: (n >> 8) & 255, b: n & 255, a: 1 };
  }
  const rgba = value.match(/^rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*(?:,\s*([\d.]+)\s*)?\)$/);
  if (rgba) {
    return { r: +rgba[1], g: +rgba[2], b: +rgba[3], a: rgba[4] === undefined ? 1 : +rgba[4] };
  }
  throw new Error(`Unbekanntes Farbformat: ${value}`);
}

/** Legt eine halbtransparente Farbe über einen deckenden Hintergrund. */
export function over(top, bottom) {
  const mix = (t, b) => t * top.a + b * (1 - top.a);
  return { r: mix(top.r, bottom.r), g: mix(top.g, bottom.g), b: mix(top.b, bottom.b), a: 1 };
}

function luminance({ r, g, b }) {
  const channel = (c) => {
    const s = c / 255;
    return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}

export function contrast(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

/**
 * Hintergrund als Token oder als „Tönung über Fläche“ (z. B. 'ai-tint/surface').
 * Vordergrund und Hintergrund werden aufgelöst, Transparenz über den Hintergrund gelegt.
 */
export function ratio(tokens, foreground, background) {
  const [tint, base] = background.split('/');
  const backgroundColor = base
    ? over(parseColor(tokens[`color-${tint}`]), parseColor(tokens[`color-${base}`]))
    : parseColor(tokens[`color-${background}`]);
  const foregroundColor = over(parseColor(tokens[`color-${foreground}`]), backgroundColor);
  return contrast(foregroundColor, backgroundColor);
}
