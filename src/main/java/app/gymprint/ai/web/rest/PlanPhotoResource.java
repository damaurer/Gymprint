package app.gymprint.ai.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.ai.service.PlanPhotoService;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.io.InputStream;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Trainingsplan vom Foto (ADR 0122): der Körper ist das Bild selbst ({@code image/jpeg} oder {@code image/png}),
 * höchstens 3 MB, ohne Dateinamen und ohne weitere Angaben. Antwort ist eine Vorschau der erkannten Pläne mit
 * zugeordneten Übungen; angelegt wird nichts. 503 ohne KI oder Modell, eigene Ratenbegrenzung je Person
 * ({@code plan-photo}), zählt nicht zum Tageskontingent.
 */
@RestController
public class PlanPhotoResource {

    /** Größte angenommene Datei wie {@code EquipmentPhotoImage.MAX_BYTES}. */
    static final int MAX_BYTES = 3 * 1024 * 1024;

    private final PlanPhotoService service;
    private final CurrentUserService currentUser;

    public PlanPhotoResource(PlanPhotoService service, CurrentUserService currentUser) {
        this.service = service;
        this.currentUser = currentUser;
    }

    @RateLimited(name = "plan-photo", key = RateLimitKey.USER)
    @PostMapping(path = "/api/ai/plan-photo", consumes = { MediaType.IMAGE_JPEG_VALUE, MediaType.IMAGE_PNG_VALUE })
    public PlanPhotoService.Result read(HttpServletRequest request) throws IOException {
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
        return service.read(currentUser.ownerId(), photo);
    }

    private static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.type("equipment-photo-invalid"), "error.ai.photoInvalid");
    }
}
