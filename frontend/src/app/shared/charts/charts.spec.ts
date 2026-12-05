import { Component, signal } from '@angular/core';
import { fireEvent, render, screen, within } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { CalendarDay, ChartEvent, ChartSeries, RankItem } from './chart';
import { ChartBars } from './chart-bars';
import { ChartCalendar } from './chart-calendar';
import { ChartLine } from './chart-line';
import { ChartRank } from './chart-rank';

const WEEKS = ['KW 44', 'KW 45', 'KW 46', 'KW 47'];

@Component({
  imports: [ChartBars],
  template: `
    <gp-chart-bars
      label="Häufigkeit"
      summary="Vier Wochen, eine unter dem Ziel von drei Trainings"
      categoryLabel="Woche"
      [labels]="labels"
      [series]="series()"
      [target]="3"
      [current]="3"
      muteBelowTarget
    />
  `,
})
class BarsHost {
  readonly labels = WEEKS;
  readonly series = signal<readonly ChartSeries[]>([
    { key: 'count', label: 'Trainings', values: [3, 2, 4, 3] },
  ]);
}

@Component({
  imports: [ChartBars],
  template: `
    <gp-chart-bars
      label="Trainingszeit"
      summary="Trainingszeit je Woche"
      unit="min"
      [labels]="labels"
      [series]="series"
    />
  `,
})
class StackedHost {
  readonly labels = WEEKS.slice(0, 2);
  readonly series: readonly ChartSeries[] = [
    { key: 'strength', label: 'Kraft', values: [120, 90] },
    { key: 'interval', label: 'Intervall', values: [20, null] },
    { key: 'cardio', label: 'Ausdauer', values: [30, 45] },
  ];
}

@Component({
  imports: [ChartLine],
  template: `
    <gp-chart-line
      label="Fortschritt"
      summary="Bestes Gewicht steigt von 55 auf 62,5 Kilogramm"
      unit="kg"
      highlightLabel="Bestleistung"
      eventLabel="Programmwechsel"
      [labels]="labels"
      [series]="series"
      [events]="events"
    />
  `,
})
class LineHost {
  readonly labels = ['1. Sep.', '8. Sep.', '15. Sep.', '22. Sep.', '29. Sep.'];
  readonly series: readonly ChartSeries[] = [
    {
      key: 'best',
      label: 'Bestes Gewicht',
      values: [55, 57.5, null, 60, 62.5],
      highlights: [1, 4],
    },
  ];
  readonly events: readonly ChartEvent[] = [{ index: 3, label: 'Programm 2' }];
}

@Component({
  imports: [ChartRank],
  template: `<gp-chart-rank
    label="Muskelgruppen"
    summary="Sätze je Muskelgruppe"
    unit="Sätze"
    [items]="items"
  />`,
})
class RankHost {
  readonly items: readonly RankItem[] = [
    { key: 'legs', label: 'Beine', value: 4, hint: 'Seit drei Wochen wenig trainiert' },
    { key: 'chest', label: 'Brust', value: 24 },
    { key: 'back', label: 'Rücken', value: 18 },
  ];
}

@Component({
  imports: [ChartCalendar],
  template: `
    <gp-chart-calendar
      label="Kalender"
      summary="Zwölf Trainingstage im November"
      unit="min"
      from="2026-11-01"
      to="2026-11-30"
      [days]="days"
      (daySelect)="selected.set($event)"
    />
  `,
})
class CalendarHost {
  readonly days: readonly CalendarDay[] = [
    { date: '2026-11-02', value: 30 },
    { date: '2026-11-04', value: 120 },
    { date: '2026-11-04', value: 15 },
    { date: '2026-11-20', value: 60 },
  ];
  readonly selected = signal<string | null>(null);
}

@Component({
  imports: [ChartBars, ChartLine],
  template: `
    <gp-chart-bars
      label="Häufigkeit"
      summary="Wenige Trainings"
      [labels]="labels"
      [series]="counts"
    />
    <gp-chart-line
      label="Anteil"
      summary="Kleine Werte"
      [labels]="labels"
      [series]="shares"
      [height]="160"
      zero
    />
  `,
})
class SmallValuesHost {
  readonly labels = WEEKS;
  readonly counts: readonly ChartSeries[] = [
    { key: 'count', label: 'Trainings', values: [0, 1, 1, 0] },
  ];
  readonly shares: readonly ChartSeries[] = [
    { key: 'share', label: 'Anteil', values: [0.2, 0.9, 0.5, 0.7] },
  ];
}

