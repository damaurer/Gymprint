import { render, screen } from '@testing-library/angular';

import type { ExerciseMedia } from '../../core/exercises/exercise-media';
import { ExerciseMediaService } from '../../core/exercises/exercise-media.service';
import { THUMB_PLAY_MS, ExerciseThumb } from './exercise-thumb';

const CURL: ExerciseMedia = {
  webm: '/exercise-media/ex-curl-9a8b7c6d.webm',
  video: '/exercise-media/ex-curl-1a2b3c4d.mp4',
  poster: '/exercise-media/ex-curl-5e6f7a8b.webp',
  durationMs: 2000,
  pattern: false,
};

async function setup(media: ExerciseMedia | null, autoplay = true) {
  const play = vi.fn(() => Promise.resolve());
  const pause = vi.fn();
  Object.defineProperty(HTMLMediaElement.prototype, 'play', { configurable: true, value: play });
  Object.defineProperty(HTMLMediaElement.prototype, 'pause', { configurable: true, value: pause });
  const view = await render(ExerciseThumb, {
    inputs: {
      exercise: { slug: 'ex-curl', movementPattern: 'elbow_flexion', equipment: 'dumbbell' },
    },
    providers: [
      { provide: ExerciseMediaService, useValue: { media: () => media, autoplay: () => autoplay } },
    ],
  });
  return { ...view, play, pause };
}

describe('ExerciseThumb', () => {
  afterEach(() => vi.useRealTimers());

  it('shows the still as a decorative clip and plays on pointer for at most five seconds', async () => {
    vi.useFakeTimers();
    const { play, pause, container } = await setup(CURL);
    const video = screen.getByTestId('exercise-thumb') as HTMLVideoElement;
    expect(video.getAttribute('poster')).toBe(CURL.poster);
    expect(video.getAttribute('aria-hidden')).toBe('true');
    container.dispatchEvent(new Event('pointerenter'));
    expect(play).toHaveBeenCalledTimes(1);
    vi.advanceTimersByTime(THUMB_PLAY_MS);
    expect(pause).toHaveBeenCalled();
  });

  it('keeps the still with reduced motion', async () => {
    const { play, container } = await setup(CURL, false);
    container.dispatchEvent(new Event('pointerenter'));
    expect(play).not.toHaveBeenCalled();
  });

  it('keeps its size with a neutral symbol when there is no clip', async () => {
    await setup(null);
    expect(screen.getByTestId('exercise-thumb-none')).toBeTruthy();
    expect(screen.queryByTestId('exercise-thumb')).toBeNull();
  });
});
