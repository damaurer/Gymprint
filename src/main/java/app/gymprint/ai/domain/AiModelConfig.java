package app.gymprint.ai.domain;

import app.gymprint.domain.AbstractEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.HexFormat;
import java.util.Objects;
import java.util.UUID;

/**
 * Modellkonfiguration (#96, docs/02 §3.3, FA-ADM-02, ADR 0069): Anbieter, Modell, Referenz auf den API-Schlüssel im
 * Geheimnisspeicher, Region und Grenzen, je {@link AiPurpose} höchstens eine aktiv. Der Schlüssel selbst steht nie hier.
 *
 * <p>Aktivieren setzt einen bestandenen Verbindungstest für genau diesen Stand voraus: {@link #fingerprint()} fasst die
 * Felder zusammen, die den Aufruf beim Anbieter bestimmen; ändert sich eines, gilt der Test nicht mehr.
 */
@Entity
@Table(name = "ai_model_config")
public class AiModelConfig extends AbstractEntity {

    @Convert(converter = AiPurposeConverter.class)
    @Column(name = "purpose", nullable = false, updatable = false)
    private AiPurpose purpose;

    @Column(name = "provider", nullable = false)
    private String provider;

    @Column(name = "model", nullable = false)
    private String model;

    @Column(name = "api_key_ref")
    private String apiKeyRef;

    @Column(name = "region", nullable = false)
    private String region;

    @Column(name = "context_window", nullable = false)
    private int contextWindow;

    @Column(name = "temperature", nullable = false)
    private BigDecimal temperature;

    @Column(name = "max_iterations", nullable = false)
    private int maxIterations;

    @Column(name = "daily_quota", nullable = false)
    private int dailyQuota;

    @Column(name = "concurrency", nullable = false)
    private int concurrency;

    @Column(name = "debug_allowed", nullable = false)
    private boolean debugAllowed;

    @Column(name = "active", nullable = false)
    private boolean active;

    @Column(name = "tested_fingerprint")
    private String testedFingerprint;

    @Column(name = "tested_at")
    private Instant testedAt;

    /** Nur für JPA. */
    protected AiModelConfig() {}

    public AiModelConfig(UUID id, AiPurpose purpose, Settings settings) {
        super(id);
        this.purpose = Objects.requireNonNull(purpose, "purpose");
        apply(settings);
    }

    /** Übernimmt alle Felder; danach gilt ein früherer Verbindungstest nur, wenn der Stand gleich geblieben ist. */
    public void apply(Settings settings) {
        this.provider = settings.provider();
        this.model = settings.model();
        this.apiKeyRef = settings.apiKeyRef();
        this.region = settings.region();
        this.contextWindow = settings.contextWindow();
        this.temperature = settings.temperature();
        this.maxIterations = settings.maxIterations();
        this.dailyQuota = settings.dailyQuota();
        this.concurrency = settings.concurrency();
        this.debugAllowed = settings.debugAllowed();
    }

    public Settings settings() {
        return new Settings(provider, model, apiKeyRef, region, contextWindow, temperature, maxIterations, dailyQuota, concurrency, debugAllowed);
    }

    /** SHA-256 über Anbieter, Modell, Schlüssel-Referenz, Region, Kontextgröße und Temperatur. */
    public String fingerprint() {
        String text = String.join("\n", provider, model, Objects.toString(apiKeyRef, ""), region, Integer.toString(contextWindow), temperature.stripTrailingZeros().toPlainString());
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(text.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    /** Verbindungstest für den aktuellen Stand bestanden. */
    public boolean tested() {
        return fingerprint().equals(testedFingerprint);
    }

    public void markTested(Instant at) {
        this.testedFingerprint = fingerprint();
        this.testedAt = at;
    }

    public void activate() {
        this.active = true;
    }

    public void deactivate() {
        this.active = false;
    }

    public AiPurpose getPurpose() {
        return purpose;
    }

    public String getProvider() {
        return provider;
    }

    public String getModel() {
        return model;
    }

    public String getApiKeyRef() {
        return apiKeyRef;
    }

    public String getRegion() {
        return region;
    }

    public int getContextWindow() {
        return contextWindow;
    }

    public BigDecimal getTemperature() {
        return temperature;
    }

    public int getMaxIterations() {
        return maxIterations;
    }

    public int getDailyQuota() {
        return dailyQuota;
    }

    public int getConcurrency() {
        return concurrency;
    }

    public boolean isDebugAllowed() {
        return debugAllowed;
    }

    public boolean isActive() {
        return active;
    }

    public Instant getTestedAt() {
        return testedAt;
    }

    /**
     * Pflegbare Felder.
     *
     * @param provider Schlüssel des Anbieters ({@code AiProviderFactory.key})
     * @param model Modellname beim Anbieter
     * @param apiKeyRef Name der Umgebungsvariablen mit dem Schlüssel ({@code GYMPRINT_AI_KEY_…}); leer bei Anbietern ohne
     *     Schlüssel
     * @param region Region des Anbieters, bestimmt die Adresse aus der Freigabeliste
     * @param contextWindow Kontextgröße in Tokens
     * @param temperature 0 bis 2
     * @param maxIterations Höchstzahl der Schritte eines Agentenlaufs
     * @param dailyQuota Anfragen je Person und Tag
     * @param concurrency gleichzeitige Aufrufe beim Anbieter
     * @param debugAllowed Debug-Ansicht für Administratoren erlaubt
     */
    public record Settings(
        String provider,
        String model,
        String apiKeyRef,
        String region,
        int contextWindow,
        BigDecimal temperature,
        int maxIterations,
        int dailyQuota,
        int concurrency,
        boolean debugAllowed
    ) {}
}
