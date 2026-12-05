package app.gymprint.program.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.program.service.ProgramReverts;
import java.util.UUID;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Rückkehr zu einer früheren Programmversion (#110, FA-PROG-18). Den Verlauf liest der Client aus dem Spiegel
 * ({@code program-version}, auch offline); Vorschau und Rückkehr gehen nur online, weil gegen den aktuellen Stand auf
 * dem Server gerechnet wird. Fremde Versionen ergeben 404.
 */
@RestController
@RequestMapping("/api/program/versions")
public class ProgramVersionResource {

    private final ProgramReverts reverts;
    private final CurrentUserService currentUser;

    public ProgramVersionResource(ProgramReverts reverts, CurrentUserService currentUser) {
        this.reverts = reverts;
        this.currentUser = currentUser;
    }

    /** Folgen der Rückkehr für das Bottom Sheet („3 Übungen ändern sich“). */
    @GetMapping("/{id}/revert")
    public ProgramReverts.Preview preview(@PathVariable UUID id) {
        return reverts.preview(currentUser.ownerId(), id);
    }

    /** Zu dieser Version zurückkehren: neue, von der Person angenommene Version mit Herkunft {@code reverted}. */
    @PostMapping("/{id}/revert")
    public ProgramReverts.Result revert(@PathVariable UUID id) {
        return reverts.revert(currentUser.ownerId(), id);
    }
}
