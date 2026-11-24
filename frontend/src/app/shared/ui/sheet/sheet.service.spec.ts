import { DialogRef } from '@angular/cdk/dialog';
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen, waitFor } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../../testing/a11y';
import { provideTestTranslations } from '../../../../testing/translations';
import { SheetHandle, SheetService } from './sheet.service';

@Component({
  template: `
    <h2>Satz bearbeiten</h2>
    <button type="button" (click)="ref.close('saved')">Speichern</button>
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
class SampleSheet {
  protected readonly ref = inject(DialogRef);
}

@Component({
  template: `<button type="button" (click)="open()">Öffnen</button>`,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
class Host {
  private readonly sheets = inject(SheetService);
  handle?: SheetHandle<string>;

  open(): void {
    this.handle = this.sheets.open<string>(SampleSheet, { label: 'Satz bearbeiten' });
  }
}

describe('SheetService', () => {
  let back: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    vi.stubGlobal('matchMedia', (query: string) => ({
      matches: false,
      media: query,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }));
    back = vi
      .spyOn(window.history, 'back')
      .mockImplementation(() => window.dispatchEvent(new PopStateEvent('popstate')));
  });

  afterEach(() => {
    back.mockRestore();
    vi.unstubAllGlobals();
  });

  async function setup() {
    const result = await render(Host, { providers: [provideTestTranslations()] });
    const trigger = screen.getByRole('button', { name: 'Öffnen' });
    trigger.focus();
    fireEvent.click(trigger);
    const host = result.fixture.componentInstance;
    const dialog = await screen.findByRole('dialog', { name: 'Satz bearbeiten' });
    return { ...result, trigger, dialog, handle: host.handle! };
  }

  it('opens a labelled modal dialog with a close handle', async () => {
    const { dialog } = await setup();
    expect(dialog.getAttribute('aria-modal')).toBe('true');
    expect(screen.getByRole('button', { name: 'Schließen' })).toBeTruthy();
    await expectNoA11yViolations(dialog);
  });

  it('returns the result and focuses the trigger again', async () => {
    const { handle, trigger } = await setup();
    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await expect(handle.result).resolves.toBe('saved');
    await waitFor(() => expect(document.activeElement).toBe(trigger));
    expect(back).toHaveBeenCalledTimes(1);
  });

  it('closes without a result on Escape', async () => {
    const { handle, dialog } = await setup();
    fireEvent.keyDown(dialog, { key: 'Escape', keyCode: 27 });
    await expect(handle.result).resolves.toBeUndefined();
  });

  it('closes with the handle', async () => {
    const { handle } = await setup();
    fireEvent.click(screen.getByRole('button', { name: 'Schließen' }));
    await expect(handle.result).resolves.toBeUndefined();
  });

  it('closes when swiped down far enough, not on a short drag', async () => {
    const { handle } = await setup();
    const grip = screen.getByRole('button', { name: 'Schließen' });
    let settled = false;
    void handle.result.then(() => (settled = true));

    fireEvent.pointerDown(grip, { clientY: 100 });
    fireEvent.pointerMove(grip, { clientY: 140 });
    fireEvent.pointerUp(grip);
    fireEvent.click(grip); // Klick nach dem Ziehen zählt nicht
    await Promise.resolve();
    expect(settled).toBe(false);

    fireEvent.pointerDown(grip, { clientY: 100 });
    fireEvent.pointerMove(grip, { clientY: 220 });
    fireEvent.pointerUp(grip);
    await expect(handle.result).resolves.toBeUndefined();
  });

  it('closes on the back gesture without going back again', async () => {
    const { handle } = await setup();
    window.dispatchEvent(new PopStateEvent('popstate'));
    await expect(handle.result).resolves.toBeUndefined();
    expect(back).not.toHaveBeenCalled();
  });

  it('keeps focus inside the sheet', async () => {
    const { dialog } = await setup();
    await waitFor(() => expect(dialog.contains(document.activeElement)).toBe(true));
    expect(TestBed.inject(SheetService)).toBeTruthy();
  });
});
