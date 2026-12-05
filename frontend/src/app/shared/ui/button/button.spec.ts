import { render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../../testing/a11y';
import { Icon } from '../../icon/icon';
import { Button } from './button';

describe('Button', () => {
  it('renders every variant on native elements without violations', async () => {
    const { container } = await render(
      `<button gpButton type="button">Workout starten</button>
       <button gpButton="secondary" type="button" size="training">Satz fertig</button>
       <a gpButton="text" href="/plaene">Alle Pläne</a>
       <button gpButton="danger" type="button">Löschen</button>
       <button gpButton="icon" type="button" aria-label="Schließen"><gp-icon name="close" /></button>`,
      { imports: [Button, Icon] },
    );
    expect(screen.getByRole('button', { name: 'Workout starten' }).className).toContain(
      'gp-button--primary',
    );
    expect(screen.getByRole('button', { name: 'Satz fertig' }).className).toContain(
      'gp-button--training',
    );
    expect(screen.getByRole('link', { name: 'Alle Pläne' }).className).toContain('gp-button--text');
    expect(screen.getByRole('button', { name: 'Schließen' }).className).toContain(
      'gp-button--icon',
    );
    await expectNoA11yViolations(container);
  });
});
