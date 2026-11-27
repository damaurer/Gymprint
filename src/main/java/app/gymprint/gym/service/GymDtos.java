package app.gymprint.gym.service;

import app.gymprint.gym.repository.GymStore;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/** Antworten der Gym-Endpunkte (#80). „Angelegt von“ steht in keiner davon (E-19). */
public final class GymDtos {

    private GymDtos() {}

    /**
     * Ein Gym, wie Client und Spiegel es sehen; {@code status} und {@code kind} klein. {@code coordinatesSource} ist
     * {@code device} (vom Gerät), {@code address} (auf dem Server aus der Adresse ermittelt, #81) oder leer.
     * {@code mergedIntoId} nennt bei {@code status: merged} das Ziel (für die Umleitung gespiegelter Gyms, #82);
     * {@code updatedAt} zeigt die Gym-Seite als „zuletzt aktualisiert vor …“. {@code access} nur bei Homegyms (#89):
     * {@code owner}, {@code edit} (mitpflegen) oder {@code view} (nur ansehen) für die abfragende Person; Eigentümer und
     * andere Mitglieder stehen nirgends.
     */
    public record GymDto(
        UUID id,
        long version,
        String name,
        UUID providerId,
        String providerName,
        String address,
        String postalCode,
        String city,
        String country,
        Double latitude,
        Double longitude,
        String coordinatesSource,
        String timeZone,
        String status,
        UUID mergedIntoId,
        String kind,
        Instant updatedAt,
        String access
    ) {
        static GymDto of(GymStore.GymRow row) {
            return new GymDto(
                row.id(),
                row.version(),
                row.name(),
                row.providerId(),
                row.providerName(),
                row.address(),
                row.postalCode(),
                row.city(),
                row.country(),
                row.latitude(),
                row.longitude(),
                row.coordinatesSource(),
                row.timeZone(),
                row.status(),
                row.mergedIntoId(),
                row.kind(),
                row.updatedAt(),
                row.access()
            );
        }

        /** Felder für die Synchronisation, ohne {@code id} und {@code version} nicht anders als die Antwort. */
        Map<String, Object> state() {
            Map<String, Object> state = new LinkedHashMap<>();
            state.put("id", id);
            state.put("version", version);
            state.put("name", name);
            state.put("providerId", providerId);
            state.put("providerName", providerName);
            state.put("address", address);
            state.put("postalCode", postalCode);
            state.put("city", city);
            state.put("country", country);
            state.put("latitude", latitude);
            state.put("longitude", longitude);
            state.put("coordinatesSource", coordinatesSource);
            state.put("timeZone", timeZone);
            state.put("status", status);
            state.put("mergedIntoId", mergedIntoId);
            state.put("kind", kind);
            state.put("updatedAt", updatedAt);
            state.put("access", access);
            return state;
        }
    }

    public record GymPageDto(List<GymDto> items, int page, int size, long total) {}

    public record ProviderDto(UUID id, String name, String website) {
        static ProviderDto of(GymStore.ProviderRow row) {
            return new ProviderDto(row.id(), row.name(), row.website());
        }
    }

    /**
     * Möglicher Doppeleintrag mit Begründung: {@code reasons} aus {@code similarName}, {@code sameCity},
     * {@code samePostalCode} und {@code nearby}; der Client formuliert daraus z. B. „ähnlicher Name, 120 m entfernt“.
     *
     * @param similarity Ähnlichkeit der Namen (0 bis 1, zwei Nachkommastellen)
     * @param distanceMeters gerundete Entfernung, wenn beide Koordinaten haben
     */
    public record DuplicateCandidateDto(GymDto gym, double similarity, List<String> reasons, Long distanceMeters) {
        static DuplicateCandidateDto of(GymStore.Candidate candidate, double radiusMeters) {
            List<String> reasons = new ArrayList<>();
            reasons.add("similarName");
            if (candidate.sameCity()) {
                reasons.add("sameCity");
            }
            if (candidate.samePostalCode()) {
                reasons.add("samePostalCode");
            }
            Long distance = candidate.distanceMeters() == null ? null : Math.round(candidate.distanceMeters());
            if (distance != null && distance <= radiusMeters) {
                reasons.add("nearby");
            }
            return new DuplicateCandidateDto(GymDto.of(candidate.gym()), Math.round(candidate.similarity() * 100) / 100.0, List.copyOf(reasons), distance);
        }
    }

    public record DuplicateCheckDto(List<DuplicateCandidateDto> candidates) {}

    /** Gym der Umkreisabfrage mit gerundeter Entfernung in Metern. */
    public record NearbyGymDto(GymDto gym, long distanceMeters) {}

    public record NearbyDto(List<NearbyGymDto> gyms) {}

    /** Gespiegelte Gyms der Person (#82): der Stand, den ein Gerät nach einer Änderung des Umfangs einmal nachlädt. */
    public record MirrorDto(List<GymDto> gyms) {}
}