const providers = [provideTestTranslations()];

function yTicks(chart: Element): string[] {
  // Achsenwerte stehen in der ersten Gruppe des SVG, die Beschriftung der waagerechten Achse in der letzten
  return [...chart.querySelectorAll('svg > g:first-of-type text.tick')].map(
    (tick) => tick.textContent?.trim() ?? '',
  );
}

function readout(container: Element): string {
  return container.querySelector('.readout')?.textContent?.trim() ?? '';
}

describe('chart components', () => {
  describe('ChartBars', () => {
    it('labels the chart with its summary and draws one bar per week, muted below the target', async () => {
      const { container } = await render(BarsHost, { providers });
      const chart = screen.getByRole('img', {
        name: 'Vier Wochen, eine unter dem Ziel von drei Trainings',
      });
      expect(chart.getAttribute('tabindex')).toBe('0');
      const bars = container.querySelectorAll('rect.bar');
      expect(bars).toHaveLength(4);
      expect([...bars].map((bar) => bar.classList.contains('muted'))).toEqual([
        false,
        true,
        false,
        false,
      ]);
      expect(bars[3].classList.contains('current')).toBe(true);
      expect(container.querySelector('line.target')).not.toBeNull();
      expect(container.querySelector('.target-label')?.textContent?.trim()).toBe('Ziel 3');
      await expectNoA11yViolations(container);
    });

    it('moves the selection with the arrow keys and shows the exact value as text', async () => {
      const { container } = await render(BarsHost, { providers });
      const chart = screen.getByRole('img');
      fireEvent.focus(chart);
      expect(readout(container)).toBe('KW 47: 3');
      fireEvent.keyDown(chart, { key: 'ArrowLeft' });
      fireEvent.keyDown(chart, { key: 'ArrowLeft' });
      expect(readout(container)).toBe('KW 45: 2 · unter dem Ziel');
      fireEvent.keyDown(chart, { key: 'Home' });
      expect(readout(container)).toBe('KW 44: 3');
      fireEvent.keyDown(chart, { key: 'ArrowLeft' });
      expect(readout(container)).toBe('KW 44: 3');
      fireEvent.keyDown(chart, { key: 'End' });
      expect(readout(container)).toBe('KW 47: 3');
      fireEvent.keyDown(chart, { key: 'Escape' });
      expect(readout(container)).toBe('');
    });

    it('selects the nearest bar on tap and while swiping', async () => {
      const { container } = await render(BarsHost, { providers });
      const chart = screen.getByRole('img');
      chart.getBoundingClientRect = () => ({ left: 0, top: 0, right: 320, bottom: 160 }) as DOMRect;
      const bars = [...container.querySelectorAll('rect.bar')].map(
        (bar) => Number(bar.getAttribute('x')) + Number(bar.getAttribute('width')) / 2,
      );
      fireEvent.pointerDown(chart, { clientX: bars[1], pointerType: 'touch' });
      expect(readout(container)).toBe('KW 45: 2 · unter dem Ziel');
      fireEvent.pointerMove(chart, { clientX: bars[2] + 3, pointerType: 'touch' });
      expect(readout(container)).toBe('KW 46: 4');
      fireEvent.pointerUp(chart);
      fireEvent.pointerMove(chart, { clientX: bars[0], pointerType: 'touch' });
      expect(readout(container)).toBe('KW 46: 4');
    });

    it('shows the same data as a table', async () => {
      await render(BarsHost, { providers });
      fireEvent.click(screen.getByRole('button', { name: 'Als Tabelle' }));
      const list = screen.getByRole('list', { name: 'Häufigkeit' });
      expect(
        within(list)
          .getAllByRole('listitem')
          .map((item) => item.textContent?.replace(/\s+/g, ' ').trim()),
      ).toEqual([
        'KW 44 Trainings 3',
        'KW 45 Trainings 2',
        'KW 46 Trainings 4',
        'KW 47 Trainings 3',
      ]);
      expect(screen.queryByRole('img')).toBeNull();
      fireEvent.click(screen.getByRole('button', { name: 'Als Diagramm' }));
      expect(screen.getByRole('img')).toBeTruthy();
    });

    it('updates when the series changes', async () => {
      const { container, fixture } = await render(BarsHost, { providers });
      // Kürzere Reihe als Beschriftungen: fehlende Wochen bleiben leer
      fixture.componentInstance.series.set([{ key: 'count', label: 'Trainings', values: [1, 1] }]);
      fixture.detectChanges();
      expect(container.querySelectorAll('rect.bar')).toHaveLength(2);
      fireEvent.focus(screen.getByRole('img'));
      expect(readout(container)).toBe('KW 47: kein Wert · unter dem Ziel');
    });

    it('stacks series with a total, and the legend chips hide parts', async () => {
      const { container } = await render(StackedHost, { providers });
      expect(container.querySelectorAll('rect.bar')).toHaveLength(5);
      const chart = screen.getByRole('img');
      fireEvent.focus(chart);
      expect(readout(container)).toBe(
        'KW 45: Kraft 90 min · Intervall kein Wert · Ausdauer 45 min · Gesamt 135 min',
      );

      const legend = screen.getByRole('group', { name: 'Anteile ein- und ausblenden' });
      const strength = within(legend).getByRole('button', { name: 'Kraft' });
      expect(strength.getAttribute('aria-pressed')).toBe('true');
      fireEvent.click(strength);
      expect(strength.getAttribute('aria-pressed')).toBe('false');
      expect(container.querySelectorAll('rect.bar')).toHaveLength(3);
      expect(readout(container)).toBe(
        'KW 45: Intervall kein Wert · Ausdauer 45 min · Gesamt 45 min',
      );
      await expectNoA11yViolations(container);
    });
  });

  describe('ChartLine', () => {
    it('breaks the line at missing values and marks records and program changes', async () => {
      const { container } = await render(LineHost, { providers });
      expect(screen.getByRole('img', { name: /55 auf 62,5/ })).toBeTruthy();
      expect(container.querySelectorAll('path.line')).toHaveLength(2);
      expect(container.querySelectorAll('circle.point')).toHaveLength(4);
      expect(container.querySelectorAll('circle.highlight')).toHaveLength(2);
      expect(container.querySelector('.event-label')?.textContent?.trim()).toBe('Programm 2');
      expect(screen.getByText('Bestleistung')).toBeTruthy();
      expect(screen.getByText('Programmwechsel')).toBeTruthy();
      await expectNoA11yViolations(container);
    });

    it('reads out values, records, gaps and events', async () => {
      const { container } = await render(LineHost, { providers });
      const chart = screen.getByRole('img');
      fireEvent.focus(chart);
      expect(readout(container)).toBe('29. Sep.: 62,5 kg · Bestleistung');
      fireEvent.keyDown(chart, { key: 'ArrowLeft' });
      expect(readout(container)).toBe('22. Sep.: 60 kg · Programm 2');
      fireEvent.keyDown(chart, { key: 'ArrowLeft' });
      expect(readout(container)).toBe('15. Sep.: kein Wert');
    });

    it('lists records and events in the table', async () => {
      await render(LineHost, { providers });
      fireEvent.click(screen.getByRole('button', { name: 'Als Tabelle' }));
      const items = within(screen.getByRole('list', { name: 'Fortschritt' })).getAllByRole(
        'listitem',
      );
      expect(items.map((item) => item.textContent?.replace(/\s+/g, ' ').trim())).toEqual([
        '1. Sep. Bestes Gewicht 55 kg Hinweis',
        '8. Sep. Bestes Gewicht 57,5 kg Hinweis Bestleistung',
        '15. Sep. Bestes Gewicht kein Wert Hinweis',
        '22. Sep. Bestes Gewicht 60 kg Hinweis Programm 2',
        '29. Sep. Bestes Gewicht 62,5 kg Hinweis Bestleistung',
      ]);
    });
  });

  describe('ChartRank', () => {
    it('sorts groups by value with label and value as text and a hint for neglected groups', async () => {
      const { container } = await render(RankHost, { providers });
      const list = screen.getByRole('list', { name: 'Sätze je Muskelgruppe' });
      const items = within(list).getAllByRole('listitem');
      const text = (item: HTMLElement, part: string) =>
        item.querySelector(part)?.textContent?.trim();
      expect(
        items.map((item) => [text(item, '.name'), text(item, '.value'), text(item, '.hint')]),
      ).toEqual([
        ['Brust', '24 Sätze', undefined],
        ['Rücken', '18 Sätze', undefined],
        ['Beine', '4 Sätze', 'Seit drei Wochen wenig trainiert'],
      ]);
      expect(items[2].classList.contains('neglected')).toBe(true);
      const widths = [...container.querySelectorAll('rect.fill')].map((rect) =>
        rect.getAttribute('width'),
      );
      expect(widths).toEqual(['100%', '75%', `${(4 / 24) * 100}%`]);
      await expectNoA11yViolations(container);
    });
  });

  describe('axis labels', () => {
    it('labels counts in whole numbers and small values with the precision of the step', async () => {
      const { container } = await render(SmallValuesHost, { providers });
      expect(yTicks(container.querySelector('gp-chart-bars')!)).toEqual(['0', '1']);
      expect(yTicks(container.querySelector('gp-chart-line')!)).toEqual([
        '0',
        '0,25',
        '0,5',
        '0,75',
        '1',
      ]);
    });
  });

  describe('ChartCalendar', () => {
    it('draws a month grid with four levels by training time', async () => {
      const { container } = await render(CalendarHost, { providers });
      expect(screen.getByRole('img', { name: 'Zwölf Trainingstage im November' })).toBeTruthy();
      const cells = [...container.querySelectorAll('rect.cell')];
      expect(cells).toHaveLength(30);
      const levels = cells.map((cell) => [...cell.classList].find((c) => c.startsWith('level-')));
      expect(levels[1]).toBe('level-1'); // 30 von 135 Minuten
      expect(levels[3]).toBe('level-4'); // 135 Minuten aus zwei Einheiten
      expect(levels[19]).toBe('level-2');
      expect(levels.filter((l) => l === 'level-0')).toHaveLength(27);
      await expectNoA11yViolations(container);
    });

    it('moves by day and week with the arrow keys and opens the day with Enter', async () => {
      const { container, fixture } = await render(CalendarHost, { providers });
      const chart = screen.getByRole('img');
      fireEvent.focus(chart);
      expect(readout(container)).toBe('Freitag, 20. November: 60 min');
      fireEvent.keyDown(chart, { key: 'ArrowUp' });
      expect(readout(container)).toBe('Freitag, 13. November: kein Training');
      fireEvent.keyDown(chart, { key: 'ArrowUp' });
      fireEvent.keyDown(chart, { key: 'ArrowLeft' });
      fireEvent.keyDown(chart, { key: 'ArrowLeft' });
      expect(readout(container)).toBe('Mittwoch, 4. November: 135 min');
      fireEvent.keyDown(chart, { key: 'Enter' });
      expect(fixture.componentInstance.selected()).toBe('2026-11-04');
    });

    it('does not open a day left over from a longer period', async () => {
      const { fixture } = await render(CalendarHost, { providers });
      const calendar = fixture.debugElement.children[0].componentInstance as ChartCalendar;
      calendar.active.set(40);
      fireEvent.keyDown(screen.getByRole('img'), { key: 'Enter' });
      expect(fixture.componentInstance.selected()).toBeNull();
    });

    it('opens a tapped day', async () => {
      const { container, fixture } = await render(CalendarHost, { providers });
      fireEvent.click(container.querySelectorAll('rect.cell')[1]);
      expect(fixture.componentInstance.selected()).toBe('2026-11-02');
      expect(readout(container)).toBe('Montag, 2. November: 30 min');
    });

    it('lists only days with training in the table', async () => {
      await render(CalendarHost, { providers });
      fireEvent.click(screen.getByRole('button', { name: 'Als Tabelle' }));
      const items = within(screen.getByRole('list', { name: 'Kalender' })).getAllByRole('listitem');
      expect(items.map((item) => item.textContent?.replace(/\s+/g, ' ').trim())).toEqual([
        '2. November 2026 Wert 30 min',
        '4. November 2026 Wert 135 min',
        '20. November 2026 Wert 60 min',
      ]);
    });
  });
});
