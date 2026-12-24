package app.gymprint.ai.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.ai.service.EquipmentPhotoService;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

/**
 * Geräteerkennung per Foto (#253, ADR 0109): der Körper ist das Bild selbst ({@code image/jpeg} oder
 * {@code image/png}), höchstens 3 MB; ohne Dateinamen, ohne weitere Angaben. Kein Agentenlauf, nichts wird gespeichert;
 * 503 ohne KI oder Modell. Eigene Ratenbegrenzung je Person ({@code equipment-photo}), zählt nicht zum Tageskontingent.
 *
 * <p>Ein ganzes Studio (ADR 0124): {@code POST /api/ai/equipment-photos} als {@code multipart/form-data} mit 1 bis
 * {@link EquipmentPhotoService#MAX_SURVEY_PHOTOS} Teilen {@code photo} (je JPEG oder PNG, höchstens 3 MB), ein
 * Modellaufruf für alle Fotos, eigene Ratenbegrenzung {@code equipment-survey}. Die Teile bleiben im Speicher
 * ({@code spring.servlet.multipart.file-size-threshold} über der Größe eines Fotos), nichts wird auf die Platte
 * geschrieben.
 */
@RestController
public class EquipmentPhotoResource {

    /** Größte angenommene Datei wie {@code EquipmentPhotoImage.MAX_BYTES}. */
    static final int MAX_BYTES = 3 * 1024 * 1024;

    private final EquipmentPhotoService service;
    private final CurrentUserService currentUser;

    public EquipmentPhotoResource(EquipmentPhotoService service, CurrentUserService currentUser) {
        this.service = service;
        this.currentUser = currentUser;
    }

    @RateLimited(name = "equipment-photo", key = RateLimitKey.USER)
    @PostMapping(path = "/api/ai/equipment-photo", consumes = { MediaType.IMAGE_JPEG_VALUE, MediaType.IMAGE_PNG_VALUE })
    public EquipmentPhotoService.Result recognize(HttpServletRequest request) throws IOException {
        if (request.getContentLengthLong() > MAX_BYTES) {
            throw invalid();
        }
        byte[] photo;
        try (InputStream in = request.getInputStream()) {
            photo = in.readNBytes(MAX_BYTES + 1);
        }
        if (photo.length > MAX_BYTES) {
            throw invalid();
        }
        return service.recognize(currentUser.ownerId(), photo);
    }

    @RateLimited(name = "equipment-survey", key = RateLimitKey.USER)
    @PostMapping(path = "/api/ai/equipment-photos", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public EquipmentPhotoService.Result survey(@RequestPart(name = "photo", required = false) List<MultipartFile> parts) throws IOException {
        if (parts == null || parts.isEmpty() || parts.size() > EquipmentPhotoService.MAX_SURVEY_PHOTOS) {
            throw invalid();
        }
        List<byte[]> photos = new ArrayList<>();
        for (MultipartFile part : parts) {
            String type = part.getContentType();
            if (part.getSize() > MAX_BYTES || type == null || !(type.startsWith(MediaType.IMAGE_JPEG_VALUE) || type.startsWith(MediaType.IMAGE_PNG_VALUE))) {
                throw invalid();
            }
            photos.add(part.getBytes());
        }
        return service.survey(currentUser.ownerId(), photos);
    }

    private static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.type("equipment-photo-invalid"), "error.ai.photoInvalid");
    }
}
