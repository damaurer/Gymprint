/**
 * Kleiner Markdown-Leser für Texte aus der Administration, z. B. die Datenschutzhinweise (#45), und für Antworten des
 * KI-Trainers (#101, docs/02 §3.7.8). Er kennt nur, was solche Texte brauchen: Überschriften, Absätze, Listen,
 * Tabellen, Codeblöcke, Trennlinien, fett, kursiv, Code und Links. HTML im Text bleibt Text, weil das Ergebnis ein
 * Baum ist, den die Vorlage von `gp-markdown` ausgibt; nichts davon läuft über `innerHTML`. Bilder werden zu ihrem
 * Alternativtext. Links je Herkunft ({@link MarkdownLinks}), alles andere wird zu Text.
 */

/**
 * Erlaubte Links: `external` (Administration) `https:`, `http:` und `mailto:`; `coach` (Antworten eines Sprachmodells)
 * nur `https:` und Routen der App (`/plans/…`), die im selben Tab öffnen.
 */
export type MarkdownLinks = 'external' | 'coach';

export type MarkdownInline =
  | { readonly kind: 'text'; readonly text: string }
  | { readonly kind: 'strong' | 'em'; readonly children: readonly MarkdownInline[] }
  | { readonly kind: 'code'; readonly text: string }
  | {
      readonly kind: 'link';
      readonly href: string;
      /** Route der App statt Adresse im Web. */
      readonly internal: boolean;
      readonly children: readonly MarkdownInline[];
    };

export type MarkdownBlock =
  | {
      readonly kind: 'heading';
      readonly level: number;
      readonly children: readonly MarkdownInline[];
    }
  | { readonly kind: 'paragraph'; readonly children: readonly MarkdownInline[] }
  | {
      readonly kind: 'list';
      readonly ordered: boolean;
      readonly items: readonly (readonly MarkdownInline[])[];
    }
  | {
      readonly kind: 'table';
      readonly head: readonly (readonly MarkdownInline[])[];
      readonly rows: readonly (readonly (readonly MarkdownInline[])[])[];
    }
  | { readonly kind: 'code'; readonly text: string }
  | { readonly kind: 'rule' };

