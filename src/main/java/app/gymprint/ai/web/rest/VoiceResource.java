package app.gymprint.ai.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.ai.service.VoiceInterpretService;
import app.gymprint.ai.service.VoiceInterpretation;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Befehlsauswertung der Sprachsteuerung (#113, docs/02 §4.3a Stufe 3): nur Text, der den Vorfilter auf dem Gerät
 * passiert hat, nie Audio. Kein Agentenlauf, keine Werkzeuge, nichts wird gespeichert; 503 ohne Trainer oder Modell
 * (der Client nimmt dann die Grundbefehle). Eigene Ratenbegrenzung je Person, zählt nicht zum Tageskontingent.
 */
@RestController
@RequestMapping("/api/voice")
public class VoiceResource {

    private final VoiceInterpretService service;
    private final CurrentUserService currentUser;

    public VoiceResource(VoiceInterpretService service, CurrentUserService currentUser) {
        this.service = service;
        this.currentUser = currentUser;
    }

    /** Höchstzahl der Geräteeinstellungen je Übung wie {@code SETTING_LIMITS.entries} im Client (ADR 0044). */
    static final int MAX_EQUIPMENT_NAMES = 20;

    public record InterpretRequest(
        @NotBlank @Size(max = 300) String text,
        @Pattern(regexp = "de|en") String language,
        UUID exerciseId,
        @Pattern(regexp = "[a-z_]{1,30}") String trackingType,
        @Min(1) @Max(100) Integer setNumber,
        @Min(1) @Max(100) Integer setCount,
        @Pattern(regexp = "left|right") String side,
        @Size(max = 10) Map<@Size(max = 30) String, Double> target,
        @Size(max = 10) Map<@Size(max = 30) String, Double> shown,
        @Size(max = 10) Map<@Size(max = 30) String, Double> last,
        @Pattern(regexp = "kg|lbs") String unit,
        @Size(max = MAX_EQUIPMENT_NAMES) List<@NotBlank @Size(max = 40) String> equipmentNames,
        Boolean resting,
        @Min(0) @Max(36_000) Integer restSeconds,
        Boolean expectsAnswer
    ) {}

    @RateLimited(name = "voice-interpret", key = RateLimitKey.USER)
    @PostMapping("/interpret")
    public VoiceInterpretation interpret(@Valid @RequestBody InterpretRequest request) {
        return service.interpret(
            currentUser.ownerId(),
            new VoiceInterpretService.Request(
                request.text().strip(),
                request.language() == null ? "de" : request.language(),
                request.exerciseId(),
                request.trackingType(),
                request.setNumber(),
                request.setCount(),
                request.side(),
                request.target(),
                request.shown(),
                request.last(),
                request.unit(),
                request.equipmentNames(),
                request.resting(),
                request.restSeconds(),
                request.expectsAnswer()
            )
        );
    }
}
