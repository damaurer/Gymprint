package app.gymprint.ai.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.ai.service.FoodPhotoService;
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
 * Essen per Foto (ADR 0128): der Körper ist das Bild selbst ({@code image/jpeg} oder {@code image/png}), höchstens
 * 3 MB, ohne Dateinamen und ohne weitere Angaben. Antwort sind die erkannten Lebensmittel mit Menge und Nährwerten je
 * 100 g; eingetragen wird nichts. 503 ohne KI oder Modell, eigene Ratenbegrenzung je Person ({@code food-photo}), zählt
 * nicht zum Tageskontingent.
 */
@RestController
public class FoodPhotoResource {

    /** Größte angenommene Datei wie {@code EquipmentPhotoImage.MAX_BYTES}. */
    static final int MAX_BYTES = 3 * 1024 * 1024;

    private final FoodPhotoService service;
    private final CurrentUserService currentUser;

    public FoodPhotoResource(FoodPhotoService service, CurrentUserService currentUser) {
        this.service = service;
        this.currentUser = currentUser;
    }

    @RateLimited(name = "food-photo", key = RateLimitKey.USER)
    @PostMapping(path = "/api/ai/food-photo", consumes = { MediaType.IMAGE_JPEG_VALUE, MediaType.IMAGE_PNG_VALUE })
    public FoodPhotoService.Result recognize(HttpServletRequest request) throws IOException {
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

    private static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.type("equipment-photo-invalid"), "error.ai.photoInvalid");
    }
}
