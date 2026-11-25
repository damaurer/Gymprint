package app.gymprint.account.web.rest;

import app.gymprint.account.service.ConsentService;
import app.gymprint.account.service.ConsentStatusDto;
import app.gymprint.account.service.CurrentUserService;
import app.gymprint.account.web.ConsentRequiredInterceptor;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Einwilligung in die Datenschutzhinweise (FA-AUTH-06, #45). Die Bestätigung braucht eine Verbindung; offline gilt
 * die zuletzt bestätigte Fassung weiter (der Client fragt beim nächsten Online-Start).
 */
@RestController
@RequestMapping("/api/account/consent")
public class ConsentResource {

    private final CurrentUserService currentUser;
    private final ConsentService consents;

    public ConsentResource(CurrentUserService currentUser, ConsentService consents) {
        this.currentUser = currentUser;
        this.consents = consents;
    }

    @GetMapping
    public ConsentStatusDto status() {
        return consents.status(currentUser.ownerId());
    }

    /** Bestätigt die gelesene Fassung; ist sie nicht mehr aktuell, 409 mit {@code error.privacy.consentOutdated}. */
    @PostMapping
    public ConsentStatusDto accept(@Valid @RequestBody ConsentRequest request, HttpServletRequest http) {
        ConsentStatusDto status = consents.accept(currentUser.ownerId(), request.noticeVersion());
        ConsentRequiredInterceptor.remember(http, status.acceptedVersion());
        return status;
    }

    public record ConsentRequest(@NotNull @Min(1) Integer noticeVersion) {}
}
