package app.gymprint.mobile.web.rest;

import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Rückkehr der Apps nach dem An- und Abmelden (ADR 0127). Normalerweise gibt das System diese Adressen an die App
 * weiter, deren Zugehörigkeit zur Domain es über {@link WellKnownResource} geprüft hat, und ruft sie nie auf. Kommt der
 * Browser doch hier an, führt der Server auf die Startseite, ohne den Anmeldecode zu lesen oder mitzugeben.
 */
@RestController
public class AppSignInReturnResource {

    /** Nach der Anmeldung; steht genau so im Realm am Client {@code gymprint-mobile}. */
    static final String CALLBACK = "/login/app/callback";

    /** Nach dem Abmelden; steht genau so im Realm am Client {@code gymprint-mobile}. */
    static final String SIGNED_OUT = "/login/app/signed-out";

    @GetMapping({ CALLBACK, SIGNED_OUT })
    public ResponseEntity<Void> returnedToTheBrowser() {
        return ResponseEntity.status(HttpStatus.SEE_OTHER).location(URI.create("/")).cacheControl(CacheControl.noStore()).build();
    }
}
