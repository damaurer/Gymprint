package app.gymprint.admin.web.rest;

import app.gymprint.account.service.PrivacyNoticeDto;
import app.gymprint.account.service.PrivacyNoticeService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Datenschutzhinweise versioniert pflegen (FA-ADM-03, #45): Entwurf anlegen und ändern, aktivieren. Aktivierte
 * Fassungen sind unveränderlich (409 {@code error.privacy.noticeLocked}). Nur ROLE_ADMIN.
 */
@RestController
@RequestMapping("/api/admin/privacy-notices")
public class PrivacyNoticeAdminResource {

    /** Großzügig für einen langen Hinweistext, aber begrenzt. */
    static final int MAX_TEXT = 50_000;

    private final PrivacyNoticeService notices;

    public PrivacyNoticeAdminResource(PrivacyNoticeService notices) {
        this.notices = notices;
    }

    @GetMapping
    public List<PrivacyNoticeDto> list() {
        return notices.list();
    }

    @GetMapping("/{id}")
    public PrivacyNoticeDto get(@PathVariable UUID id) {
        return notices.get(id);
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public PrivacyNoticeDto create(@Valid @RequestBody DraftRequest request) {
        return notices.createDraft(request.textDe(), request.textEn());
    }

    @PutMapping("/{id}")
    public PrivacyNoticeDto change(@PathVariable UUID id, @Valid @RequestBody ChangeRequest request) {
        return notices.changeDraft(id, request.version(), request.textDe(), request.textEn());
    }

    /** Ab sofort aktuell; alle Personen müssen beim nächsten Online-Start erneut zustimmen. */
    @PostMapping("/{id}/activate")
    public PrivacyNoticeDto activate(@PathVariable UUID id) {
        return notices.activate(id);
    }

    public record DraftRequest(@NotBlank @Size(max = MAX_TEXT) String textDe, @NotBlank @Size(max = MAX_TEXT) String textEn) {}

    public record ChangeRequest(
        @NotNull Long version,
        @NotBlank @Size(max = MAX_TEXT) String textDe,
        @NotBlank @Size(max = MAX_TEXT) String textEn
    ) {}
}
