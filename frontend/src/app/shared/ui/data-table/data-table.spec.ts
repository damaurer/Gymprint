import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { fireEvent, screen, within } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../../testing/a11y';
import { DataCell, DataColumn, DataTable } from './data-table';

interface Row {
  readonly name: string;
  readonly status: string;
  readonly count: number;
}

@Component({
  imports: [DataTable, DataCell],
  template: `
    <gp-data-table
      caption="Komponenten"
      [columns]="columns"
      [rows]="rows"
      [rowKey]="key"
      selectable
      [selectedKey]="selected()"
      (rowSelect)="selected.set($event.name)"
    >
      <ng-template gpCell="status" let-row>
        <strong>{{ row.status }}!</strong>
      </ng-template>
    </gp-data-table>
  `,
})
class Host {
  readonly columns: DataColumn[] = [
    { key: 'name', label: 'Name' },
    { key: 'status', label: 'Status' },
    { key: 'count', label: 'Anzahl', numeric: true },
  ];
  readonly rows: Row[] = [
    { name: 'db', status: 'UP', count: 3 },
    { name: 'mail', status: 'DOWN', count: 0 },
  ];
  readonly key = (row: Row) => row.name;
  readonly selected = signal<string | null>(null);
}

function stubWidth(width: number) {
  vi.stubGlobal('matchMedia', (query: string) => ({
    matches: Number(/min-width: (\d+)px/.exec(query)?.[1] ?? Infinity) <= width,
    media: query,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
}

describe('DataTable', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('shows a table with column and row headers from medium width', async () => {
    stubWidth(1024);
    const fixture = TestBed.createComponent(Host);
    fixture.detectChanges();
    const table = screen.getByRole('table', { name: 'Komponenten' });
    expect(
      within(table)
        .getAllByRole('columnheader')
        .map((th) => th.textContent?.trim()),
    ).toEqual(['Name', 'Status', 'Anzahl']);
    expect(within(table).getByRole('rowheader', { name: 'db' })).toBeTruthy();
    expect(within(table).getByText('DOWN!')).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: 'mail' }));
    fixture.detectChanges();
    expect(screen.getByRole('button', { name: 'mail' }).getAttribute('aria-current')).toBe('true');
    await expectNoA11yViolations(fixture.nativeElement);
  });

  it('turns rows into cards on a phone', async () => {
    stubWidth(390);
    const fixture = TestBed.createComponent(Host);
    fixture.detectChanges();
    expect(screen.queryByRole('table')).toBeNull();
    const list = screen.getByRole('list', { name: 'Komponenten' });
    const cards = within(list).getAllByRole('listitem');
    expect(cards).toHaveLength(2);
    expect(within(cards[0]).getByRole('button', { name: 'db' })).toBeTruthy();
    expect(within(cards[0]).getByText('Anzahl')).toBeTruthy();
    expect(within(cards[0]).getByText('3')).toBeTruthy();
    await expectNoA11yViolations(fixture.nativeElement);
  });
});
