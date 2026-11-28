import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';

import { ListDetail } from './list-detail';

@Component({
  selector: 'gp-test-list',
  imports: [ListDetail],
  template: `
    <gp-list-detail listLabel="Liste" detailLabel="Detail">
      <p>Eintrag</p>
      <p gpDetailEmpty>Nichts gewählt</p>
    </gp-list-detail>
  `,
})
class TestList {}

@Component({ selector: 'gp-test-detail', template: `<p>Detail offen</p>` })
class TestDetail {}

// jsdom wertet keine Medienabfragen aus; die Sichtbarkeit ab 900 px prüft die Sichtprüfung
describe('ListDetail', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          {
            path: 'items',
            component: TestList,
            children: [{ path: ':id', component: TestDetail }],
          },
        ]),
      ],
    }),
  );

  function section(harness: RouterTestingHarness, label: string): Element | null {
    return (harness.fixture.nativeElement as HTMLElement).querySelector(
      `section[aria-label="${label}"]`,
    );
  }

  it('zeigt die Liste neben dem leeren Detail', async () => {
    const harness = await RouterTestingHarness.create('/items');
    expect(section(harness, 'Liste')?.textContent).toContain('Eintrag');
    expect(section(harness, 'Detail')?.textContent).toContain('Nichts gewählt');
  });

  it('öffnet das Detail als Kindroute und blendet den Leerzustand aus', async () => {
    const harness = await RouterTestingHarness.create('/items/a');
    harness.detectChanges();
    expect(section(harness, 'Detail')?.textContent).toContain('Detail offen');
    expect(section(harness, 'Detail')?.textContent).not.toContain('Nichts gewählt');
    expect(section(harness, 'Liste')).toBeTruthy();
  });
});
