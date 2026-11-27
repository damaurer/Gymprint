import { render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../testing/a11y';
import { parseInline, parseMarkdown } from './markdown';
import { MarkdownView } from './markdown-view';

describe('parseMarkdown', () => {
  it('reads headings, paragraphs, lists and rules', () => {
    const blocks = parseMarkdown(
      '# Titel\n\nErste Zeile\nzweite Zeile\n\n- eins\n- zwei\n  weiter\n\n1. a\n2. b\n\n---\n',
    );
    expect(blocks.map((block) => block.kind)).toEqual([
      'heading',
      'paragraph',
      'list',
      'list',
      'rule',
    ]);
    expect(blocks[1]).toEqual({
      kind: 'paragraph',
      children: [{ kind: 'text', text: 'Erste Zeile zweite Zeile' }],
    });
    expect(blocks[2]).toMatchObject({
      ordered: false,
      items: [[{ text: 'eins' }], [{ text: 'zwei weiter' }]],
    });
    expect(blocks[3]).toMatchObject({ ordered: true });
  });

  it('reads emphasis, code and safe links', () => {
    expect(parseInline('**fett** und *kursiv* mit `code`')).toEqual([
      { kind: 'strong', children: [{ kind: 'text', text: 'fett' }] },
      { kind: 'text', text: ' und ' },
      { kind: 'em', children: [{ kind: 'text', text: 'kursiv' }] },
      { kind: 'text', text: ' mit ' },
      { kind: 'code', text: 'code' },
    ]);
    expect(parseInline('[Hilfe](https://example.org/hilfe)')).toEqual([
      {
        kind: 'link',
        href: 'https://example.org/hilfe',
        internal: false,
        children: [{ kind: 'text', text: 'Hilfe' }],
      },
    ]);
    expect(parseInline('[Mail](mailto:datenschutz@example.org)')[0]).toMatchObject({
      kind: 'link',
    });
  });

  it('turns unsafe links into text and keeps snake_case and open markers', () => {
    expect(parseInline('[klick](javascript:alert(1))')).toEqual([
      { kind: 'text', text: 'klick' },
      { kind: 'text', text: ')' },
    ]);
    expect(parseInline('[seite](/settings)')).toEqual([{ kind: 'text', text: 'seite' }]);
    expect(parseInline('owner_id und user_profile')).toEqual([
      { kind: 'text', text: 'owner_id und user_profile' },
    ]);
    expect(parseInline('2 * 3 und **offen')).toEqual([{ kind: 'text', text: '2 * 3 und **offen' }]);
    expect(parseInline('\\*kein\\* Stern')).toEqual([{ kind: 'text', text: '*kein* Stern' }]);
  });
});

describe('parseMarkdown for the coach (#101)', () => {
  it('reads tables with a header and pads short rows', () => {
    const blocks = parseMarkdown(
      'Dein Plan:\n\n| Übung | Sätze |\n| --- | :---: |\n| **Bankdrücken** | 3 × 8 |\n| Rudern |\n\nViel Erfolg',
      'coach',
    );
    expect(blocks.map((block) => block.kind)).toEqual(['paragraph', 'table', 'paragraph']);
    expect(blocks[1]).toEqual({
      kind: 'table',
      head: [[{ kind: 'text', text: 'Übung' }], [{ kind: 'text', text: 'Sätze' }]],
      rows: [
        [
          [{ kind: 'strong', children: [{ kind: 'text', text: 'Bankdrücken' }] }],
          [{ kind: 'text', text: '3 × 8' }],
        ],
        [[{ kind: 'text', text: 'Rudern' }], []],
      ],
    });
  });

  it('keeps code blocks verbatim', () => {
    expect(parseMarkdown('```\n**nicht fett**\n<b>\n```\nDanach', 'coach')).toEqual([
      { kind: 'code', text: '**nicht fett**\n<b>' },
      { kind: 'paragraph', children: [{ kind: 'text', text: 'Danach' }] },
    ]);
  });

  it('allows only https and app routes and never loads images', () => {
    expect(parseInline('[Plan](/plans/abc-1)', 'coach')).toEqual([
      {
        kind: 'link',
        href: '/plans/abc-1',
        internal: true,
        children: [{ kind: 'text', text: 'Plan' }],
      },
    ]);
    expect(parseInline('[Info](https://example.org)', 'coach')[0]).toMatchObject({
      kind: 'link',
      internal: false,
    });
    for (const href of ['http://example.org', 'mailto:a@b.de', '//evil.example', '/a/../b'])
      expect(parseInline(`[x](${href})`, 'coach')).toEqual([{ kind: 'text', text: 'x' }]);
    expect(parseInline('![Bild](https://example.org/a.png) da', 'coach')).toEqual([
      { kind: 'text', text: 'Bild da' },
    ]);
  });
});

describe('MarkdownView', () => {
  it('renders elements without interpreting HTML', async () => {
    const { container } = await render(MarkdownView, {
      inputs: {
        source:
          '# Datenschutz\n\n## Speicherung\n\nText mit <img src=x onerror=alert(1)> und **fett**.\n\n- [Link](https://example.org)',
        headingLevel: 2,
      },
    });
    expect(screen.getByRole('heading', { level: 2, name: 'Datenschutz' })).toBeTruthy();
    expect(screen.getByRole('heading', { level: 3, name: 'Speicherung' })).toBeTruthy();
    expect(container.querySelector('img')).toBeNull();
    expect(screen.getByText(/<img src=x onerror=alert\(1\)>/)).toBeTruthy();
    const link = screen.getByRole('link', { name: 'Link' });
    expect(link.getAttribute('rel')).toBe('noopener noreferrer');
    expect(link.getAttribute('target')).toBe('_blank');
    await expectNoA11yViolations(container as HTMLElement);
  });
});
