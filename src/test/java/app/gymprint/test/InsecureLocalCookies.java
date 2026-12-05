package app.gymprint.test;

import java.net.CookieHandler;
import java.net.URI;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Minimaler Cookie-Speicher je Host und Port. Keycloak setzt seine Sitzungs-Cookies mit {@code Secure}; Browser senden
 * sie an localhost auch über HTTP, {@link java.net.CookieManager} nicht. Pfade und Ablauf spielen im Test keine Rolle.
 */
public final class InsecureLocalCookies extends CookieHandler {

    private final Map<String, Map<String, String>> cookies = new ConcurrentHashMap<>();

    @Override
    public Map<String, List<String>> get(URI uri, Map<String, List<String>> requestHeaders) {
        Map<String, String> stored = cookies.getOrDefault(key(uri), Map.of());
        if (stored.isEmpty()) {
            return Map.of();
        }
        List<String> pairs = stored.entrySet().stream().map(cookie -> cookie.getKey() + "=" + cookie.getValue()).toList();
        return Map.of("Cookie", List.of(String.join("; ", pairs)));
    }

    @Override
    public void put(URI uri, Map<String, List<String>> responseHeaders) {
        Map<String, String> stored = cookies.computeIfAbsent(key(uri), host -> new LinkedHashMap<>());
        responseHeaders.forEach((name, values) -> {
            if ("Set-Cookie".equalsIgnoreCase(name)) {
                for (String value : values) {
                    String pair = value.split(";", 2)[0];
                    int separator = pair.indexOf('=');
                    String cookieName = pair.substring(0, separator).trim();
                    String cookieValue = pair.substring(separator + 1).trim();
                    boolean expired = value.toLowerCase().contains("max-age=0");
                    if (expired || cookieValue.isEmpty()) {
                        stored.remove(cookieName);
                    } else {
                        stored.put(cookieName, cookieValue);
                    }
                }
            }
        });
    }

    private static String key(URI uri) {
        return uri.getHost() + ":" + uri.getPort();
    }
}
