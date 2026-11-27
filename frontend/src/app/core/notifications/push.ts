/**
 * Regeln für Web Push im Client (#91, ADR 0064) ohne Angular: Plattform und Bezeichnung des Geräts, Anleitung bei
 * blockierter Erlaubnis und die Erlaubnisliste der Ziel-Routen (dieselbe steht in `sw.ts`).
 */

/** Plattform wie der Server sie speichert. */
export type PushPlatform = 'android' | 'ios' | 'windows' | 'macos' | 'linux' | 'other';

/** Browser für die Anleitung zur Freigabe. */
export type PushBrowser = 'chrome' | 'edge' | 'firefox' | 'safari' | 'samsung' | 'other';

/** Anleitung bei blockierter Erlaubnis (FA-NOTI-06); Schlüssel unter `settings.devices.blocked.<guide>`. */
export type BlockedGuide =
  | 'chromeAndroid'
  | 'firefoxAndroid'
  | 'samsung'
  | 'iosApp'
  | 'chromeDesktop'
  | 'edge'
  | 'firefox'
  | 'safariMac'
  | 'other';

export interface DeviceInfo {
  readonly platform: PushPlatform;
  readonly browser: PushBrowser;
}

/** Bereiche, die eine Benachrichtigung öffnen darf (FA-NOTI-04); alles andere öffnet die Startseite. */
export const PUSH_ROUTES = [
  '',
  'workout',
  'history',
  'coach',
  'plans',
  'program',
  'rivals',
  'statistics',
  'gyms',
  'settings',
] as const;

/** Interne Route aus der Erlaubnisliste, sonst `/`. */
export function pushTarget(url: unknown): string {
  if (typeof url !== 'string' || !url.startsWith('/') || url.startsWith('//') || url.includes('\\'))
    return '/';
  const area = url.slice(1).split(/[/?#]/)[0];
  return (PUSH_ROUTES as readonly string[]).includes(area) ? url : '/';
}

/** Plattform und Browser aus dem User-Agent; iPadOS meldet sich als Mac mit Touch. */
export function deviceInfo(userAgent: string, maxTouchPoints = 0): DeviceInfo {
  const ua = userAgent;
  let platform: PushPlatform = 'other';
  if (/Android/i.test(ua)) platform = 'android';
  else if (/iPhone|iPad|iPod/.test(ua) || (/Macintosh/.test(ua) && maxTouchPoints > 1))
    platform = 'ios';
  else if (/Windows/.test(ua)) platform = 'windows';
  else if (/Macintosh|Mac OS X/.test(ua)) platform = 'macos';
  else if (/Linux|CrOS/.test(ua)) platform = 'linux';

  let browser: PushBrowser = 'other';
  if (/SamsungBrowser/.test(ua)) browser = 'samsung';
  else if (/Edg\//.test(ua)) browser = 'edge';
  else if (/Firefox|FxiOS/.test(ua)) browser = 'firefox';
  else if (/Chrome|Chromium|CriOS/.test(ua)) browser = 'chrome';
  else if (/Safari/.test(ua)) browser = 'safari';
  return { platform, browser };
}

const PLATFORM_NAMES: Record<PushPlatform, string> = {
  android: 'Android',
  ios: 'iOS',
  windows: 'Windows',
  macos: 'macOS',
  linux: 'Linux',
  other: '',
};

const BROWSER_NAMES: Record<PushBrowser, string> = {
  chrome: 'Chrome',
  edge: 'Edge',
  firefox: 'Firefox',
  safari: 'Safari',
  samsung: 'Samsung Internet',
  other: '',
};

/**
 * Bezeichnung unter Einstellungen → Geräte, z. B. „Pixel 8 · Chrome“ (Modell aus den User-Agent-Hinweisen, wo der
 * Browser sie liefert) oder „Android · Chrome“. Eigennamen, deshalb nicht übersetzt.
 */
export function deviceLabel(info: DeviceInfo, model?: string | null): string {
  const first = model?.trim() || PLATFORM_NAMES[info.platform];
  return [first, BROWSER_NAMES[info.browser]].filter((part) => part).join(' · ') || 'Browser';
}

/** Welche Anleitung zur Freigabe passt. */
export function blockedGuide({ platform, browser }: DeviceInfo): BlockedGuide {
  if (platform === 'ios') return 'iosApp';
  if (platform === 'android') {
    if (browser === 'samsung') return 'samsung';
    if (browser === 'firefox') return 'firefoxAndroid';
    return 'chromeAndroid';
  }
  if (browser === 'edge') return 'edge';
  if (browser === 'firefox') return 'firefox';
  if (browser === 'safari') return 'safariMac';
  if (browser === 'chrome') return 'chromeDesktop';
  return 'other';
}

/** Gleiche Schlüssel? Vergleicht `applicationServerKey` (ArrayBuffer) mit dem Base64url-Text des Servers. */
export function sameKey(buffer: ArrayBuffer | null | undefined, base64Url: string): boolean {
  if (!buffer) return false;
  return toBase64Url(new Uint8Array(buffer)) === base64Url.replace(/=+$/, '');
}

export function fromBase64Url(value: string): Uint8Array<ArrayBuffer> {
  const base64 = value.replace(/-/g, '+').replace(/_/g, '/');
  const binary = atob(base64 + '='.repeat((4 - (base64.length % 4)) % 4));
  const bytes = new Uint8Array(new ArrayBuffer(binary.length));
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  return bytes;
}

export function toBase64Url(bytes: Uint8Array): string {
  let binary = '';
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}
