import { MarkdownBlock, MarkdownInline, parseMarkdown } from '../../shared/markdown/markdown';

/** Längste Ansage am Stück; manche Browser brechen längere Texte ab (Chromium nach rund 15 s). */
const MAX_PART = 200;

/**
 * Text einer fertigen Antwort zum Vorlesen (FA-ONB-17, #114): Markdown ohne Zeichen, Links nur mit ihrem Text,
 * Codeblöcke ausgelassen, Listenpunkte und Tabellenzeilen als eigene Sätze.
 */
export function speakableText(markdown: string): string {
  const sentences: string[] = [];
  for (const block of parseMarkdown(markdown, 'coach')) sentences.push(...blockText(block));
  return sentences
    .map((sentence) => sentence.replace(/\s+/g, ' ').trim())
    .filter((sentence) => sentence.length > 0)
    .map((sentence) => (/[.!?:;…]$/.test(sentence) ? sentence : `${sentence}.`))
    .join(' ');
}

/** Teilt einen Text an Satzgrenzen in Stücke von höchstens rund 200 Zeichen. */
export function speechParts(text: string): string[] {
  const sentences = text.match(/[^.!?…]+[.!?…]*\s*/g) ?? [];
  const parts: string[] = [];
  let current = '';
  for (const sentence of sentences) {
    if (current && current.length + sentence.length > MAX_PART) {
      parts.push(current.trim());
      current = '';
    }
    current += sentence;
  }
  if (current.trim()) parts.push(current.trim());
  return parts;
}

function blockText(block: MarkdownBlock): string[] {
  switch (block.kind) {
    case 'heading':
    case 'paragraph':
      return [inlineText(block.children)];
    case 'list':
      return block.items.map(inlineText);
    case 'table':
      return [block.head, ...block.rows].map((row) => row.map(inlineText).join(', '));
    case 'code':
    case 'rule':
      return [];
  }
}

function inlineText(nodes: readonly MarkdownInline[]): string {
  return nodes
    .map((node) => {
      switch (node.kind) {
        case 'text':
        case 'code':
          return node.text;
        case 'strong':
        case 'em':
        case 'link':
          return inlineText(node.children);
      }
    })
    .join('');
}
