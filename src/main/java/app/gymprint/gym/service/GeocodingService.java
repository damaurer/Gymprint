package app.gymprint.gym.service;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.math.BigDecimal;
import java.time.Clock;
import java.math.RoundingMode;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.Set;
import java.util.function.Function;
import org.springframework.context.i18n.LocaleContextHolder;
import org.springframework.stereotype.Service;
import tools.jackson.databind.json.JsonMapper;

/**
 * Geokodierung beim Anlegen eines Gyms (#81, FA-GYM-25, E-23, docs/02 §3.7.11): Adressvorschläge während der Eingabe,
 * Rückwärtssuche zum Standort und das Ermitteln fehlender Koordinaten aus der Adresse. Alles läuft über den selbst
 * betriebenen Photon-Dienst; der Browser spricht ihn nie an.
 *
 * <p>Suchtexte und Koordinaten werden weder protokolliert noch gespeichert noch zwischengespeichert. Metriken tragen
 * nur Art der Anfrage und Ergebnis. Fällt Photon aus, ergibt das {@link GeoUnavailableException}; der Endpunkt macht
 * daraus 503, das Nachtragen versucht es später erneut.
 */
@Service
public class GeocodingService {

    /** Mindestlänge eines Suchtexts (docs/02 §3.7.11). */
    public static final int MIN_QUERY_LENGTH = 3;

    public static final int MAX_QUERY_LENGTH = 200;

    /** Sprachen, die Photon kennt; sonst Deutsch. */
    private static final Set<String> LANGUAGES = Set.of("de", "en", "fr", "it");

    /** Rückwärtssuche: nächste Adresse höchstens so weit entfernt. */
    private static final double REVERSE_RADIUS_KM = 0.25;

    /** Rückwärtssuche braucht die genaue Lage (Hausnummer), Koordinaten nur auf etwa einen Meter gerundet. */
    private static final int REVERSE_DECIMALS = 5;

    private final GeoProperties properties;
    private final Optional<PhotonClient> photon;
    private final GeoCircuitBreaker breaker;
    private final MeterRegistry meters;

    public GeocodingService(GeoProperties properties, JsonMapper json, Clock clock, MeterRegistry meters) {
        this.properties = properties;
        this.photon = properties.enabled() ? Optional.of(new PhotonClient(properties.photonUrl(), properties.timeout(), json)) : Optional.empty();
        this.breaker = new GeoCircuitBreaker(clock, properties.failureThreshold(), properties.openDuration());
        this.meters = meters;
    }

    /** Ist Photon eingerichtet? */
    public boolean enabled() {
        return photon.isPresent();
    }

    /**
     * Stand von Photon für Gesundheit und Metriken; am Ausfallschutz vorbei, damit die Überwachung auch während eines
     * Ausfalls sieht, wann Photon wieder da ist.
     */
    public PhotonClient.Status status() {
        PhotonClient client = photon.orElseThrow(() -> new GeoUnavailableException("disabled"));
        Timer.Sample sample = Timer.start(meters);
        String outcome = "success";
        try {
            return client.status();
        } catch (GeoUnavailableException e) {
            outcome = e.reason();
            throw e;
        } finally {
            sample.stop(Timer.builder("gymprint.geo.requests").description("Anfragen an Photon").tag("operation", "status").tag("outcome", outcome).register(meters));
        }
    }

    /**
     * Vorschläge zu einem Suchtext, nur aus den erlaubten Ländern; mit Standort nach Nähe sortiert. Der Standort wird
     * vorher auf {@code bias-decimals} gerundet.
     */
    public List<GeoAddress> suggest(String text, Double latitude, Double longitude) {
        String query = text == null ? "" : text.strip();
        if (query.length() < MIN_QUERY_LENGTH) {
            return List.of();
        }
        Double lat = latitude == null || longitude == null ? null : round(latitude, properties.biasDecimals());
        Double lon = latitude == null || longitude == null ? null : round(longitude, properties.biasDecimals());
        // Etwas mehr anfragen, weil Treffer außerhalb der Länder herausfallen (die Begrenzung ist ein Rechteck)
        int limit = Math.min(10, properties.maxResults() * 2);
        return call("suggest", client -> client.search(query, lat, lon, language(), properties.bbox(), limit))
            .stream()
            .filter(this::allowed)
            .distinct()
            .limit(properties.maxResults())
            .toList();
    }

