package app.gymprint.mobile.web.rest;

import app.gymprint.mobile.MobileAppProperties;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Verbindung zwischen Domain und Apps (ADR 0126): Android prüft über {@code assetlinks.json}, iOS über
 * {@code apple-app-site-association} die Verknüpfungen und gespeicherten Zugangsdaten. Ohne Anmeldung, ohne
 * Einwilligung, ohne Personenbezug.
 */
@RestController
public class WellKnownResource {

    /** Pfade, die nie die App öffnen: Anmeldung, Schnittstellen, Betrieb und Administration (nur in der PWA). */
    static final List<String> EXCLUDED_FROM_APP = List.of(
        "/api/*",
        "/oauth2/*",
        "/login/*",
        "/login",
        "/logout",
        "/management/*",
        "/admin",
        "/admin/*",
        "/.well-known/*"
    );

    private static final CacheControl CACHE = CacheControl.maxAge(Duration.ofHours(1)).cachePublic();

    private final MobileAppProperties properties;

    public WellKnownResource(MobileAppProperties properties) {
        this.properties = properties;
    }

    @GetMapping(value = "/.well-known/assetlinks.json", produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<List<Map<String, Object>>> assetLinks() {
        MobileAppProperties.Android android = properties.android();
        if (!android.configured()) {
            throw new NotFoundException();
        }
        Map<String, Object> statement = Map.of(
            "relation",
            List.of("delegate_permission/common.handle_all_urls", "delegate_permission/common.get_login_creds"),
            "target",
            Map.of("namespace", "android_app", "package_name", android.packageName(), "sha256_cert_fingerprints", android.certFingerprints())
        );
        return ResponseEntity.ok().cacheControl(CACHE).body(List.of(statement));
    }

    @GetMapping(value = "/.well-known/apple-app-site-association", produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<Map<String, Object>> appleAppSiteAssociation() {
        if (!properties.ios().configured()) {
            throw new NotFoundException();
        }
        List<String> appIds = properties.ios().appIds();
        List<Map<String, Object>> components = new ArrayList<>();
        // Vor den Ausnahmen, denn iOS nimmt den ersten Treffer: Rückkehr nach dem Anmelden (ADR 0127)
        components.add(Map.of("/", AppSignInReturnResource.CALLBACK));
        components.add(Map.of("/", AppSignInReturnResource.SIGNED_OUT));
        EXCLUDED_FROM_APP.forEach(path -> components.add(Map.of("/", path, "exclude", true)));
        components.add(Map.of("/", "/*"));
        Map<String, Object> body = Map.of(
            "applinks",
            Map.of("details", List.of(Map.of("appIDs", appIds, "components", components))),
            "webcredentials",
            Map.of("apps", appIds)
        );
        return ResponseEntity.ok().cacheControl(CACHE).body(body);
    }
}
