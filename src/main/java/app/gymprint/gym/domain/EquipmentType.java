package app.gymprint.gym.domain;

import java.util.List;
import java.util.Optional;

/**
 * Art eines Geräts (#83, FA-GYM-31, docs/02 §3.3 „EquipmentType“): feste Auswahlliste mit fünf Einträgen, in der Tabelle
 * {@code equipment_type} per Liquibase geladen. Sie dient nur der Gliederung und der Vorsortierung der Übungsauswahl
 * (FA-GYM-33): {@link #libraryEquipment()} nennt die Equipment-Werte der Übungsbibliothek, die zu der Art passen; der
 * Client bekommt die Zuordnung über {@code GET /api/equipment-types}. Die feinere, versionierte Gerätetypen-Datei folgt
 * in #132.
 */
public enum EquipmentType {
    FREE_WEIGHT("eq-free-weight", List.of("barbell", "ez_bar", "trap_bar", "dumbbell", "kettlebell", "bodyweight")),
    MACHINE("eq-machine", List.of("machine")),
    CABLE("eq-cable", List.of("cable")),
    CARDIO("eq-cardio", List.of("cardio_machine")),
    OTHER(
        "eq-other",
        List.of(
            "pull_up_bar",
            "rings",
            "suspension_trainer",
            "band",
            "medicine_ball",
            "exercise_ball",
            "foam_roller",
            "ab_wheel",
            "box",
            "rope",
            "sled",
            "strongman_implement",
            "other"
        )
    );

    private final String id;
    private final List<String> libraryEquipment;

    EquipmentType(String id, List<String> libraryEquipment) {
        this.id = id;
        this.libraryEquipment = libraryEquipment;
    }

    /** Slug-ID wie in {@code equipment_type.id} und in der API. */
    public String id() {
        return id;
    }

    /** Equipment-Werte der Übungsbibliothek (Wire-Format) für die Vorsortierung. */
    public List<String> libraryEquipment() {
        return libraryEquipment;
    }

    public static Optional<EquipmentType> of(String id) {
        for (EquipmentType type : values()) {
            if (type.id.equals(id)) {
                return Optional.of(type);
            }
        }
        return Optional.empty();
    }
}
