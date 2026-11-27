package app.gymprint.notification.service;

import app.gymprint.notification.domain.PushSubscription;
import java.net.URI;
import java.net.URISyntaxException;
import java.util.List;
import java.util.Locale;
import org.springframework.stereotype.Component;

/**
 * Freigabeliste der Push-Dienste (#91, docs/02 §1 „ausgehende Verbindungen“): Der Server sendet nur an Endpoints dieser
 * Dienste, damit ein angemeldetes Konto ihn nicht an beliebige Adressen schicken kann (SSRF).
 */
@Component
public class PushEndpoints {

    private final List<String> allowedHosts;
    private final boolean allowInsecure;

    public PushEndpoints(PushProperties properties) {
        this.allowedHosts = properties.allowedHosts().stream().map(host -> host.strip().toLowerCase(Locale.ROOT)).filter(host -> !host.isEmpty()).toList();
        this.allowInsecure = properties.allowInsecure();
    }

    /** Die geprüfte Adresse oder {@code null}, wenn sie nicht erlaubt ist. */
    public URI parse(String endpoint) {
        if (endpoint == null || endpoint.length() > PushSubscription.ENDPOINT_LENGTH) {
            return null;
        }
        URI uri;
        try {
            uri = new URI(endpoint);
        } catch (URISyntaxException e) {
            return null;
        }
        String scheme = uri.getScheme() == null ? "" : uri.getScheme().toLowerCase(Locale.ROOT);
        boolean schemeAllowed = "https".equals(scheme) || (allowInsecure && "http".equals(scheme));
        if (!schemeAllowed || uri.getRawUserInfo() != null || uri.getHost() == null || uri.getRawFragment() != null) {
            return null;
        }
        String host = uri.getHost().toLowerCase(Locale.ROOT);
        boolean hostAllowed = allowedHosts.stream().anyMatch(allowed -> allowed.startsWith(".") ? host.endsWith(allowed) : host.equals(allowed));
        return hostAllowed ? uri : null;
    }
}
