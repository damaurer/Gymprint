import { autoplayAllowed, mediaFor, parseManifest } from './exercise-media';

const MANIFEST = {
  version: 1,
  exercises: {
    'ex-squat': {
      webm: 'ex-squat-9a8b7c6d.webm',
      video: 'ex-squat-1a2b3c4d.mp4',
      poster: 'ex-squat-5e6f7a8b.webp',
      bytes: 30000,
      durationMs: 2083,
      size: 480,
    },
  },
};

describe('exercise media', () => {
  it('resolves clip and still image by slug', () => {
    expect(mediaFor(MANIFEST, 'ex-squat')).toEqual({
      webm: '/exercise-media/ex-squat-9a8b7c6d.webm',
      video: '/exercise-media/ex-squat-1a2b3c4d.mp4',
      poster: '/exercise-media/ex-squat-5e6f7a8b.webp',
      durationMs: 2083,
    });
  });

  it('has nothing for unknown exercises, own exercises or without manifest', () => {
    expect(mediaFor(MANIFEST, 'ex-bench')).toBeNull();
    expect(mediaFor(MANIFEST, null)).toBeNull();
    expect(mediaFor(null, 'ex-squat')).toBeNull();
  });

  it('starts clips only without reduced motion and data saver', () => {
    expect(autoplayAllowed({ reduceMotion: false, saveData: false })).toBe(true);
    expect(autoplayAllowed({ reduceMotion: true, saveData: false })).toBe(false);
    expect(autoplayAllowed({ reduceMotion: false, saveData: true })).toBe(false);
  });

  it('treats an unusable manifest like none', () => {
    expect(parseManifest(MANIFEST)).toBe(MANIFEST);
    expect(parseManifest(null)).toBeNull();
    expect(parseManifest({ version: 1 })).toBeNull();
    expect(parseManifest('<html>')).toBeNull();
  });
});
