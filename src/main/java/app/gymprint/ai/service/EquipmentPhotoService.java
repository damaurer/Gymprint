package app.gymprint.ai.service;

import app.gymprint.ai.domain.AiTask;
import app.gymprint.gym.service.catalog.EquipmentCatalogService;
import app.gymprint.gym.service.catalog.EquipmentCatalogService.DeviceTypeDto;
import app.gymprint.gym.service.catalog.EquipmentCatalogService.PhotoMatchDto;
import app.gymprint.gym.service.catalog.TypeModels;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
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
 * Trainingsgeräte per Foto erkennen (#253, ADR 0109): ein kurzer Aufruf ohne Werkzeuge und ohne Agentenlauf über
 * {@link AiGateway} mit der Aufgabe {@link AiTask#EQUIPMENT_PHOTO} (eigener Zweck, eigene Konfiguration). Das Bild
 * kodiert {@link EquipmentPhotoImage} neu (ohne Metadaten), mit ihm gehen nur die Liste der Gerätetypen und die
 * Sprache der Merkmale hinaus, keine Angaben zu Person, Gym oder Ort. Ergebnis sind die erkannten Geräte im Bild
 * (höchstens sechs, das auffälligste zuerst) mit je höchstens drei Kandidaten mit gültiger Typ-ID
 * ({@link EquipmentPhotoPrompt#parse}). Ein ganzes Studio erfasst {@link #survey} aus bis zu
 * {@link #MAX_SURVEY_PHOTOS} Fotos in einem Aufruf (ADR 0125); je Gerät kommen, soweit lesbar, Gewichte und Abstufung
 * und die Zahl gleicher Geräte mit. Erkannte Herstellermodelle gleicht
 * {@link EquipmentCatalogService#matchModel} gegen den Katalog ab. Gespeichert wird nichts: Das Bild lebt nur für die
 * Dauer der Anfrage, angelegt wird ein Gerät erst nach Bestätigung über die bestehenden Wege.
 *
 * <p>Zählt nicht zum Tageskontingent des Chats (eigene Ratenbegrenzung {@code equipment-photo}). Kennzahlen ohne
 * Personenbezug: {@code gymprint.ai.equipment_photo} (Dauer je Ausgang) und
 * {@code gymprint.ai.equipment_photo.devices} (Zahl der erkannten Geräte). Bild und Antwort nie in Logs.
 */
@Service
public class EquipmentPhotoService {

    private static final Logger LOG = LoggerFactory.getLogger(EquipmentPhotoService.class);

    /**
     * Ein Kandidat für die Auswahl; {@code typeModelId} ist das Typmodell des Gerätetyps ({@link TypeModels#modelId}),
     * das der Client ohne Herstellermodell übernimmt, {@code catalogModel} nur bei eindeutigem Treffer im Katalog.
     */
    public record Candidate(String deviceTypeId, UUID typeModelId, double confidence, String manufacturer, String model, List<String> features, PhotoMatchDto catalogModel) {}

    /**
     * Ein Gerät im Bild: Lage als kurzer Text und Erklärung für den KI-Chat (beide dürfen fehlen) und seine Kandidaten,
     * der wahrscheinlichste zuerst. {@code count} gleiche Geräte nebeneinander, {@code photos} die Nummern der Fotos
     * (ab 1), auf denen es zu sehen ist, das deutlichste zuerst, {@code weights} die abgelesenen Gewichte in kg (fehlt,
     * wenn nichts lesbar war; ADR 0125).
     */
    public record Device(String position, String explanation, List<Candidate> candidates, int count, List<Integer> photos, Weights weights) {}

    /** Abgelesene Gewichte in kg: kleinstes, größtes und Abstufung, jede Angabe darf fehlen. */
    public record Weights(Double min, Double max, Double step) {}

    /** {@code incomplete}: Die Antwort für ein Studio brach ab oder erreichte den Höchstwert, es fehlen womöglich Geräte. */
    public record Result(List<Device> devices, boolean incomplete) {}

    private final AiGateway gateway;
    private final EquipmentCatalogService catalog;
    private final JsonMapper json;
    private final ObjectProvider<MeterRegistry> meters;

    EquipmentPhotoService(AiGateway gateway, EquipmentCatalogService catalog, JsonMapper json, ObjectProvider<MeterRegistry> meters) {
        this.gateway = gateway;
        this.catalog = catalog;
        this.json = json;
        this.meters = meters;
    }

    /**
     * @param photo Foto, wie der Client es schickt (JPEG oder PNG)
     * @throws EquipmentPhotoImage.InvalidPhotoException kein lesbares Bild (400), bevor irgendetwas hinausgeht
     * @throws AiUnavailableException KI aus, Zweck nicht eingerichtet, Anbieter gesperrt oder nicht erreichbar (503)
     */
    public Result recognize(UUID ownerId, byte[] photo) {
        return run(ownerId, List.of(photo), EquipmentPhotoPrompt.Mode.SINGLE);
    }

    /**
     * Alle Geräte eines Studios aus mehreren Fotos in einem Aufruf (ADR 0125, Aufgabe {@link AiTask#EQUIPMENT_SURVEY}):
     * jedes Gerät nur einmal, mit den Fotos, auf denen es zu sehen ist; ohne Erklärung.
     *
     * @param photos 1 bis {@link #MAX_SURVEY_PHOTOS} Fotos (JPEG oder PNG)
     * @throws EquipmentPhotoImage.InvalidPhotoException ein Foto ist kein lesbares Bild (400), bevor etwas hinausgeht
     */
    public Result survey(UUID ownerId, List<byte[]> photos) {
        if (photos.isEmpty() || photos.size() > MAX_SURVEY_PHOTOS) {
            throw new EquipmentPhotoImage.InvalidPhotoException();
        }
        return run(ownerId, photos, EquipmentPhotoPrompt.Mode.SURVEY);
    }

    /** Höchstens so viele Fotos je Erfassung eines Studios (wie {@code AiRun.MAX_SURVEY_IMAGES}). */
    public static final int MAX_SURVEY_PHOTOS = app.gymprint.ai.anonymization.AiRun.MAX_SURVEY_IMAGES;

    private Result run(UUID ownerId, List<byte[]> photos, EquipmentPhotoPrompt.Mode mode) {
        boolean survey = mode == EquipmentPhotoPrompt.Mode.SURVEY;
        long started = System.nanoTime();
        String outcome = "failed";
        try {
            // Erst prüfen, ob die Person die KI nutzen darf, dann die Bilder anfassen
            try (AiGateway.Client client = gateway.client(ownerId, survey ? AiTask.EQUIPMENT_SURVEY : AiTask.EQUIPMENT_PHOTO)) {
                List<byte[]> clean = new ArrayList<>();
                try {
                    for (byte[] photo : photos) {
                        clean.add(EquipmentPhotoImage.sanitize(photo));
                    }
                } catch (EquipmentPhotoImage.InvalidPhotoException e) {
                    outcome = "invalid";
                    throw e;
                }
                List<DeviceTypeDto> types = catalog.activeTypes();
                List<String> ids = types.stream().map(DeviceTypeDto::id).toList();
                Set<String> allowed = new LinkedHashSet<>(ids);
                Media[] images = clean.stream().map(client.run()::image).toArray(Media[]::new);
                String text = survey ? EquipmentPhotoPrompt.surveyUser(client.run().language(), images.length) : EquipmentPhotoPrompt.user(client.run().language());
                String output;
                try {
                    output = client
                        .prompt()
                        .system(EquipmentPhotoPrompt.system(types.stream().map(type -> new EquipmentPhotoPrompt.Type(type.id(), type.nameEn(), type.synonyms())).toList(), mode))
                        .user(user -> user.text(text).media(images))
                        .options(ChatOptions.builder().maxTokens(survey ? SURVEY_MAX_TOKENS : 2000).temperature(0.0))
                        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
                        .advisors(advisor ->
                            advisor
                                .param(ChatClientAttributes.STRUCTURED_OUTPUT_SCHEMA.getKey(), EquipmentPhotoPrompt.schema(ids, json, mode, images.length))
                                .param(ChatClientAttributes.STRUCTURED_OUTPUT_NATIVE.getKey(), true)
                                .param(ChatClientAttributes.OUTPUT_FORMAT.getKey(), EquipmentPhotoPrompt.format(mode))
                        )
                        .call()
                        .content();
                } catch (AiUnavailableException e) {
                    throw e;
                } catch (AiHttpErrors.ProviderRejected e) {
                    // Nur der Status, nie der Antworttext: 400 heißt meist, dass der Anbieter die Form der Anfrage ablehnt
                    LOG.warn("Geräteerkennung vom Anbieter abgelehnt (Status {})", e.status());
                    throw new AiUnavailableException(AiUnavailableException.Reason.PROVIDER_FAILING);
                } catch (RuntimeException e) {
                    LOG.warn("Geräteerkennung fehlgeschlagen ({})", e.getClass().getSimpleName());
                    throw new AiUnavailableException(AiUnavailableException.Reason.PROVIDER_FAILING);
                }
                List<Device> devices = EquipmentPhotoPrompt.parse(output, allowed, json, mode, images.length)
                    .stream()
                    .map(device ->
                        new Device(
                            device.position(),
                            device.explanation(),
                            device.candidates().stream().map(this::candidate).toList(),
                            device.count(),
                            device.photos(),
                            device.weights() == null ? null : new Weights(device.weights().min(), device.weights().max(), device.weights().step())
                        )
                    )
                    .toList();
                outcome = devices.isEmpty() ? "none" : "ok";
                count(devices.size(), survey);
                return new Result(devices, survey && EquipmentPhotoPrompt.incomplete(output, json));
            }
        } catch (AiUnavailableException e) {
            outcome = e.reason() == AiUnavailableException.Reason.PROVIDER_FAILING ? "failed" : "unavailable";
            throw e;
        } finally {
            record(outcome, survey, Duration.ofNanos(System.nanoTime() - started));
        }
    }

    /** Ausgabegrenze beim Erfassen eines Studios: bis zu 60 Geräte mit kurzer Beobachtung, ohne Erklärung. */
    static final int SURVEY_MAX_TOKENS = 12_000;

    private Candidate candidate(EquipmentPhotoPrompt.Candidate candidate) {
        return new Candidate(
            candidate.deviceTypeId(),
            TypeModels.modelId(candidate.deviceTypeId()),
            candidate.confidence(),
            candidate.manufacturer(),
            candidate.model(),
            candidate.features(),
            catalog.matchModel(candidate.deviceTypeId(), candidate.manufacturer(), candidate.model()).orElse(null)
        );
    }

    private void record(String outcome, boolean survey, Duration duration) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            Timer.builder("gymprint.ai.equipment_photo").tag("outcome", outcome).tag("mode", mode(survey)).publishPercentiles(0.95).register(registry).record(duration);
        }
    }

    private void count(int devices, boolean survey) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            // Beim Studio in Stufen, damit die Zahl der Zeitreihen klein bleibt
            String count = !survey || devices <= 6 ? String.valueOf(devices) : devices <= 20 ? "7-20" : "21+";
            Counter.builder("gymprint.ai.equipment_photo.devices").tag("count", count).tag("mode", mode(survey)).register(registry).increment();
        }
    }

    private static String mode(boolean survey) {
        return survey ? "survey" : "single";
    }
}
