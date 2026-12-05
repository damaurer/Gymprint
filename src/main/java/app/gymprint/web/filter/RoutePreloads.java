package app.gymprint.web.filter;

import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.springframework.core.io.ClassPathResource;
import org.springframework.web.util.HtmlUtils;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Vorabladen je Route (#278, ADR 0114): Für angemeldete Personen setzt {@link SpaWebFilter} in {@code index.html}
 * die Bausteine der aufgerufenen Seite als {@code modulepreload}, dazu die Abfragen von Konto und Einwilligung und die
 * Übersetzungen als {@code preload}. Der Browser lädt sie dann parallel zu {@code main.js}, statt erst nach dessen Start
 * in mehreren Wellen. Die Liste der Chunks je Route schreibt der Frontend-Build ({@code tools/route-preload.mjs}) nach
 * {@code route-preload.json}; fehlt sie (Build ohne Frontend), bleibt {@code index.html} unverändert.
 *
 * <p>Die Hinweise sind keine Sicherheitsfunktion: Sie nennen nur öffentliche Dateien und Abfragen, die die App ohnehin
 * sofort stellt. Über den Zugang entscheiden weiter Server und Guards.
 */
public final class RoutePreloads {

    static final String MANIFEST = "route-preload.json";

    /** Ohne Bindung an die Route: Die App fragt beim Start immer zuerst Konto und Einwilligung ab. */
    static final List<String> SIGNED_IN_FETCHES = List.of("/api/account", "/api/account/consent");

    /** Rückfallsprache der App ({@code DEFAULT_LANGUAGE}), sie lädt immer mit. */
    static final String FALLBACK_LANGUAGE = "de";

    static final Set<String> LANGUAGES = Set.of("de", "en");

    /** Cookie mit der Sprache des Geräts ({@code LANGUAGE_COOKIE} in {@code preferences.service.ts}). */
    static final String LANGUAGE_COOKIE = "gymprint-lang";

    private static final Pattern MAIN_SCRIPT = Pattern.compile("<script[^>]*\\ssrc=\"(main-[\\w-]+\\.js)\"");

    private final List<Route> routes;

    RoutePreloads(List<Route> routes) {
        this.routes = List.copyOf(routes);
    }

    /** Liest {@code route-preload.json} aus dem Klassenpfad; ohne Datei eine leere Liste. */
    static RoutePreloads load() {
        ClassPathResource resource = new ClassPathResource(MANIFEST);
        if (!resource.exists()) {
            return new RoutePreloads(List.of());
        }
        try (InputStream in = resource.getInputStream()) {
            return parse(JsonMapper.shared().readTree(in));
        } catch (IOException e) {
            throw new IllegalStateException("route-preload.json nicht lesbar", e);
        }
    }

    static RoutePreloads parse(JsonNode json) {
        List<Route> routes = new ArrayList<>();
        for (JsonNode route : json.path("routes")) {
            routes.add(
                new Route(
                    segments(route.path("path").asString("")),
                    strings(route.path("areas")),
                    strings(route.path("modules"))
                )
            );
        }
        return new RoutePreloads(routes);
    }

    /**
     * {@code <link>}-Elemente für den Kopf von {@code index.html}; leer ohne Anmeldung, damit Gäste weder Rahmen noch
     * Fachbereiche laden. Passt keine Route, bleiben nur Konto, Einwilligung und Grundtexte.
     *
     * <p>{@code main.js} steht im Körper und würde sonst erst nach allen Chunks der Seite angefordert; es kommt deshalb
     * zuerst und mit hoher Priorität, die Chunks der Seite mit niedriger. So startet die App, während die Seite noch
     * lädt (gedrosselt 0,7 bis 1 s früher fertig).
     */
    String links(String path, boolean signedIn, String deviceLanguage, String acceptLanguage, String mainScript) {
        if (!signedIn) {
            return "";
        }
        List<String> segments = segments(path);
        Route route = routes.stream().filter(candidate -> candidate.matches(segments)).findFirst().orElse(null);
        Set<String> languages = languages(deviceLanguage, acceptLanguage);
        StringBuilder html = new StringBuilder();
        if (mainScript != null) {
            html.append("<link rel=\"modulepreload\" fetchpriority=\"high\" href=\"").append(attr(mainScript)).append("\">");
        }
        SIGNED_IN_FETCHES.forEach(url -> html.append(fetch(url)));
        for (String language : languages) {
            html.append(fetch("/i18n/" + language + ".json"));
            if (route != null) {
                route.areas().forEach(area -> html.append(fetch("/i18n/" + area + "/" + language + ".json")));
            }
        }
        if (route != null) {
            route.modules().forEach(module -> html.append("<link rel=\"modulepreload\" fetchpriority=\"low\" href=\"").append(attr(module)).append("\">"));
        }
        return html.toString();
    }

    /**
     * Sprache des Geräts aus dem Cookie {@value #LANGUAGE_COOKIE} ({@code PreferencesService}), sonst wie
     * {@code detectLanguage} aus der ersten Angabe des Browsers; dazu immer die Rückfallsprache.
     */
    /** Name von {@code main.js} aus {@code index.html} ({@code <script src="main-….js" type="module">}), sonst {@code null}. */
    static String mainScript(String indexHtml) {
        Matcher matcher = MAIN_SCRIPT.matcher(indexHtml);
        return matcher.find() ? matcher.group(1) : null;
    }

    static Set<String> languages(String deviceLanguage, String acceptLanguage) {
        Set<String> languages = new LinkedHashSet<>();
        if (deviceLanguage != null && LANGUAGES.contains(deviceLanguage)) {
            languages.add(deviceLanguage);
        } else {
            String first = acceptLanguage == null ? "" : acceptLanguage.split(",")[0].trim();
            String primary = first.length() >= 2 ? first.substring(0, 2).toLowerCase(Locale.ROOT) : "";
            if (LANGUAGES.contains(primary)) {
                languages.add(primary);
            }
        }
        languages.add(FALLBACK_LANGUAGE);
        return languages;
    }

    private static String fetch(String url) {
        // `crossorigin` (anonymous) entspricht `fetch()` mit credentials 'same-origin': Der Aufruf der App nutzt die Antwort
        return "<link rel=\"preload\" as=\"fetch\" crossorigin href=\"" + attr(url) + "\">";
    }

    private static String attr(String value) {
        return HtmlUtils.htmlEscape(value);
    }

    private static List<String> segments(String path) {
        String clean = path.split("[?#]", 2)[0];
        List<String> segments = new ArrayList<>();
        for (String segment : clean.split("/")) {
            if (!segment.isEmpty()) {
                segments.add(segment);
            }
        }
        return segments;
    }

    private static List<String> strings(JsonNode array) {
        List<String> values = new ArrayList<>();
        array.forEach(value -> values.add(value.asString()));
        return values;
    }

    record Route(List<String> segments, List<String> areas, List<String> modules) {
        boolean matches(List<String> path) {
            if (path.size() != segments.size()) {
                return false;
            }
            for (int i = 0; i < segments.size(); i++) {
                if (!segments.get(i).startsWith(":") && !segments.get(i).equals(path.get(i))) {
                    return false;
                }
            }
            return true;
        }
    }
}
