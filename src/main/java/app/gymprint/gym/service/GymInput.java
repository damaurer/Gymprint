package app.gymprint.gym.service;

import java.util.Locale;
import java.util.Set;
import java.util.UUID;

/**
 * Angaben zum Anlegen eines Gyms (#80), aus dem REST-Aufruf oder einer Gemeinschaftsoperation der Warteschlange.
 * Name, Ort und Land sind Pflicht; Adresse und Koordinaten optional (Koordinaten nur vom Gerät, ADR 0115). {@code deviceTimeZone}
 * gilt nur für Länder ohne bekannte Zeitzone.
 *
 * @param createDespiteDuplicates die Person hat die Kandidaten gesehen und legt trotzdem an
 */
public record GymInput(
    String name,
    UUID providerId,
    String address,
    String postalCode,
    String city,
    String country,
    Double latitude,
    Double longitude,
    String deviceTimeZone,
    boolean createDespiteDuplicates
) {
    private static final Set<String> COUNTRIES = Set.of(Locale.getISOCountries());

    /** Geprüft und bereinigt (Leerraum, Land groß); ungültige Angaben ergeben 400. */
    public GymInput validated() {
        String cleanName = required(name, 200);
        String cleanCity = required(city, 120);
        String cleanCountry = required(country, 2).toUpperCase(Locale.ROOT);
        if (!COUNTRIES.contains(cleanCountry) && !"XK".equals(cleanCountry)) {
            throw GymErrors.invalid();
        }
        if ((latitude == null) != (longitude == null)) {
            throw GymErrors.invalid();
        }
        if (latitude != null && (!Double.isFinite(latitude) || !Double.isFinite(longitude) || Math.abs(latitude) > 90 || Math.abs(longitude) > 180)) {
            throw GymErrors.invalid();
        }
        return new GymInput(
            cleanName,
            providerId,
            optional(address, 300),
            optional(postalCode, 20),
            cleanCity,
            cleanCountry,
            latitude,
            longitude,
            deviceTimeZone,
            createDespiteDuplicates
        );
    }

    /** Angaben eines Homegyms (#89): nur Name und Zeitzone des Geräts. */
    public static GymInput home(String name, String deviceTimeZone) {
        return new GymInput(name, null, null, null, null, null, null, null, deviceTimeZone, false);
    }

    /**
     * Geprüft als Homegym: Name Pflicht, alle anderen Angaben leer (keine Adresse, kein Ort, keine Koordinaten,
     * FA-GYM-18); eine ungültige oder fehlende Zeitzone wird UTC.
     */
    public GymInput validatedHome() {
        if (providerId != null || address != null || postalCode != null || city != null || country != null || latitude != null || longitude != null) {
            throw GymErrors.invalid();
        }
        String zone = deviceTimeZone != null && GymTimeZones.valid(deviceTimeZone) ? deviceTimeZone : "UTC";
        return new GymInput(required(name, 200), null, null, null, null, null, null, null, zone, false);
    }

    private static String required(String value, int max) {
        String clean = optional(value, max);
        if (clean == null) {
            throw GymErrors.invalid();
        }
        return clean;
    }

    private static String optional(String value, int max) {
        if (value == null) {
            return null;
        }
        String clean = value.strip().replaceAll("\\s+", " ");
        if (clean.length() > max) {
            throw GymErrors.invalid();
        }
        return clean.isEmpty() ? null : clean;
    }
}
