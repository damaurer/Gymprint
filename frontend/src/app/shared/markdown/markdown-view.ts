import { NgTemplateOutlet } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
  numberAttribute,
} from '@angular/core';

import { MarkdownBlock, MarkdownInline, parseMarkdown } from './markdown';

/**
 * Gibt Markdown aus der Administration sicher aus (#45): Der Text wird zu einem Baum ({@link parseMarkdown}),
 * die Vorlage erzeugt daraus Elemente; HTML im Text bleibt sichtbarer Text. Links öffnen in einem neuen Tab mit
 * `rel="noopener noreferrer"`.
 *
 * `headingLevel` ist die Ebene für `#`: Auf einer Seite, deren Inhalt bei h2 beginnt, wird `#` zu h2 und `##` zu h3.
 */
@Component({
  selector: 'gp-markdown',
  imports: [NgTemplateOutlet],
  template: `
    @for (block of blocks(); track $index) {
      @switch (block.kind) {
        @case ('heading') {
          @switch (level(block)) {
            @case (1) {
              <h1>
                <ng-container *ngTemplateOutlet="inline; context: { $implicit: children(block) }" />
              </h1>
            }
            @case (2) {
              <h2>
                <ng-container *ngTemplateOutlet="inline; context: { $implicit: children(block) }" />
              </h2>
            }
            @case (3) {
              <h3>
                <ng-container *ngTemplateOutlet="inline; context: { $implicit: children(block) }" />
              </h3>
            }
            @case (4) {
              <h4>
                <ng-container *ngTemplateOutlet="inline; context: { $implicit: children(block) }" />
              </h4>
            }
            @case (5) {
              <h5>
                <ng-container *ngTemplateOutlet="inline; context: { $implicit: children(block) }" />
              </h5>
            }
            @default {
              <h6>
                <ng-container *ngTemplateOutlet="inline; context: { $implicit: children(block) }" />
              </h6>
            }
          }
        }
        @case ('paragraph') {
          <p>
            <ng-container *ngTemplateOutlet="inline; context: { $implicit: children(block) }" />
          </p>
        }
        @case ('list') {
          @if (ordered(block)) {
            <ol>
              @for (item of items(block); track $index) {
                <li><ng-container *ngTemplateOutlet="inline; context: { $implicit: item }" /></li>
              }
            </ol>
          } @else {
            <ul>
              @for (item of items(block); track $index) {
                <li><ng-container *ngTemplateOutlet="inline; context: { $implicit: item }" /></li>
              }
            </ul>
          }
        }
        @case ('rule') {
          <hr />
        }
      }
    }

    <ng-template #inline let-nodes>
      @for (node of asInline(nodes); track $index) {
        @switch (node.kind) {
          @case ('text') {
            {{ text(node) }}
          }
          @case ('code') {
            <code>{{ text(node) }}</code>
          }
          @case ('strong') {
            <strong
              ><ng-container *ngTemplateOutlet="inline; context: { $implicit: nested(node) }"
            /></strong>
          }
          @case ('em') {
            <em
              ><ng-container *ngTemplateOutlet="inline; context: { $implicit: nested(node) }"
            /></em>
          }
          @case ('link') {
            <a [href]="href(node)" target="_blank" rel="noopener noreferrer"
              ><ng-container *ngTemplateOutlet="inline; context: { $implicit: nested(node) }"
            /></a>
          }
        }
      }
    </ng-template>
  `,
  styles: `
    :host {
      display: block;
      max-width: 70ch;
    }

    :host > * + * {
      margin-top: var(--gp-space-3);
    }

    h1,
    h2,
    h3,
    h4,
    h5,
    h6 {
      margin-top: var(--gp-space-5);
      color: var(--gp-color-text-strong);
      font: var(--gp-text-title-m);
    }

    :host > :first-child {
      margin-top: 0;
    }

    :host > :first-child:is(h1, h2) {
      font: var(--gp-text-title-l);
    }

    ul,
    ol {
      display: grid;
      gap: var(--gp-space-1);
      padding-left: var(--gp-space-5);
    }

    ul {
      list-style: disc;
    }

    ol {
      list-style: decimal;
    }

    code {
      font-family: var(--gp-font-numeric);
    }

    a {
      color: var(--gp-color-action-text);
      text-decoration: underline;
    }

    hr {
      border: 0;
      border-top: 1px solid var(--gp-color-outline);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MarkdownView {
  readonly source = input.required<string>();
  readonly headingLevel = input(2, { transform: numberAttribute });

  protected readonly blocks = computed(() => parseMarkdown(this.source()));

  /** Ebene der Überschrift im Dokument, höchstens h6. */
  protected level(block: MarkdownBlock): number {
    return block.kind === 'heading' ? Math.min(6, this.headingLevel() + block.level - 1) : 0;
  }

  protected children(block: MarkdownBlock): readonly MarkdownInline[] {
    return block.kind === 'heading' || block.kind === 'paragraph' ? block.children : [];
  }

  protected ordered(block: MarkdownBlock): boolean {
    return block.kind === 'list' && block.ordered;
  }

  protected items(block: MarkdownBlock): readonly (readonly MarkdownInline[])[] {
    return block.kind === 'list' ? block.items : [];
  }

  protected asInline(nodes: unknown): readonly MarkdownInline[] {
    return nodes as readonly MarkdownInline[];
  }

  protected text(node: MarkdownInline): string {
    return node.kind === 'text' || node.kind === 'code' ? node.text : '';
  }

  protected nested(node: MarkdownInline): readonly MarkdownInline[] {
    return node.kind === 'strong' || node.kind === 'em' || node.kind === 'link'
      ? node.children
      : [];
  }

  protected href(node: MarkdownInline): string {
    return node.kind === 'link' ? node.href : '';
  }
}
