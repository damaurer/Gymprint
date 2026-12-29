package app.gymprint.nutrition.service.reference;

import app.gymprint.net.OutboundHttp;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.text.Normalizer;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import tools.jackson.databind.json.JsonMapper;

/**
 * Sucht Nährwerte je 100 g im Internet (ADR 0128): fragt je Lebensmittel die zuständigen Quellen gleichzeitig, sortiert
 * nach Übereinstimmung der Bezeichnung und Nähe zur Schätzung und liefert höchstens {@link #MAX_RESULTS} Treffer. Fällt
 * eine Quelle aus oder ist sie nicht eingerichtet, fehlt nur ihr Beitrag. Antworten bleiben einen Tag im Speicher.
 * Suchbegriffe nie in Logs (TNFA-05).
 */
@Service
public class FoodReferenceService {

    private static final Logger LOG = LoggerFactory.getLogger(FoodReferenceService.class);

    /** Treffer je Lebensmittel, der beste zuerst. */
    public static final int MAX_RESULTS = 4;
    static final int MAX_NAME = 120;
    /** Mindestens dieser Anteil der gesuchten Wörter muss im Treffer stehen. */
    private static final double MIN_COVERAGE = 0.5;
    /** Unter diesem Unterschied (kcal je 100 g) stört auch ein großes Verhältnis nicht (Gurke 12 statt 25). */
    private static final int KCAL_TOLERANCE = 60;
    private static final Set<String> STOP_WORDS = Set.of("and", "with", "the", "for", "und", "mit", "der", "die", "das", "nfs", "food", "foods", "style");

    private record CacheKey(String source, String term) {}

    private final List<FoodSource> sources;
    private final FoodReferenceProperties properties;
    private final JsonMapper json;
    private final HttpClient http;
    private final Cache<CacheKey, List<FoodReference>> cache = Caffeine.newBuilder().maximumSize(500).expireAfterWrite(Duration.ofDays(1)).build();

    FoodReferenceService(List<FoodSource> sources, FoodReferenceProperties properties, JsonMapper json) {
        this.sources = List.copyOf(sources);
        this.properties = properties;
        this.json = json;
        this.http = OutboundHttp.external().connectTimeout(properties.timeout()).followRedirects(HttpClient.Redirect.NEVER).build();
    }

    /** Treffer je Anfrage in derselben Reihenfolge; ohne Treffer eine leere Liste, nie eine Ausnahme. */
    public List<List<FoodReference>> find(List<FoodQuery> queries) {
        List<List<CompletableFuture<List<FoodReference>>>> pending = queries.stream().map(this::search).toList();
        return pending.stream().map(parts -> parts.stream().map(CompletableFuture::join).flatMap(List::stream).limit(MAX_RESULTS).toList()).toList();
    }

    private List<CompletableFuture<List<FoodReference>>> search(FoodQuery query) {
        List<CompletableFuture<List<FoodReference>>> parts = new ArrayList<>();
        for (FoodSource source : sources) {
            String term = clean(source.term(query));
            if (term != null) {
                parts.add(load(source, term).thenApply(hits -> rank(term, query.estimateKcal(), hits)));
            }
        }
        return parts;
    }

    private CompletableFuture<List<FoodReference>> load(FoodSource source, String term) {
        CacheKey key = new CacheKey(source.key(), term.toLowerCase(Locale.ROOT));
        List<FoodReference> cached = cache.getIfPresent(key);
        if (cached != null) {
            return CompletableFuture.completedFuture(cached);
        }
        if (!source.acquire()) {
            LOG.info("Referenzwerte: Grenze der Quelle {} erreicht", source.key());
            return CompletableFuture.completedFuture(List.of());
        }
        HttpRequest request = HttpRequest.newBuilder(source.request(term), (name, value) -> true).header("Accept", "application/json").timeout(properties.timeout()).build();
        return http
            .sendAsync(request, HttpResponse.BodyHandlers.ofByteArray())
            .thenApply(response -> {
                if (response.statusCode() != 200) {
                    LOG.warn("Referenzwerte: Quelle {} antwortet mit {}", source.key(), response.statusCode());
                    return List.<FoodReference>of();
                }
                List<FoodReference> hits = List.copyOf(source.parse(json.readTree(response.body())));
                cache.put(key, hits);
                return hits;
            })
            // Zeitlimit auch für den Rumpf: das der Anfrage endet mit den Köpfen
            .completeOnTimeout(List.of(), properties.timeout().toMillis() * 2, java.util.concurrent.TimeUnit.MILLISECONDS)
            .exceptionally(e -> {
                Throwable cause = e.getCause() == null ? e : e.getCause();
                LOG.warn("Referenzwerte: Quelle {} nicht erreichbar ({})", source.key(), cause.getClass().getSimpleName());
                return List.of();
            });
    }

