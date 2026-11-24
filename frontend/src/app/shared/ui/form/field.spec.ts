import { render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../../testing/a11y';
import { provideTestTranslations } from '../../../../testing/translations';
import { Field, Input } from './field';

describe('Field', () => {
  async function setup(error: string | null = null) {
    return render(
      `<gp-field label="Anzeigename" hint="So sehen dich Kontrahenten." [required]="true" [error]="error">
         <input gpInput type="text" />
       </gp-field>`,
      {
        imports: [Field, Input],
        componentProperties: { error },
        providers: [provideTestTranslations()],
      },
    );
  }

  it('labels the control and links the hint', async () => {
    const { container } = await setup();
    const input = screen.getByRole('textbox', { name: /Anzeigename/ });
    expect(input.getAttribute('aria-required')).toBe('true');
    expect(input.getAttribute('aria-invalid')).toBeNull();
    expect(screen.getByText('(Pflichtfeld)')).toBeTruthy();
    const described = input.getAttribute('aria-describedby')!.split(' ');
    expect(described.map((id) => document.getElementById(id)?.textContent)).toEqual([
      'So sehen dich Kontrahenten.',
    ]);
    await expectNoA11yViolations(container);
  });

  it('marks the control invalid and announces the error', async () => {
    const { container, fixture } = await setup();
    fixture.componentInstance.error = 'Bitte ausfüllen.';
    fixture.detectChanges();
    await fixture.whenStable();
    const input = screen.getByRole('textbox', { name: /Anzeigename/ });
    expect(input.getAttribute('aria-invalid')).toBe('true');
    const error = screen.getByText('Bitte ausfüllen.');
    expect(error.getAttribute('aria-live')).toBe('polite');
    expect(input.getAttribute('aria-describedby')).toContain(error.id);
    await expectNoA11yViolations(container);
  });
});
