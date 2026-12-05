import { render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../../testing/a11y';
import { Chip } from './chip';

describe('Chip', () => {
  it('shows the selection as pressed state and check mark', async () => {
    const { container } = await render(
      `<button gpChip type="button" [selected]="true">Push</button>
       <button gpChip type="button">Pull</button>`,
      { imports: [Chip] },
    );
    const push = screen.getByRole('button', { name: 'Push', pressed: true });
    expect(push.querySelector('gp-icon')).not.toBeNull();
    expect(
      screen.getByRole('button', { name: 'Pull', pressed: false }).querySelector('gp-icon'),
    ).toBeNull();
    await expectNoA11yViolations(container);
  });
});
