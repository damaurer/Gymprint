import { signal } from '@angular/core';
import { fireEvent, render, screen, waitFor } from '@testing-library/angular';

import type { ExerciseMedia } from '../../core/exercises/exercise-media';
import { ExerciseMediaService } from '../../core/exercises/exercise-media.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { ExerciseMediaView } from './exercise-media';

const SQUAT: ExerciseMedia = {
  webm: '/exercise-media/ex-squat-9a8b7c6d.webm',
  video: '/exercise-media/ex-squat-1a2b3c4d.mp4',
  poster: '/exercise-media/ex-squat-5e6f7a8b.webp',
  durationMs: 2083,
  pattern: false,
};

async function setup(
  media: ExerciseMedia | null | ((slug: string | null | undefined) => ExerciseMedia | null),
  { autoplay = true, loaded = true } = {},
) {
  const play = vi.fn(function (this: HTMLVideoElement) {
    this.dispatchEvent(new Event('play'));
    return Promise.resolve();
  });
  const pause = vi.fn(function (this: HTMLVideoElement) {
    this.dispatchEvent(new Event('pause'));
  });
  Object.defineProperty(HTMLMediaElement.prototype, 'play', { configurable: true, value: play });
  Object.defineProperty(HTMLMediaElement.prototype, 'pause', { configurable: true, value: pause });
  Object.defineProperty(HTMLMediaElement.prototype, 'paused', {
    configurable: true,
    get(this: HTMLVideoElement) {
      return (
        play.mock.contexts.filter((c) => c === this).length <=
        pause.mock.contexts.filter((c) => c === this).length
      );
    },
  });
  const view = await render(ExerciseMediaView, {
    inputs: {
      exercise: { slug: 'ex-goblet-squat', movementPattern: 'squat', equipment: 'kettlebell' },
      name: 'Kniebeuge',
    },
    providers: [
      provideTestTranslations(),
      {
        provide: ExerciseMediaService,
        useValue: {
          media: (subject: { slug?: string | null }) =>
            typeof media === 'function' ? media(subject.slug) : media,
          autoplay: () => autoplay,
          loaded: signal(loaded),
        },
      },
    ],
  });
  return { ...view, play, pause };
}

describe('ExerciseMediaView', () => {
  it('shows the clip muted in a loop with still image and a pause button', async () => {
    const { container, play } = await setup(SQUAT);
    const video = container.querySelector('video')!;
    expect(video.getAttribute('aria-label')).toBe('Animation der Übung Kniebeuge');
    expect(video.poster).toContain('/exercise-media/ex-squat-5e6f7a8b.webp');
    expect(video.muted).toBe(true);
    expect(video.loop).toBe(true);
    expect(video.getAttribute('preload')).toBe('auto');
    const sources = [...container.querySelectorAll('source')].map((s) => s.getAttribute('src'));
    expect(sources).toEqual([SQUAT.webm, SQUAT.video]);
    // Ohne IntersectionObserver (jsdom) startet der Clip sofort
    expect(play).toHaveBeenCalled();
    expect(await screen.findByRole('button', { name: 'Animation anhalten' })).toBeTruthy();
    await expectNoA11yViolations(container);
  });

  it('loads the new clip when the exercise changes in the same view', async () => {
    const load = vi.fn();
    Object.defineProperty(HTMLMediaElement.prototype, 'load', { configurable: true, value: load });
    const lateral = { ...SQUAT, webm: '/exercise-media/pattern-shoulder_raise-00000000.webm' };
    const { container, rerender } = await setup((slug) =>
      slug === 'ex-lateral' ? lateral : SQUAT,
    );
    expect(load).not.toHaveBeenCalled();
    await rerender({
      inputs: {
        exercise: { slug: 'ex-lateral', movementPattern: 'shoulder_raise' },
        name: 'Seitheben',
      },
    });
    expect(container.querySelector('source')!.getAttribute('src')).toBe(lateral.webm);
    await waitFor(() => expect(load).toHaveBeenCalledTimes(1));
  });

  it('pauses and resumes on request', async () => {
    const { pause, play } = await setup(SQUAT);
    fireEvent.click(await screen.findByRole('button', { name: 'Animation anhalten' }));
    expect(pause).toHaveBeenCalled();
    fireEvent.click(await screen.findByRole('button', { name: 'Animation abspielen' }));
    expect(play).toHaveBeenCalledTimes(2);
  });

  it('says when the clip shows the movement pattern instead of the exercise', async () => {
    const { container } = await setup({ ...SQUAT, pattern: true });
    expect(screen.getByTestId('exercise-media-pattern').textContent).toContain(
      'Zeigt das Bewegungsmuster „Kniebeuge“',
    );
    await expectNoA11yViolations(container);
  });

  it('has no pattern hint for the own clip of the exercise', async () => {
    await setup(SQUAT);
    expect(screen.queryByTestId('exercise-media-pattern')).toBeNull();
  });

  it('shows only the still image with reduced motion or data saver', async () => {
    const { container, play } = await setup(SQUAT, { autoplay: false });
    expect(play).not.toHaveBeenCalled();
    expect(container.querySelector('video')!.getAttribute('preload')).toBe('none');
    expect(screen.getByRole('button', { name: 'Animation abspielen' })).toBeTruthy();
  });

  it('shows a short hint without animation', async () => {
    const { container } = await setup(null);
    expect(screen.getByText(/Für diese Übung gibt es noch keine Vorschau/)).toBeTruthy();
    expect(container.querySelector('video')).toBeNull();
    await expectNoA11yViolations(container);
  });

  it('shows nothing while the manifest loads', async () => {
    const { container } = await setup(null, { loaded: false });
    expect(container.textContent?.trim()).toBe('');
  });

  it('explains when the clip cannot load', async () => {
    const { container } = await setup(SQUAT);
    container.querySelector('video')!.dispatchEvent(new Event('error'));
    expect(await screen.findByText(/gerade nicht verfügbar/)).toBeTruthy();
    expect(screen.queryByRole('button', { name: /Animation/ })).toBeNull();
  });
});
