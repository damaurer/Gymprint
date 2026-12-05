import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../../testing/a11y';
import { provideTestTranslations } from '../../../../testing/translations';
import { ToastRegion } from './toast-region';
import { ToastService } from './toast.service';

describe('Toast', () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  async function setup() {
    const result = await render(ToastRegion, { providers: [provideTestTranslations()] });
    return { ...result, service: TestBed.inject(ToastService) };
  }

  it('announces messages in a live region and hides them after a while', async () => {
    const { service, fixture } = await setup();
    service.show('Gespeichert.');
    fixture.detectChanges();
    const [top, bottom] = screen.getAllByRole('status');
    expect(bottom!.textContent).toContain('Gespeichert.');
    expect(top!.textContent).not.toContain('Gespeichert.');
    vi.advanceTimersByTime(5_000);
    expect(service.toasts()).toEqual([]);
  });

  it('shows a toast at the top when asked (e.g. during a workout) for its own duration', async () => {
    const { service, fixture } = await setup();
    service.show('Sam reagiert: Respekt!', { placement: 'top', duration: 4_000 });
    fixture.detectChanges();
    const [top, bottom] = screen.getAllByRole('status');
    expect(top!.classList).toContain('top');
    expect(top!.textContent).toContain('Sam reagiert: Respekt!');
    expect(bottom!.textContent).not.toContain('Sam reagiert');
    vi.advanceTimersByTime(4_000);
    expect(service.toasts()).toEqual([]);
  });

  it('runs the action once and closes the toast', async () => {
    const { service, fixture, container } = await setup();
    const action = vi.fn();
    service.show('Plan gelöscht.', { actionLabel: 'Rückgängig', action });
    fixture.detectChanges();
    vi.useRealTimers(); // axe arbeitet mit echten Timern
    await expectNoA11yViolations(container);
    fireEvent.click(screen.getByRole('button', { name: 'Rückgängig' }));
    expect(action).toHaveBeenCalledTimes(1);
    expect(service.toasts()).toEqual([]);
  });

  it('pauses while hovered and can be closed', async () => {
    const { service, fixture } = await setup();
    service.show('Gespeichert.');
    fixture.detectChanges();
    fireEvent.mouseEnter(screen.getByText('Gespeichert.').parentElement!);
    vi.advanceTimersByTime(20_000);
    expect(service.toasts()).toHaveLength(1);
    fireEvent.click(screen.getByRole('button', { name: 'Meldung schließen' }));
    expect(service.toasts()).toEqual([]);
  });

  it('stays while focused even after the pointer leaves', async () => {
    const { service, fixture } = await setup();
    service.show('Plan gelöscht.', { actionLabel: 'Rückgängig', action: vi.fn() });
    fixture.detectChanges();
    const toast = screen.getByText('Plan gelöscht.').parentElement!;
    fireEvent.mouseEnter(toast);
    screen.getByRole('button', { name: 'Rückgängig' }).focus();
    fireEvent.mouseLeave(toast);
    vi.advanceTimersByTime(20_000);
    expect(service.toasts()).toHaveLength(1);
    screen.getByRole('button', { name: 'Rückgängig' }).blur();
    vi.advanceTimersByTime(10_000);
    expect(service.toasts()).toEqual([]);
  });

  it('keeps at most three toasts', () => {
    const service = TestBed.inject(ToastService);
    ['1', '2', '3', '4'].forEach((message) => service.show(message));
    expect(service.toasts().map((toast) => toast.message)).toEqual(['2', '3', '4']);
  });
});
