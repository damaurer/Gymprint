import { render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../../testing/a11y';
import { provideTestTranslations } from '../../../../testing/translations';
import { Avatar, initials, tone } from './avatar';

describe('Avatar', () => {
  it('derives initials and a stable tone from the name', () => {
    expect(initials('Mia Berger')).toBe('MB');
    expect(initials('noah')).toBe('NO');
    expect(tone('Mia Berger')).toBe(tone('Mia Berger'));
    expect(
      new Set(['Mia', 'Sam', 'Ben', 'Noah', 'Lea', 'Tom', 'Ida'].map(tone)).size,
    ).toBeGreaterThan(2);
  });

  it('names the person and the state, not only by colour', async () => {
    const { container } = await render(
      `<gp-avatar name="Mia Berger" status="active" /><gp-avatar name="Ben Otto" />`,
      { imports: [Avatar], providers: [provideTestTranslations()] },
    );
    const mia = screen.getByRole('img', { name: 'Mia Berger, trainiert gerade' });
    expect(mia.classList).toContain('status-active');
    expect(mia.querySelector('.dot')).not.toBeNull();
    expect(screen.getByRole('img', { name: 'Ben Otto' }).querySelector('.dot')).toBeNull();
    await expectNoA11yViolations(container);
  });
});
