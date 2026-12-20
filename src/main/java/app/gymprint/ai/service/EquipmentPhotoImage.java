package app.gymprint.ai.service;

import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.awt.Graphics2D;
import java.awt.RenderingHints;
import java.awt.image.BufferedImage;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.Iterator;
import java.util.Locale;
import java.util.Set;
import javax.imageio.IIOImage;
import javax.imageio.ImageIO;
import javax.imageio.ImageReader;
import javax.imageio.ImageWriteParam;
import javax.imageio.ImageWriter;
import javax.imageio.stream.ImageInputStream;
import javax.imageio.stream.ImageOutputStream;
import org.springframework.http.HttpStatus;

/**
 * Bereitet ein Foto für die Geräteerkennung vor (#253, docs/02 §3.7.16 „Bilder“): Der Client verkleinert und kodiert
 * schon neu; der Server verlässt sich nicht darauf und dekodiert das Bild selbst (nur JPEG und PNG, Abmessungen werden
 * vor dem Dekodieren geprüft), verkleinert auf höchstens {@link #MAX_EDGE} px lange Kante und kodiert es als JPEG ohne
 * Metadaten neu. Was hinausgeht, sind damit nur Pixel: kein EXIF, kein GPS, keine Gerätekennung, keine Kommentare.
 * Gespeichert wird nichts.
 */
final class EquipmentPhotoImage {

    /** Größte angenommene Datei (der Client schickt etwa 150 bis 400 KB). */
    static final int MAX_BYTES = 3 * 1024 * 1024;
    /** Lange Kante des gesendeten Bildes. */
    static final int MAX_EDGE = 1024;
    /** Größte angenommene Abmessung und Pixelzahl vor dem Dekodieren (Schutz vor Dekompressionsbomben). */
    static final int MAX_SOURCE_EDGE = 8192;
    static final long MAX_SOURCE_PIXELS = 40_000_000L;
    private static final Set<String> FORMATS = Set.of("jpeg", "png");
    private static final float QUALITY = 0.85f;

    private EquipmentPhotoImage() {}

    /** Ungültiges, zu großes oder nicht lesbares Bild (400, ohne Inhalt in der Meldung). */
    static final class InvalidPhotoException extends GymprintException {

        InvalidPhotoException() {
            super(HttpStatus.BAD_REQUEST, ProblemTypes.type("equipment-photo-invalid"), "error.ai.photoInvalid");
        }
    }

    /** Neu kodiertes JPEG ohne Metadaten, lange Kante höchstens {@link #MAX_EDGE}. */
    static byte[] sanitize(byte[] input) {
        return sanitize(input, MAX_EDGE);
    }

    /**
     * Wie {@link #sanitize(byte[])} mit eigener langer Kante: Fotos eines Trainingsplans (ADR 0122) brauchen mehr
     * Pixel, damit kleine Schrift lesbar bleibt.
     */
    static byte[] sanitize(byte[] input, int maxEdge) {
        if (input == null || input.length == 0 || input.length > MAX_BYTES) {
            throw new InvalidPhotoException();
        }
        BufferedImage source = decode(input);
        int width = source.getWidth();
        int height = source.getHeight();
        double scale = Math.min(1.0, (double) maxEdge / Math.max(width, height));
        int targetWidth = Math.max(1, (int) Math.round(width * scale));
        int targetHeight = Math.max(1, (int) Math.round(height * scale));
        BufferedImage target = new BufferedImage(targetWidth, targetHeight, BufferedImage.TYPE_INT_RGB);
        Graphics2D graphics = target.createGraphics();
        try {
            graphics.setRenderingHint(RenderingHints.KEY_INTERPOLATION, RenderingHints.VALUE_INTERPOLATION_BILINEAR);
            graphics.setRenderingHint(RenderingHints.KEY_RENDERING, RenderingHints.VALUE_RENDER_QUALITY);
            // Transparenz (PNG) auf Weiß, JPEG kennt keinen Alphakanal
            graphics.setColor(java.awt.Color.WHITE);
            graphics.fillRect(0, 0, targetWidth, targetHeight);
            graphics.drawImage(source, 0, 0, targetWidth, targetHeight, null);
        } finally {
            graphics.dispose();
        }
        return encode(target);
    }

    private static BufferedImage decode(byte[] input) {
        try (ImageInputStream stream = ImageIO.createImageInputStream(new ByteArrayInputStream(input))) {
            if (stream == null) {
                throw new InvalidPhotoException();
            }
            Iterator<ImageReader> readers = ImageIO.getImageReaders(stream);
            if (!readers.hasNext()) {
                throw new InvalidPhotoException();
            }
            ImageReader reader = readers.next();
            try {
                if (!FORMATS.contains(reader.getFormatName().toLowerCase(Locale.ROOT))) {
                    throw new InvalidPhotoException();
                }
                reader.setInput(stream, true, true);
                int width = reader.getWidth(0);
                int height = reader.getHeight(0);
                if (width < 1 || height < 1 || width > MAX_SOURCE_EDGE || height > MAX_SOURCE_EDGE || (long) width * height > MAX_SOURCE_PIXELS) {
                    throw new InvalidPhotoException();
                }
                BufferedImage image = reader.read(0);
                if (image == null) {
                    throw new InvalidPhotoException();
                }
                return image;
            } finally {
                reader.dispose();
            }
        } catch (IOException | RuntimeException e) {
            if (e instanceof InvalidPhotoException invalid) {
                throw invalid;
            }
            throw new InvalidPhotoException();
        }
    }

    private static byte[] encode(BufferedImage image) {
        ImageWriter writer = ImageIO.getImageWritersByFormatName("jpeg").next();
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        try (ImageOutputStream stream = ImageIO.createImageOutputStream(out)) {
            writer.setOutput(stream);
            ImageWriteParam param = writer.getDefaultWriteParam();
            param.setCompressionMode(ImageWriteParam.MODE_EXPLICIT);
            param.setCompressionQuality(QUALITY);
            // Ohne Metadaten: ImageIO schreibt dann nur den JFIF-Kopf
            writer.write(null, new IIOImage(image, null, null), param);
        } catch (IOException e) {
            throw new IllegalStateException("JPEG encoding failed", e);
        } finally {
            writer.dispose();
        }
        return out.toByteArray();
    }
}
