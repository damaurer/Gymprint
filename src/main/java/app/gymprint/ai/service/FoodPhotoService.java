package app.gymprint.ai.service;

import app.gymprint.ai.domain.AiTask;
import app.gymprint.nutrition.service.reference.FoodQuery;
import app.gymprint.nutrition.service.reference.FoodReference;
import app.gymprint.nutrition.service.reference.FoodReferenceService;
import app.gymprint.nutrition.service.reference.FoodValues;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.AdvisorParams;
import org.springframework.ai.chat.client.ChatClientAttributes;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.content.Media;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Service;
import tools.jackson.databind.json.JsonMapper;

/**
 * Essen per Foto (ADR 0128): Das Modell des Chats erkennt die Lebensmittel und schätzt die Mengen
 * ({@link AiTask#FOOD_PHOTO}, ein Aufruf ohne Werkzeuge und ohne Agentenlauf), danach sucht der Server die Nährwerte je
 * 100 g im Internet ({@link FoodReferenceService}). Je Lebensmittel gehen die möglichen Werte an den Client, die beste
 * Quelle zuerst: Nährwerttabelle auf dem Foto, Treffer im Internet, zuletzt die Schätzung des Modells. Eingetragen wird
 * erst nach Bestätigung über den gewohnten Weg (lokal und Warteschlange); der Server speichert nichts.
 *
 * <p>Bild wie bei der Geräteerkennung (ADR 0109) ohne Metadaten neu kodiert. Zählt nicht zum Tageskontingent des Chats
 * (Ratenbegrenzung {@code food-photo}), Kosten als {@code food_photo}. Kennzahl ohne Personenbezug:
 * {@code gymprint.ai.food_photo}. Bild, Antwort und Suchbegriffe nie in Logs.
 */
@Service
public class FoodPhotoService {

    private static final Logger LOG = LoggerFactory.getLogger(FoodPhotoService.class);

    /** Von der Nährwerttabelle auf dem Foto abgelesen. */
    static final String LABEL = "label";
    /** Vom Modell geschätzt, ohne Quelle. */
    static final String ESTIMATE = "estimate";

    /**
     * Mögliche Werte je 100 g.
     *
     * @param source {@code label}, {@code open_food_facts}, {@code usda} oder {@code estimate}
     * @param name Bezeichnung in der Quelle, nur bei Treffern im Internet
     * @param url Seite der Quelle, nur bei Treffern im Internet
     */
    public record ValuesDto(String source, String name, String url, int kcal, Double proteinG, Double carbsG, Double fatG) {
        private static ValuesDto of(String source, String name, String url, FoodValues values) {
            return new ValuesDto(source, name, url, values.kcal(), values.proteinG(), values.carbsG(), values.fatG());
        }
    }

    /** Ein erkanntes Lebensmittel mit geschätzter Menge und den möglichen Werten, die beste Quelle zuerst. */
    public record FoodDto(String name, int grams, List<ValuesDto> per100) {}

    public record Result(List<FoodDto> foods) {}

    private final AiGateway gateway;
    private final FoodReferenceService references;
    private final JsonMapper json;
    private final ObjectProvider<MeterRegistry> meters;

    FoodPhotoService(AiGateway gateway, FoodReferenceService references, JsonMapper json, ObjectProvider<MeterRegistry> meters) {
        this.gateway = gateway;
        this.references = references;
        this.json = json;
        this.meters = meters;
    }

    /**
     * @param photo Foto, wie der Client es schickt (JPEG oder PNG)
     * @throws EquipmentPhotoImage.InvalidPhotoException kein lesbares Bild (400), bevor irgendetwas hinausgeht
     * @throws AiUnavailableException KI aus, Chat nicht eingerichtet, Anbieter gesperrt oder nicht erreichbar (503)
     */
    public Result recognize(UUID ownerId, byte[] photo) {
        long started = System.nanoTime();
        String outcome = "failed";
        try {
            List<FoodPhotoPrompt.Food> foods;
            // Erst prüfen, ob die Person die KI nutzen darf, dann das Bild anfassen
            try (AiGateway.Client client = gateway.client(ownerId, AiTask.FOOD_PHOTO)) {
                byte[] clean;
                try {
                    clean = EquipmentPhotoImage.sanitize(photo);
                } catch (EquipmentPhotoImage.InvalidPhotoException e) {
                    outcome = "invalid";
                    throw e;
                }
                foods = FoodPhotoPrompt.parse(ask(client, client.run().image(clean)), json);
            }
            // Referenzwerte erst nach dem Lauf: Die Suche braucht das Modell nicht mehr
            List<List<FoodReference>> found = references.find(
                foods.stream().map(food -> new FoodQuery(food.searchEn(), food.product(), food.estimate() == null ? null : food.estimate().kcal())).toList()
            );
            List<FoodDto> result = new ArrayList<>();
            for (int i = 0; i < foods.size(); i++) {
                FoodDto food = food(foods.get(i), found.get(i));
                if (!food.per100().isEmpty()) {
                    result.add(food);
                }
            }
            outcome = result.isEmpty() ? "none" : found.stream().allMatch(List::isEmpty) ? "estimate" : "ok";
            return new Result(List.copyOf(result));
        } catch (AiUnavailableException e) {
            outcome = e.reason() == AiUnavailableException.Reason.PROVIDER_FAILING ? "failed" : "unavailable";
            throw e;
        } finally {
            record(outcome, Duration.ofNanos(System.nanoTime() - started));
        }
    }

    private String ask(AiGateway.Client client, Media image) {
        try {
            return client
                .prompt()
                .system(FoodPhotoPrompt.system())
                .user(user -> user.text(FoodPhotoPrompt.user(client.run().language())).media(image))
                .options(ChatOptions.builder().maxTokens(4000).temperature(0.0))
                .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
                .advisors(advisor ->
                    advisor
                        .param(ChatClientAttributes.STRUCTURED_OUTPUT_SCHEMA.getKey(), FoodPhotoPrompt.schema(json))
                        .param(ChatClientAttributes.STRUCTURED_OUTPUT_NATIVE.getKey(), true)
                        .param(ChatClientAttributes.OUTPUT_FORMAT.getKey(), FoodPhotoPrompt.format())
                )
                .call()
                .content();
        } catch (AiUnavailableException e) {
            throw e;
        } catch (AiHttpErrors.ProviderRejected e) {
            // Nur der Status, nie der Antworttext
            LOG.warn("Essen per Foto vom Anbieter abgelehnt (Status {})", e.status());
            throw new AiUnavailableException(AiUnavailableException.Reason.PROVIDER_FAILING);
        } catch (RuntimeException e) {
            LOG.warn("Essen per Foto fehlgeschlagen ({})", e.getClass().getSimpleName());
            throw new AiUnavailableException(AiUnavailableException.Reason.PROVIDER_FAILING);
        }
    }

    private static FoodDto food(FoodPhotoPrompt.Food food, List<FoodReference> references) {
        List<ValuesDto> values = new ArrayList<>();
        if (food.label() != null) {
            values.add(ValuesDto.of(LABEL, null, null, food.label()));
        }
        references.forEach(reference -> values.add(ValuesDto.of(reference.source(), reference.name(), reference.url(), reference.per100())));
        if (food.estimate() != null) {
            values.add(ValuesDto.of(ESTIMATE, null, null, food.estimate()));
        }
        return new FoodDto(food.name(), food.grams(), List.copyOf(values));
    }

    private void record(String outcome, Duration duration) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            Timer.builder("gymprint.ai.food_photo").tag("outcome", outcome).publishPercentiles(0.95).register(registry).record(duration);
        }
    }
}
