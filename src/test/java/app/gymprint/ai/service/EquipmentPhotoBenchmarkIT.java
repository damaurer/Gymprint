package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.ai.AiTestSupport;
import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiPlatformSettingRepository;
import app.gymprint.test.AbstractRepositoryIT;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;

/**
 * Prüfsatz der Geräteerkennung (#253, ADR 0109): läuft nur lokal mit echtem Schlüssel, nie in der CI. Ordner aus
 * {@code GYMPRINT_PHOTO_BENCHMARK_DIR} mit Fotos und {@code erwartung.csv} ({@code datei;geraetetyp}, eine Zeile je Foto,
 * Kopfzeile erlaubt); Schlüssel aus {@code GYMPRINT_AI_KEY_ANTHROPIC}, Modell aus {@code GYMPRINT_PHOTO_BENCHMARK_MODEL}
 * (Standard {@code claude-haiku-5-5}). Ausgegeben werden nur Zahlen (Treffer an erster Stelle, unter den ersten drei,
 * Sicherheit der Treffer), nie Bildinhalte. Abnahme: richtiger Typ unter den ersten drei in mindestens 80 %.
 *
 * <pre>
 * GYMPRINT_PHOTO_BENCHMARK_DIR=~/geraetefotos GYMPRINT_AI_KEY_ANTHROPIC=… \
 *   ./mvnw verify -Dskip.frontend -Dskip.trivy -Dtest=NONE -Dsurefire.failIfNoSpecifiedTests=false -Dit.test=EquipmentPhotoBenchmarkIT
 * </pre>
 */
@EnabledIfEnvironmentVariable(named = "GYMPRINT_PHOTO_BENCHMARK_DIR", matches = ".+")
class EquipmentPhotoBenchmarkIT extends AbstractRepositoryIT {

    /** Abnahmekriterium aus #253. */
    static final double TOP3_TARGET = 0.8;

    @Autowired
    private EquipmentPhotoService service;

    @Autowired
    private AiModelConfigRepository configs;

    @Autowired
    private AiPlatformSettingRepository platform;

    @jakarta.persistence.PersistenceContext
    private jakarta.persistence.EntityManager entityManager;

    @Test
    void top3AccuracyReachesTheTarget() throws Exception {
        Path dir = Path.of(System.getenv("GYMPRINT_PHOTO_BENCHMARK_DIR"));
        String model = System.getenv().getOrDefault("GYMPRINT_PHOTO_BENCHMARK_MODEL", "claude-haiku-5-5");
        AiTestSupport.reset(tx, configs, platform);
        AiTestSupport.activate(
            tx,
            entityManager,
            configs,
            AiPurpose.EQUIPMENT_PHOTO,
            new AiModelConfig.Settings("anthropic", model, "GYMPRINT_AI_KEY_ANTHROPIC", "global", 200_000, BigDecimal.ZERO, 1, 1000, 2, false)
        );
        var user = newUser();
        List<String> lines = Files.readAllLines(dir.resolve("erwartung.csv"), StandardCharsets.UTF_8);
        int total = 0;
        int first = 0;
        int top3 = 0;
        double confidence = 0;
        for (String line : lines) {
            String[] parts = line.split("[;,]");
            if (parts.length < 2 || !parts[1].strip().startsWith("eq-")) {
                continue;
            }
            String expected = parts[1].strip();
            // Bewertet wird das auffälligste Gerät des Fotos (das erste)
            List<EquipmentPhotoService.Device> devices = service.recognize(user.ownerId(), Files.readAllBytes(dir.resolve(parts[0].strip()))).devices();
            List<EquipmentPhotoService.Candidate> candidates = devices.isEmpty() ? List.of() : devices.getFirst().candidates();
            total++;
            for (int i = 0; i < candidates.size(); i++) {
                if (candidates.get(i).deviceTypeId().equals(expected)) {
                    top3++;
                    first += i == 0 ? 1 : 0;
                    confidence += candidates.get(i).confidence();
                    break;
                }
            }
        }
        assertThat(total).as("Fotos im Prüfsatz").isPositive();
        double accuracy = (double) top3 / total;
        System.out.printf(
            Locale.ROOT,
            "Geräteerkennung %s: %d Fotos, erste Stelle %.1f %%, unter den ersten drei %.1f %%, mittlere Sicherheit der Treffer %.2f%n",
            model,
            total,
            100.0 * first / total,
            100.0 * accuracy,
            top3 == 0 ? 0 : confidence / top3
        );
        assertThat(accuracy).isGreaterThanOrEqualTo(TOP3_TARGET);
    }
}
