import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen, within } from '@testing-library/angular';
import { Component, inject } from '@angular/core';

import { expectNoA11yViolations } from '../../../../testing/a11y';
import { provideTestTranslations } from '../../../../testing/translations';
import { ConflictService, type ConflictVersion } from './conflict';

@Component({ template: '' })
class Host {
  readonly conflicts = inject(ConflictService);
}

beforeEach(() => {
  vi.stubGlobal('matchMedia', (query: string) => ({
    matches: false,
    media: query,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
});
afterEach(() => vi.unstubAllGlobals());

describe('ConflictService', () => {
  it('shows both versions side by side and returns the choice', async () => {
    await render(Host, { providers: [provideTestTranslations()] });
    const choice: Promise<ConflictVersion | undefined> = TestBed.inject(ConflictService).choose({
      title: 'Zwei Fassungen',
      message: 'Auch auf einem anderen Gerät geändert.',
      fields: [
        { label: 'Name', local: 'Push A', server: 'Push B' },
        { label: 'Tage', local: '3', server: '3' },
      ],
    });

    const dialog = await screen.findByRole('dialog', { name: 'Zwei Fassungen' });
    const local = within(dialog).getByRole('region', { name: 'Auf diesem Gerät' });
    const server = within(dialog).getByRole('region', { name: 'Auf dem Server' });
    expect(within(local).getByText('Push A')).toBeTruthy();
    expect(within(server).getByText('Push B')).toBeTruthy();
    await expectNoA11yViolations(dialog);

    fireEvent.click(within(server).getByRole('button', { name: 'Diese Fassung übernehmen' }));
    expect(await choice).toBe('server');
  });
});
