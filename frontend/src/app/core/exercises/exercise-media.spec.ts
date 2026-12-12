import { autoplayAllowed, mediaFor, parseManifest } from './exercise-media';

const entry = (id: string) => ({
  webm: `${id}-9a8b7c6d.webm`,
  video: `${id}-1a2b3c4d.mp4`,
  poster: `${id}-5e6f7a8b.webp`,
  bytes: 30000,
  durationMs: 2083,
  size: 480,
});

const MANIFEST = {
  version: 2,
  clips: {
    'ex-squat': entry('ex-squat'),
    'ex-bw-squat': entry('ex-bw-squat'),
    'pattern-squat-barbell': entry('pattern-squat-barbell'),
    'pattern-mobility': entry('pattern-mobility'),
    'ex-front-squat': entry('auto-1a2b3c4d'),
  },
  patterns: {
    squat: { default: 'ex-squat', bodyweight: 'ex-bw-squat', barbell: 'pattern-squat-barbell' },
    mobility: { default: 'pattern-mobility' },
    jump: { default: 'pattern-jump' },
  },
  equipmentClasses: { ez_bar: 'barbell' },
};

describe('exercise media', () => {
  it('resolves the own clip of the exercise and still image by slug', () => {
    expect(mediaFor(MANIFEST, { slug: 'ex-squat', movementPattern: 'squat' })).toEqual({
      webm: '/exercise-media/ex-squat-9a8b7c6d.webm',
      video: '/exercise-media/ex-squat-1a2b3c4d.mp4',
      poster: '/exercise-media/ex-squat-5e6f7a8b.webp',
      durationMs: 2083,
      pattern: false,
    });
  });

  it('falls back to the pattern clip for the equipment, its class, then the default', () => {
    const clip = (subject: Parameters<typeof mediaFor>[1]) => mediaFor(MANIFEST, subject)?.video;
    expect(clip({ slug: 'ex-air-squat', movementPattern: 'squat', equipment: 'bodyweight' })).toBe(
      '/exercise-media/ex-bw-squat-1a2b3c4d.mp4',
    );
    expect(clip({ slug: null, movementPattern: 'squat', equipment: 'ez_bar' })).toBe(
      '/exercise-media/pattern-squat-barbell-1a2b3c4d.mp4',
    );
    expect(clip({ movementPattern: 'squat', equipment: 'machine' })).toBe(
      '/exercise-media/ex-squat-1a2b3c4d.mp4',
    );
    expect(mediaFor(MANIFEST, { movementPattern: 'mobility', equipment: 'band' })?.pattern).toBe(
      true,
    );
  });

  it('marks clips of the render service as showing the pattern', () => {
    const media = mediaFor(MANIFEST, { slug: 'ex-front-squat', movementPattern: 'squat' });
    expect(media?.video).toBe('/exercise-media/auto-1a2b3c4d-1a2b3c4d.mp4');
    expect(media?.pattern).toBe(true);
  });

  it('has nothing without pattern clip or manifest', () => {
    expect(mediaFor(MANIFEST, { slug: 'ex-box-jump', movementPattern: 'jump' })).toBeNull();
    expect(mediaFor(MANIFEST, { slug: 'ex-x', movementPattern: 'unknown' })).toBeNull();
    expect(mediaFor(MANIFEST, null)).toBeNull();
    expect(mediaFor(null, { slug: 'ex-squat' })).toBeNull();
  });

  it('starts clips only without reduced motion and data saver', () => {
    expect(autoplayAllowed({ reduceMotion: false, saveData: false })).toBe(true);
    expect(autoplayAllowed({ reduceMotion: true, saveData: false })).toBe(false);
    expect(autoplayAllowed({ reduceMotion: false, saveData: true })).toBe(false);
  });

  it('treats an unusable manifest like none', () => {
    expect(parseManifest(MANIFEST)).toEqual(MANIFEST);
    expect(parseManifest({ version: 2, clips: {} })).toEqual({
      version: 2,
      clips: {},
      patterns: {},
      equipmentClasses: {},
    });
    expect(parseManifest(null)).toBeNull();
    expect(parseManifest({ version: 1, exercises: {} })).toBeNull();
    expect(parseManifest('<html>')).toBeNull();
  });
});
