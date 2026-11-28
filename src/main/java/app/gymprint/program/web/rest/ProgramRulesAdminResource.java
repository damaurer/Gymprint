package app.gymprint.program.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.admin.service.AdminAuditService;
import app.gymprint.program.service.ProgramRules;
import app.gymprint.program.service.ProgramRulesService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Administration „Planaktualisierung“ (#110, FA-ADM-09, docs/03 A13): Regeln lesen und ändern, Änderungsprotokoll. Nur
 * {@code ROLE_ADMIN} ({@code /api/admin/**}). Die Werte gelten ab dem nächsten Nachtlauf bzw. der nächsten Anforderung.
 */
@RestController
@RequestMapping("/api/admin/program-rules")
public class ProgramRulesAdminResource {

    private final ProgramRulesService rules;
    private final CurrentUserService currentUser;

    public ProgramRulesAdminResource(ProgramRulesService rules, CurrentUserService currentUser) {
        this.rules = rules;
        this.currentUser = currentUser;
    }

    /** Regeln mit Stand, Standardwerten und Protokoll. */
    public record Overview(long version, ProgramRules rules, ProgramRules defaults, List<AdminAuditService.AuditEventDto> history) {}

    public record ChangeRequest(@NotNull Long version, @NotNull @Valid ProgramRules rules) {}

    @GetMapping
    public Overview overview() {
        return of(rules.overview());
    }

    @PutMapping
    public Overview change(@Valid @RequestBody ChangeRequest request) {
        return of(rules.change(currentUser.ownerId(), request.version(), request.rules()));
    }

    private Overview of(ProgramRulesService.Current current) {
        return new Overview(current.version(), current.rules(), current.defaults(), rules.history(50));
    }
}
