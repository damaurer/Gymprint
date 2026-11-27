package app.gymprint.importexport.web.rest;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.service.CurrentUserService;
import app.gymprint.importexport.service.ImportOptions;
import app.gymprint.importexport.service.ImportSummaryDto;
import app.gymprint.importexport.service.UserDataImportService;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * Import einer Sicherung (#94, FA-SET-07, docs/02 §3.4): Vorschau und Ausführung mit derselben Datei als Rumpf der
 * Anfrage (JSON, höchstens {@code gymprint.import.max-size}). Der Eigentümer kommt aus der Anmeldung, nie aus der
 * Datei. Verlangt die Einwilligung (WebConfiguration), obwohl der Pfad unter dem Konto liegt.
 */
@RestController
@RequestMapping("/api/account/import")
public class ImportResource {

    private final CurrentUserService currentUser;
    private final UserDataImportService imports;

    public ImportResource(CurrentUserService currentUser, UserDataImportService imports) {
        this.currentUser = currentUser;
        this.imports = imports;
    }

    /** Probelauf: was übernommen würde, was schon vorhanden ist, was nicht übernommen wird; schreibt nichts. */
    @PostMapping("/preview")
    @RateLimited(name = "account-import")
    public ImportSummaryDto preview(
        @RequestParam(name = "includeSettings", defaultValue = "false") boolean includeSettings,
        @RequestParam(name = "weightUnit", required = false) String weightUnit,
        HttpServletRequest request
    ) throws IOException {
        return imports.run(currentUser.ownerId(), request.getInputStream(), request.getContentLengthLong(), new ImportOptions(includeSettings, weightUnit), ImportMode.PREVIEW);
    }

    /** Ausführung in einer Transaktion; ein zweiter Import derselben Datei legt nichts doppelt an. */
    @PostMapping
    @RateLimited(name = "account-import")
    public ImportSummaryDto apply(
        @RequestParam(name = "includeSettings", defaultValue = "false") boolean includeSettings,
        @RequestParam(name = "weightUnit", required = false) String weightUnit,
        HttpServletRequest request
    ) throws IOException {
        return imports.run(currentUser.ownerId(), request.getInputStream(), request.getContentLengthLong(), new ImportOptions(includeSettings, weightUnit), ImportMode.APPLY);
    }
}
