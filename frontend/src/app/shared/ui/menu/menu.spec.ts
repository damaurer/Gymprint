import { fireEvent, render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../../testing/a11y';
import { Menu, MenuItem, MenuTrigger } from './menu';

describe('Menu', () => {
  it('opens a menu and runs the chosen item', async () => {
    const edit = vi.fn();
    const { container } = await render(
      `<button type="button" [gpMenuTriggerFor]="menu" aria-label="Weitere Aktionen">⋮</button>
       <ng-template #menu>
         <div gpMenu>
           <button gpMenuItem type="button" (triggered)="edit()">Bearbeiten</button>
           <button gpMenuItem type="button">Duplizieren</button>
         </div>
       </ng-template>`,
      { imports: [Menu, MenuItem, MenuTrigger], componentProperties: { edit } },
    );
    const trigger = screen.getByRole('button', { name: 'Weitere Aktionen' });
    expect(trigger.getAttribute('aria-haspopup')).toBe('menu');
    fireEvent.click(trigger);
    const menu = await screen.findByRole('menu');
    expect(trigger.getAttribute('aria-expanded')).toBe('true');
    await expectNoA11yViolations(container);
    fireEvent.click(screen.getByRole('menuitem', { name: 'Bearbeiten' }));
    expect(edit).toHaveBeenCalledTimes(1);
    expect(menu.isConnected).toBe(false);
  });
});
