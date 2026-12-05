import { render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../../testing/a11y';
import { Card } from './card';
import { Metric, Metrics } from './metrics';

describe('Card', () => {
  it('groups metrics as a list with value and unit', async () => {
    const { container } = await render(
      `<gp-card [highlight]="true">
         <gp-metrics>
           <gp-metric label="Volumen" value="18.640" unit="kg" />
           <gp-metric label="Sätze" value="16" />
         </gp-metrics>
       </gp-card>`,
      { imports: [Card, Metrics, Metric] },
    );
    const items = screen.getAllByRole('listitem');
    expect(items.map((item) => item.textContent?.replace(/\s+/g, ''))).toEqual([
      'Volumen18.640kg',
      'Sätze16',
    ]);
    expect(container.querySelector('gp-card')?.classList).toContain('gp-ring');
    await expectNoA11yViolations(container);
  });
});
