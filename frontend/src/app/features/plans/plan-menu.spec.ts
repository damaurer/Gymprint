import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { fireEvent, render, screen } from '@testing-library/angular';

import { PlanService } from '../../core/plans/plan.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { PlanMenu } from './plan-menu';
import { ShareSheet } from './share-sheet';

async function setup(confirmed = true) {
  const plans = {
    duplicate: vi.fn().mockResolvedValue('p9'),
    remove: vi.fn().mockResolvedValue(undefined),
  };
  const confirm = vi.fn().mockResolvedValue(confirmed);
  const close = vi.fn();
  const result = await render(PlanMenu, {
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      { provide: DIALOG_DATA, useValue: { id: 'p1', name: 'Tag A · Push' } },
      { provide: DialogRef, useValue: { close } },
      { provide: PlanService, useValue: plans },
      { provide: ConfirmService, useValue: { confirm } },
    ],
  });
  const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
  const toast = vi.spyOn(TestBed.inject(ToastService), 'show');
  return { ...result, plans, confirm, close, navigate, toast };
}

describe('PlanMenu', () => {
  it('names the plan and edits it', async () => {
    const { container, navigate } = await setup();
    expect(screen.getByRole('heading', { name: 'Tag A · Push' })).toBeTruthy();
    await expectNoA11yViolations(container);
    fireEvent.click(screen.getByRole('button', { name: 'Bearbeiten' }));
    expect(navigate).toHaveBeenCalledWith(['/plans', 'p1']);
  });

  it('duplicates the plan as an independent copy', async () => {
    const { plans, close, toast, fixture } = await setup();
    fireEvent.click(screen.getByRole('button', { name: 'Duplizieren' }));
    await fixture.whenStable();
    expect(close).toHaveBeenCalled();
    await vi.waitFor(() => expect(toast).toHaveBeenCalled());
    expect(plans.duplicate).toHaveBeenCalledWith('p1', 'Tag A · Push (Kopie)');
    expect(toast).toHaveBeenCalledWith('„Tag A · Push (Kopie)“ angelegt.');
  });

  it('opens sharing for the plan (#62)', async () => {
    const { close } = await setup();
    const open = vi.spyOn(TestBed.inject(SheetService), 'open').mockReturnValue({
      result: Promise.resolve(undefined),
      close: vi.fn(),
    } as never);
    fireEvent.click(screen.getByRole('button', { name: 'Teilen' }));
    expect(close).toHaveBeenCalled();
    expect(open).toHaveBeenCalledWith(
      ShareSheet,
      expect.objectContaining({ data: { planId: 'p1', name: 'Tag A · Push' } }),
    );
  });

  it('keeps the plan when the deletion is not confirmed', async () => {
    const { plans, confirm, fixture } = await setup(false);
    fireEvent.click(screen.getByRole('button', { name: 'Löschen' }));
    await fixture.whenStable();
    expect(confirm).toHaveBeenCalledWith(
      expect.objectContaining({
        title: 'Plan löschen?',
        danger: true,
        message: expect.stringContaining('Abgeschlossene Trainings bleiben in der Historie'),
      }),
    );
    expect(plans.remove).not.toHaveBeenCalled();
  });

  it('deletes after confirmation', async () => {
    const { plans, toast } = await setup(true);
    fireEvent.click(screen.getByRole('button', { name: 'Löschen' }));
    await vi.waitFor(() => expect(plans.remove).toHaveBeenCalledWith('p1'));
    await vi.waitFor(() => expect(toast).toHaveBeenCalledWith('Plan gelöscht.'));
  });
});
