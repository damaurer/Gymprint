package app.gymprint.ai.service;

import java.io.IOException;
import java.net.ProxySelector;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import org.springframework.stereotype.Component;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Adapter für eine Suchschnittstelle im JSON-Format von SearXNG ({@code GET /search?q=…&format=json}, ADR 0075): ein
 * Aufruf je Suche, keine Abrufe der Trefferseiten. Übernommen werden nur Treffer mit {@code https}-Adresse, je Adresse
 * einmal, Text aus {@code content} ohne Markup, gekürzt. Weiterleitungen folgt der Client nicht.
 */
@Component
class SearxngWebSearch implements WebSearchPort {

    private final WebSearchProperties properties;
    private final JsonMapper json;
    private final HttpClient http;

    SearxngWebSearch(WebSearchProperties properties, JsonMapper json) {
        this.properties = properties;
        this.json = json;
        this.http = HttpClient.newBuilder().proxy(ProxySelector.getDefault()).connectTimeout(properties.timeout()).followRedirects(HttpClient.Redirect.NEVER).build();
    }

    @Override
    public boolean available() {
        return properties.enabled();
    }

    @Override
    public List<Hit> search(String query, String language, int limit) {
        if (!available()) {
            throw new WebSearchUnavailableException("not_configured");
        }
        String base = properties.url().toString();
        URI uri = URI.create(
            (base.endsWith("/") ? base : base + "/") +
            "search?format=json&safesearch=1&q=" +
            URLEncoder.encode(query, StandardCharsets.UTF_8) +
            "&language=" +
            ("en".equals(language) ? "en" : "de")
        );
        HttpRequest request = HttpRequest.newBuilder(uri).timeout(properties.timeout()).header("Accept", "application/json").GET().build();
        HttpResponse<byte[]> response;
        try {
            response = http.send(request, HttpResponse.BodyHandlers.ofByteArray());
        } catch (HttpTimeoutException e) {
            throw new WebSearchUnavailableException("timeout");
        } catch (IOException e) {
            throw new WebSearchUnavailableException("io");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new WebSearchUnavailableException("io");
        }
        if (response.statusCode() != 200) {
            throw new WebSearchUnavailableException("status");
        }
        JsonNode body;
        try {
            body = json.readTree(response.body());
        } catch (JacksonException e) {
            throw new WebSearchUnavailableException("response");
        }
        JsonNode results = body == null ? null : body.path("results");
        if (results == null || !results.isArray()) {
            throw new WebSearchUnavailableException("response");
        }
        int max = Math.max(1, Math.min(limit, properties.maxResults()));
        Set<String> seen = new LinkedHashSet<>();
        List<Hit> hits = new ArrayList<>();
        for (JsonNode result : results) {
            if (hits.size() >= max) {
                break;
            }
            String url = result.path("url").asString("").strip();
            if (!secure(url) || !seen.add(url)) {
                continue;
            }
            String title = clean(result.path("title").asString(""), 200);
            String text = clean(result.path("content").asString(""), properties.maxChars());
            if (text.isEmpty()) {
                continue;
            }
            hits.add(new Hit(url, title, text));
        }
        return hits;
    }

    /** Nur {@code https} mit Host, ohne Zugangsdaten, höchstens 500 Zeichen (Länge der Spalte). */
    static boolean secure(String url) {
        if (url.isEmpty() || url.length() > 500) {
            return false;
        }
        try {
            URI uri = URI.create(url);
            return "https".equals(uri.getScheme() == null ? null : uri.getScheme().toLowerCase(Locale.ROOT)) && uri.getHost() != null && uri.getRawUserInfo() == null;
        } catch (IllegalArgumentException e) {
            return false;
        }
    }

    /** Text ohne Tags und Steuerzeichen, Leerraum zusammengefasst, auf {@code max} Zeichen gekürzt. */
    static String clean(String text, int max) {
        String plain = text.replaceAll("<[^>]{0,200}>", " ").replaceAll("[\\p{Cntrl}&&[^\n]]", " ").replaceAll("\\s+", " ").strip();
        return plain.length() <= max ? plain : plain.substring(0, max).strip();
    }
}