    /** Passende Treffer, der beste zuerst; gleiche Bezeichnungen nur einmal. */
    static List<FoodReference> rank(String term, Integer estimateKcal, List<FoodReference> hits) {
        Set<String> wanted = words(term);
        if (wanted.isEmpty()) {
            return List.of();
        }
        record Scored(FoodReference reference, double score) {}
        Set<String> names = new LinkedHashSet<>();
        return hits
            .stream()
            .map(hit -> {
                Set<String> found = words(hit.name());
                long matched = wanted.stream().filter(found::contains).count();
                double coverage = (double) matched / wanted.size();
                double deviation = estimateKcal == null ? 0 : Math.abs(hit.per100().kcal() - estimateKcal) / (double) Math.max(KCAL_TOLERANCE, Math.max(hit.per100().kcal(), estimateKcal));
                boolean plausible = estimateKcal == null || Math.abs(hit.per100().kcal() - estimateKcal) <= KCAL_TOLERANCE || deviation <= 0.5;
                // Mehr Übereinstimmung zuerst, dann nahe an der Schätzung, dann ohne viele Zusätze im Namen
                return coverage < MIN_COVERAGE || !plausible ? null : new Scored(hit, coverage - 0.5 * deviation - 0.02 * (found.size() - matched));
            })
            .filter(java.util.Objects::nonNull)
            .sorted(Comparator.comparingDouble(Scored::score).reversed())
            .map(Scored::reference)
            .filter(hit -> names.add(hit.name().toLowerCase(Locale.ROOT)))
            .limit(MAX_RESULTS)
            .toList();
    }

    /** Wörter ohne Akzente und einfache Mehrzahl, damit „tomatoes“ zu „tomato“ passt. */
    static Set<String> words(String text) {
        Set<String> words = new LinkedHashSet<>();
        for (String word : Normalizer.normalize(text, Normalizer.Form.NFD).replaceAll("\\p{M}", "").toLowerCase(Locale.ROOT).split("[^\\p{L}\\p{N}]+")) {
            if (word.length() < 3 || STOP_WORDS.contains(word)) {
                continue;
            }
            String singular = word;
            if (word.length() > 4 && word.endsWith("oes")) {
                singular = word.substring(0, word.length() - 2);
            } else if (word.length() > 4 && word.endsWith("ies")) {
                singular = word.substring(0, word.length() - 3) + "y";
            } else if (word.length() > 3 && word.endsWith("s") && !word.endsWith("ss")) {
                singular = word.substring(0, word.length() - 1);
            }
            words.add(singular);
        }
        return words;
    }

    /** Einzeiliger Text ohne Steuerzeichen, gekürzt; leer = {@code null}. */
    static String clean(String text) {
        if (text == null) {
            return null;
        }
        String plain = text.replaceAll("[\\p{Cntrl}<>]", " ").replaceAll("\\s+", " ").strip();
        if (plain.length() > MAX_NAME) {
            plain = plain.substring(0, MAX_NAME).strip();
        }
        return plain.isEmpty() ? null : plain;
    }

    static String base(URI url) {
        String base = url.toString();
        return base.endsWith("/") ? base.substring(0, base.length() - 1) : base;
    }
}
