package app.gymprint.account.web;

import app.gymprint.account.service.ConsentRequiredException;
import app.gymprint.account.service.ConsentService;
import app.gymprint.account.service.CurrentUserService;
import app.gymprint.account.service.PrivacyNoticeService;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.util.Objects;
import org.springframework.web.servlet.HandlerInterceptor;

/**
 * Fachendpunkte erst nach Einwilligung in die aktuellen Datenschutzhinweise (FA-AUTH-06, #45); sonst 403 mit dem
 * Problemtyp {@code consent-required}, und der Client leitet auf die Hinweise um. Ausgenommen sind Konto, öffentliche
 * Endpunkte und die Administration ({@code WebConfiguration}).
 *
 * <p>Die bestätigte Nummer merkt sich die Sitzung, damit nicht jede Anfrage die Datenbank fragt. Mit einer neuen
 * Fassung passt sie nicht mehr, dann wird einmal nachgeschlagen.
 */
public class ConsentRequiredInterceptor implements HandlerInterceptor {

    private static final String SESSION_ATTRIBUTE = ConsentRequiredInterceptor.class.getName() + ".ACCEPTED_VERSION";

    private final CurrentUserService currentUser;
    private final ConsentService consents;
    private final PrivacyNoticeService notices;

    public ConsentRequiredInterceptor(CurrentUserService currentUser, ConsentService consents, PrivacyNoticeService notices) {
        this.currentUser = currentUser;
        this.consents = consents;
        this.notices = notices;
    }

    @Override
    public boolean preHandle(HttpServletRequest request, HttpServletResponse response, Object handler) {
        Integer current = notices.currentVersion();
        if (current == null) {
            // Noch keine Fassung aktiviert: nichts zu bestätigen
            return true;
        }
        HttpSession session = request.getSession(false);
        if (session != null && Objects.equals(session.getAttribute(SESSION_ATTRIBUTE), current)) {
            return true;
        }
        if (!consents.hasAccepted(currentUser.ownerId(), current)) {
            throw new ConsentRequiredException();
        }
        remember(request, current);
        return true;
    }

    /** Merkt sich die bestätigte Fassung in der Sitzung, z. B. direkt nach der Bestätigung. */
    public static void remember(HttpServletRequest request, Integer acceptedVersion) {
        HttpSession session = request.getSession(false);
        if (session != null && acceptedVersion != null) {
            session.setAttribute(SESSION_ATTRIBUTE, acceptedVersion);
        }
    }
}
