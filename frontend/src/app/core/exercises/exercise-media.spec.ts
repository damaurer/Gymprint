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
    'ex-curl': entry('clip-1a2b3c4d'),
    'ex-hammercurl': entry('clip-1a2b3c4d'),
  },
};

describe('exercise media', () => {
  it('resolves the own clip of the exercise and still image by slug', () => {
    expect(mediaFor(MANIFEST, { slug: 'ex-curl' })).toEqual({
      webm: '/exercise-media/clip-1a2b3c4d-9a8b7c6d.webm',
      video: '/exercise-media/clip-1a2b3c4d-1a2b3c4d.mp4',
      poster: '/exercise-media/clip-1a2b3c4d-5e6f7a8b.webp',
      durationMs: 2083,
    });
    expect(mediaFor(MANIFEST, { slug: 'ex-hammercurl' })?.video).toBe(
      '/exercise-media/clip-1a2b3c4d-1a2b3c4d.mp4',
    );
  });

  it('never falls back to another clip, so every animation matches the description', () => {
    const legacy = {
      ...MANIFEST,
      clips: { ...MANIFEST.clips, 'pattern-squat': entry('pattern-squat') },
      patterns: { squat: { default: 'pattern-squat' } },
    };
    expect(mediaFor(parseManifest(legacy), { slug: 'ex-front-squat' })).toBeNull();
    expect(mediaFor(MANIFEST, { slug: null })).toBeNull();
    expect(mediaFor(MANIFEST, { slug: 'constructor' })).toBeNull();
    expect(mediaFor(MANIFEST, null)).toBeNull();
    expect(mediaFor(null, { slug: 'ex-curl' })).toBeNull();
  });

  it('starts clips only without reduced motion and data saver', () => {
    expect(autoplayAllowed({ reduceMotion: false, saveData: false })).toBe(true);
    expect(autoplayAllowed({ reduceMotion: true, saveData: false })).toBe(false);
    expect(autoplayAllowed({ reduceMotion: false, saveData: true })).toBe(false);
  });

  it('treats an unusable manifest like none and keeps only the clips', () => {
    expect(parseManifest(MANIFEST)).toEqual(MANIFEST);
    expect(parseManifest({ version: 2, clips: {}, patterns: { squat: {} } })).toEqual({
      version: 2,
      clips: {},
    });
    expect(parseManifest(null)).toBeNull();
    expect(parseManifest({ version: 1, exercises: {} })).toBeNull();
    expect(parseManifest('<html>')).toBeNull();
  });
});