    /** Adresse zu einem Standort (nächste zuerst); leer, wenn dort keine bekannt ist. */
    public Optional<GeoAddress> reverse(double latitude, double longitude) {
        if (!properties.contains(latitude, longitude)) {
            return Optional.empty();
        }
        double lat = round(latitude, REVERSE_DECIMALS);
        double lon = round(longitude, REVERSE_DECIMALS);
        return call("reverse", client -> client.reverse(lat, lon, language(), REVERSE_RADIUS_KM, 1)).stream().filter(this::allowed).findFirst();
    }

    /**
     * Koordinaten zu einer Adresse (Nachtragen, #81). Nur ein Treffer auf Haus- oder Straßenebene im selben Land und
     * mit derselben Postleitzahl oder demselben Ort zählt; ein Ort allein wäre für die Gym-Erkennung zu ungenau.
     */
    public Optional<GeoAddress> geocode(String address, String postalCode, String city, String country) {
        if (address == null || address.isBlank() || city == null || country == null) {
            return Optional.empty();
        }
        String query = address.strip() + ", " + (postalCode == null ? "" : postalCode.strip() + " ") + city.strip();
        return call("geocode", client -> client.search(query, null, null, "de", properties.bbox(), properties.maxResults()))
            .stream()
            .filter(this::allowed)
            .filter(hit -> "house".equals(hit.type()) || "street".equals(hit.type()) || hit.houseNumber() != null)
            .filter(hit -> country.equalsIgnoreCase(hit.country()))
            .filter(hit -> samePlace(hit, postalCode, city))
            .findFirst();
    }

    private boolean allowed(GeoAddress address) {
        return address.country() != null && properties.countries().contains(address.country()) && properties.contains(address.latitude(), address.longitude());
    }

    private static boolean samePlace(GeoAddress hit, String postalCode, String city) {
        if (postalCode != null && hit.postalCode() != null) {
            return postalCode.strip().equalsIgnoreCase(hit.postalCode());
        }
        return hit.city() != null && hit.city().strip().equalsIgnoreCase(city.strip());
    }

    private <T> T call(String operation, Function<PhotonClient, T> request) {
        Timer.Sample sample = Timer.start(meters);
        String outcome = "success";
        try {
            PhotonClient client = photon.orElseThrow(() -> new GeoUnavailableException("disabled"));
            if (!breaker.tryAcquire()) {
                throw new GeoUnavailableException("open");
            }
            try {
                T result = request.apply(client);
                breaker.onSuccess();
                return result;
            } catch (GeoUnavailableException e) {
                breaker.onFailure();
                throw e;
            } catch (RuntimeException e) {
                // Unerwartete Antwort: ebenfalls ein Fehlschlag, sonst bliebe die Probeanfrage offen und der
                // Ausfallschutz lehnte im halboffenen Zustand für immer ab
                breaker.onFailure();
                throw new GeoUnavailableException("response");
            }
        } catch (GeoUnavailableException e) {
            outcome = e.reason();
            throw e;
        } finally {
            sample.stop(Timer.builder("gymprint.geo.requests").description("Anfragen an Photon").tag("operation", operation).tag("outcome", outcome).register(meters));
        }
    }

    private static String language() {
        String language = LocaleContextHolder.getLocale().getLanguage().toLowerCase(Locale.ROOT);
        return LANGUAGES.contains(language) ? language : "de";
    }

    static double round(double value, int decimals) {
        return BigDecimal.valueOf(value).setScale(decimals, RoundingMode.HALF_UP).doubleValue();
    }
}
