import { render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../../testing/a11y';
import { Button } from '../button/button';
import { EmptyState } from './empty-state';

describe('EmptyState', () => {
  it('shows title, text and exactly the projected action', async () => {
    const { container } = await render(
      `<gp-empty-state icon="plans" title="Noch keine Pläne" text="Lege deinen ersten Plan an.">
         <button gpButton type="button" gpEmptyAction>Plan anlegen</button>
       </gp-empty-state>`,
      { imports: [EmptyState, Button] },
    );
    expect(screen.getByRole('heading', { name: 'Noch keine Pläne' })).toBeTruthy();
    expect(screen.getAllByRole('button')).toHaveLength(1);
    await expectNoA11yViolations(container);
  });
});