const HEADING = /^(#{1,6})\s+(.*?)\s*#*\s*$/;
const BULLET = /^\s{0,3}[-*+]\s+(.*)$/;
const NUMBERED = /^\s{0,3}\d{1,9}[.)]\s+(.*)$/;
const RULE = /^\s{0,3}([-*_])(\s*\1){2,}\s*$/;
const SAFE_LINK = /^(https?:\/\/|mailto:)/i;
const HTTPS_LINK = /^https:\/\//i;
/** Route der App: ein Schrägstrich, dann Pfad ohne zweiten Schrägstrich am Anfang (kein `//host`). */
const APP_ROUTE = /^\/(?!\/)[\w\-./?=&%]*$/;
const FENCE = /^\s{0,3}(```|~~~)/;
const TABLE_ROW = /^\s*\|.*\|\s*$/;
const TABLE_DIVIDER = /^\s*\|(\s*:?-{3,}:?\s*\|)+\s*$/;

export function parseMarkdown(source: string, links: MarkdownLinks = 'external'): MarkdownBlock[] {
  const lines = source.replaceAll('\r\n', '\n').split('\n');
  const blocks: MarkdownBlock[] = [];
  let paragraph: string[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;
  const inline = (text: string) => parseInline(text, links);

  const flushParagraph = () => {
    if (paragraph.length) blocks.push({ kind: 'paragraph', children: inline(paragraph.join(' ')) });
    paragraph = [];
  };
  const flushList = () => {
    if (list) blocks.push({ kind: 'list', ordered: list.ordered, items: list.items.map(inline) });
    list = null;
  };

  for (let index = 0; index < lines.length; index++) {
    const line = lines[index];
    const fence = FENCE.exec(line);
    if (fence) {
      flushParagraph();
      flushList();
      const code: string[] = [];
      index++;
      while (index < lines.length && !lines[index].trimStart().startsWith(fence[1])) {
        code.push(lines[index]);
        index++;
      }
      blocks.push({ kind: 'code', text: code.join('\n') });
      continue;
    }
    if (TABLE_ROW.test(line) && TABLE_DIVIDER.test(lines[index + 1] ?? '')) {
      flushParagraph();
      flushList();
      const head = cells(line).map(inline);
      const rows: (readonly MarkdownInline[])[][] = [];
      index += 2;
      while (index < lines.length && TABLE_ROW.test(lines[index])) {
        const row = cells(lines[index]).map(inline);
        // Gleich viele Zellen wie die Kopfzeile: fehlende leer, überzählige weg
        rows.push(head.map((_, column) => row[column] ?? []));
        index++;
      }
      index--;
      blocks.push({ kind: 'table', head, rows });
      continue;
    }
    if (!line.trim()) {
      flushParagraph();
      flushList();
      continue;
    }
    const heading = HEADING.exec(line);
    if (heading) {
      flushParagraph();
      flushList();
      blocks.push({ kind: 'heading', level: heading[1].length, children: inline(heading[2]) });
      continue;
    }
    if (RULE.test(line)) {
      flushParagraph();
      flushList();
      blocks.push({ kind: 'rule' });
      continue;
    }
    const bullet = BULLET.exec(line);
    const numbered = bullet ? null : NUMBERED.exec(line);
    const item = bullet ?? numbered;
    if (item) {
      flushParagraph();
      const ordered = numbered !== null;
      if (list && list.ordered !== ordered) flushList();
      list ??= { ordered, items: [] };
      list.items.push(item[1].trim());
      continue;
    }
    if (list && /^\s+/.test(line)) {
      // Eingerückte Folgezeile gehört zum letzten Listenpunkt
      list.items[list.items.length - 1] += ` ${line.trim()}`;
      continue;
    }
    flushList();
    paragraph.push(line.trim());
  }
  flushParagraph();
  flushList();
  return blocks;
}

/** Zellen einer Tabellenzeile `| a | b |`; `\\|` bleibt ein Zeichen der Zelle. */
function cells(line: string): string[] {
  const inner = line.trim().slice(1, -1);
  const result: string[] = [];
  let cell = '';
  for (let i = 0; i < inner.length; i++) {
    if (inner[i] === '\\' && inner[i + 1] === '|') {
      cell += '|';
      i++;
    } else if (inner[i] === '|') {
      result.push(cell.trim());
      cell = '';
    } else cell += inner[i];
  }
  result.push(cell.trim());
  return result;
}

function allowed(href: string, links: MarkdownLinks): { internal: boolean } | null {
  if (links === 'external') return SAFE_LINK.test(href) ? { internal: false } : null;
  if (HTTPS_LINK.test(href)) return { internal: false };
  return APP_ROUTE.test(href) && !href.includes('..') ? { internal: true } : null;
}

/** Inline-Auszeichnung; nicht geschlossene Zeichen bleiben als Text stehen. */
export function parseInline(text: string, links: MarkdownLinks = 'external'): MarkdownInline[] {
  const nodes: MarkdownInline[] = [];
  let buffer = '';
  const flush = () => {
    if (buffer) nodes.push({ kind: 'text', text: buffer });
    buffer = '';
  };

  let i = 0;
  while (i < text.length) {
    const char = text[i];
    if (char === '\\' && i + 1 < text.length && /[\\`*_[\]()#+\-.!]/.test(text[i + 1])) {
      buffer += text[i + 1];
      i += 2;
      continue;
    }
    if (char === '`') {
      const end = text.indexOf('`', i + 1);
      if (end > i + 1) {
        flush();
        nodes.push({ kind: 'code', text: text.slice(i + 1, end) });
        i = end + 1;
        continue;
      }
    }
    if ((char === '*' || char === '_') && text[i + 1] === char) {
      const marker = char + char;
      const end = text.indexOf(marker, i + 2);
      if (end > i + 2) {
        flush();
        nodes.push({ kind: 'strong', children: parseInline(text.slice(i + 2, end), links) });
        i = end + 2;
        continue;
      }
    }
    if (char === '*' || char === '_') {
      const end = findClosing(text, char, i + 1);
      // `_` nur an Wortgrenzen, damit snake_case Text bleibt
      const boundary = char === '*' || !/\w/.test(text[i - 1] ?? '');
      if (end > i + 1 && boundary) {
        flush();
        nodes.push({ kind: 'em', children: parseInline(text.slice(i + 1, end), links) });
        i = end + 1;
        continue;
      }
    }
    if (char === '!' && text[i + 1] === '[') {
      // Bild: nur der Alternativtext, nichts wird geladen
      const image = readLink(text, i + 1);
      if (image) {
        buffer += image.label;
        i = image.end;
        continue;
      }
    }
    if (char === '[') {
      const link = readLink(text, i);
      if (link) {
        flush();
        const children = parseInline(link.label, links);
        const target = allowed(link.href, links);
        if (target)
          nodes.push({ kind: 'link', href: link.href, internal: target.internal, children });
        else nodes.push(...children);
        i = link.end;
        continue;
      }
    }
    buffer += char;
    i++;
  }
  flush();
  return nodes;
}

function findClosing(text: string, marker: string, from: number): number {
  for (let i = from; i < text.length; i++) {
    if (text[i] === '\\') {
      i++;
      continue;
    }
    if (text[i] === marker && text[i + 1] !== marker && text[i - 1] !== marker) return i;
  }
  return -1;
}

function readLink(
  text: string,
  start: number,
): { label: string; href: string; end: number } | null {
  const close = text.indexOf('](', start + 1);
  if (close < 0) return null;
  const end = text.indexOf(')', close + 2);
  if (end < 0) return null;
  const href = text.slice(close + 2, end).trim();
  if (!href || /\s/.test(href)) return null;
  return { label: text.slice(start + 1, close), href, end: end + 1 };
}
