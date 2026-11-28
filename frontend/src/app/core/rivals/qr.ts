/**
 * QR-Code erzeugen und lesen (#117, ADR 0090). Beide Bibliotheken kommen erst mit dem ersten Aufruf (eigene Chunks,
 * nicht im Start-Bundle): `uqr` erzeugt die Module, `jsqr` liest Bilder, wo der Browser keinen `BarcodeDetector` kennt.
 * Kein Bild verlässt das Gerät, und keines wird gespeichert.
 */

/** Module eines QR-Codes als ein SVG-Pfad (je dunkles Modul ein Quadrat), mit Ruhezone. */
export interface QrPath {
  /** Kantenlänge in Modulen einschließlich Ruhezone. */
  readonly size: number;
  readonly path: string;
}

/** Ruhezone in Modulen (Norm: mindestens 4; der weiße Rahmen der Fläche ergänzt sie). */
const QUIET_ZONE = 2;

/** Erzeugt den Pfad; Fehlerkorrektur M reicht für einen Bildschirm. */
export async function qrPath(text: string): Promise<QrPath> {
  const { encode } = await import('uqr');
  const qr = encode(text, { ecc: 'M', border: QUIET_ZONE });
  let path = '';
  qr.data.forEach((row, y) =>
    row.forEach((dark, x) => {
      if (dark) path += `M${x} ${y}h1v1h-1z`;
    }),
  );
  return { size: qr.size, path };
}

/** Ausschnitt von `BarcodeDetector`, den die App nutzt. */
interface BarcodeDetectorLike {
  detect(source: CanvasImageSource): Promise<readonly { rawValue: string }[]>;
}
interface BarcodeDetectorClass {
  new (options: { formats: string[] }): BarcodeDetectorLike;
  getSupportedFormats?(): Promise<string[]>;
}

/** Liest einen QR-Code aus einem Videobild; `null`, solange keiner zu sehen ist. */
export type QrReader = (video: HTMLVideoElement) => Promise<string | null>;

/**
 * Leser für das Kamerabild: der eingebaute `BarcodeDetector`, sonst `jsqr` über eine verkleinerte Kopie des Bildes in
 * einem Canvas, das nie in die Seite kommt.
 */
export async function createQrReader(view: Window | null = globalThis.window): Promise<QrReader> {
  const Detector = (view as unknown as { BarcodeDetector?: BarcodeDetectorClass } | null)
    ?.BarcodeDetector;
  if (Detector) {
    const formats = (await Detector.getSupportedFormats?.().catch(() => [])) ?? ['qr_code'];
    if (formats.includes('qr_code')) {
      const detector = new Detector({ formats: ['qr_code'] });
      return async (video) => {
        if (video.readyState < 2) return null;
        const codes = await detector.detect(video).catch(() => []);
        return codes[0]?.rawValue ?? null;
      };
    }
  }
  return imageQrReader(view?.document ?? null);
}

/** Leser über `jsqr` (auch für Tests mit statischen Bildern). */
export async function imageQrReader(document: Document | null): Promise<QrReader> {
  const jsQR = await loadJsQr();
  const canvas = document?.createElement('canvas');
  const context = canvas?.getContext('2d', { willReadFrequently: true });
  return async (video) => {
    if (!canvas || !context || video.readyState < 2 || !video.videoWidth) return null;
    // Höchstens 640 Pixel an der langen Seite: reicht für einen Code im Rahmen und bleibt schnell
    const scale = Math.min(1, 640 / Math.max(video.videoWidth, video.videoHeight));
    canvas.width = Math.round(video.videoWidth * scale);
    canvas.height = Math.round(video.videoHeight * scale);
    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    const image = context.getImageData(0, 0, canvas.width, canvas.height);
    return decodeImage(jsQR, image);
  };
}

type JsQr = typeof import('jsqr').default;

/** `jsqr` ist ein UMD-Paket; je nach Auflösung liegt die Funktion unter `default` oder `default.default`. */
export async function loadJsQr(): Promise<JsQr> {
  const module = (await import('jsqr')) as unknown as { default: JsQr | { default: JsQr } };
  const value = module.default;
  return typeof value === 'function' ? value : value.default;
}

/** Liest einen QR-Code aus Bilddaten (dunkel auf hell und umgekehrt). */
export function decodeImage(jsQR: JsQr, image: ImageData): string | null {
  return (
    jsQR(image.data, image.width, image.height, { inversionAttempts: 'attemptBoth' })?.data ?? null
  );
}
