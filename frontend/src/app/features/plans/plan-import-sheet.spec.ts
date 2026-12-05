import { fireEvent, render, screen } from '@testing-library/angular';

import { libraryExercise } from '../../../testing/exercises';
import { PlanFileError } from '../../core/plans/plan-file';
import { PlanFileService, type PlanImportPreview } from '../../core/plans/plan-file.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { PlanImportSheet } from './plan-import-sheet';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

const PREVIEW: PlanImportPreview = {
  resolved: {
    format: 'localift',
    draft: { name: 'Oberkörper', description: null, tags: [], exercises: [] },
    create: [],
    matched: [],
  },
  name: 'Oberkörper',
  exerciseCount: 3,
  newExercises: ['Liegestütz eng'],
  matchedExercises: [libraryExercise({ id: 'g1', nameDe: 'Bankdrücken', nameEn: 'Bench Press' })],
  nameTaken: true,
};

async function setup(
  preview: () => Promise<PlanImportPreview>,
  file: Blob | null = new Blob(['{}']),
) {
  const files = {
    preview: vi.fn().mockImplementation(preview),
    import: vi.fn().mockResolvedValue('p9'),
  };
  const close = vi.fn();
  const result = await render(PlanImportSheet, {
    providers: [
      provideTestTranslations(),
      { provide: SHEET_DATA, useValue: { file } },
      { provide: SheetRef, useValue: { close } },
      { provide: PlanFileService, useValue: files },
    ],
  });
  return { ...result, files, close };
}

describe('PlanImportSheet', () => {
  it('previews the plan with new and matched exercises and imports it', async () => {
    const { files, close, container } = await setup(async () => PREVIEW);

    expect(await screen.findByRole('heading', { name: 'Oberkörper' })).toBeTruthy();
    expect(screen.getByText('Aus LOCALlift')).toBeTruthy();
    expect(screen.getByText('3 Übungen')).toBeTruthy();
    expect(screen.getByTestId('plan-import-name-taken').textContent).toContain('„Oberkörper“');
    expect(screen.getByTestId('plan-import-new').textContent).toContain('Liegestütz eng');
    expect(screen.getByTestId('plan-import-matched').textContent).toContain('Bankdrücken');
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('button', { name: 'Importieren' }));
    await vi.waitFor(() => expect(close).toHaveBeenCalledWith('p9'));
    expect(files.import).toHaveBeenCalledWith(PREVIEW.resolved);
  });

  it('explains an invalid file and imports nothing', async () => {
    const { files, container } = await setup(async () => {
      throw new PlanFileError('invalid');
    });

    expect((await screen.findByRole('alert')).textContent).toContain('Es wurde nichts importiert');
    expect(screen.queryByRole('button', { name: 'Importieren' })).toBeNull();
    expect(files.import).not.toHaveBeenCalled();
    await expectNoA11yViolations(container);
  });

  it('says when sharing brought no file', async () => {
    const { files } = await setup(async () => PREVIEW, null);

    expect((await screen.findByRole('alert')).textContent).toContain('Es kam keine Datei an');
    expect(files.preview).not.toHaveBeenCalled();
  });
});
