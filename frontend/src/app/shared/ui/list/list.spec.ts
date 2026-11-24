import { render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../../testing/a11y';
import { List } from './list';

describe('List', () => {
  it('keeps native list semantics', async () => {
    const { container } = await render(`<ul gpList><li>Kniebeuge</li><li>Kreuzheben</li></ul>`, {
      imports: [List],
    });
    expect(screen.getByRole('list').classList).toContain('gp-list');
    expect(screen.getAllByRole('listitem')).toHaveLength(2);
    await expectNoA11yViolations(container);
  });
});
