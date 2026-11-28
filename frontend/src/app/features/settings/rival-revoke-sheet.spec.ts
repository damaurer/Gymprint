import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { fireEvent, render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { RivalRevokeSheet } from './rival-revoke-sheet';

describe('RivalRevokeSheet', () => {
  it('names every consequence of revoking and offers to pause instead', async () => {
    const ref = { close: vi.fn() };
    const view = await render(RivalRevokeSheet, {
      providers: [
        provideTestTranslations(),
        { provide: DialogRef, useValue: ref },
        { provide: DIALOG_DATA, useValue: { connections: 23 } },
      ],
    });
    expect(screen.getByText('Alle 23 Verbindungen werden beendet')).toBeTruthy();
    expect(screen.getByText(/auch bei deinen Kontrahenten/)).toBeTruthy();
    expect(screen.getByText('Blockierungen bleiben bestehen')).toBeTruthy();
    expect(screen.getByText(/neue Einwilligung/)).toBeTruthy();
    await expectNoA11yViolations(view.container);
    fireEvent.click(screen.getByRole('button', { name: 'Nur pausieren' }));
    expect(ref.close).toHaveBeenCalledWith('pause');
    fireEvent.click(screen.getByRole('button', { name: 'Widerrufen und löschen' }));
    expect(ref.close).toHaveBeenCalledWith('revoke');
  });
});
