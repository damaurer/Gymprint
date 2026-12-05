package app.gymprint.vitals.service;

import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Service;

/**
 * Verdichtet gemeldete Web Vitals zu Histogrammen (#126, ADR 0099). Die Labels sind fest begrenzt: Bereich der App aus
 * {@link #AREAS} (sonst {@code other}), bei Detailseiten mit {@code /:id}, Geräteklasse aus {@link #DEVICES}. So kann
 * kein Client die Zahl der Zeitreihen in die Höhe treiben oder Inhalte in ein Label schreiben. Einzelne Werte werden
 * nirgends gespeichert oder protokolliert.
 *
 * <p>Grenzen der Bewertung nach web.dev: LCP gut bis 2,5 s, schlecht ab 4 s; INP gut bis 200 ms, schlecht ab 500 ms; CLS
 * gut bis 0,1, schlecht ab 0,25. Sie sind als feste Histogramm-Grenzen hinterlegt, damit der Anteil „gut“ genau ist.
 */
@Service
public class WebVitalsService {

    /** Erste Pfadsegmente der Routen in {@code app.routes.ts}; {@code ""} ist das Dashboard. */
    public static final Set<String> AREAS = Set.of(
        "",
        "welcome",
        "consent",
        "share",
        "workout",
        "result",
        "plans",
        "history",
        "statistics",
        "nutrition",
        "coach",
        "exercises",
        "settings",
        "program",
        "profile",
        "onboarding",
        "gyms",
        "rivals",
        "admin"
    );

    public static final Set<String> DEVICES = Set.of("phone", "tablet", "desktop");

    static final String LCP = "gymprint.web.vitals.lcp";
    static final String INP = "gymprint.web.vitals.inp";
    static final String CLS = "gymprint.web.vitals.cls";

    /** Obergrenzen, darüber ist ein Wert sicher ein Messfehler und wird verworfen. */
    static final double MAX_MILLIS = 60_000;
    static final double MAX_CLS = 10;

    private final MeterRegistry meters;
    private final Map<String, DistributionSummary> summaries = new ConcurrentHashMap<>();

    public WebVitalsService(MeterRegistry meters) {
        this.meters = meters;
    }

    /**
     * Ein Seitenaufruf. Fehlende Werte ({@code null}) werden übergangen, unplausible verworfen.
     *
     * @param route Routen-Vorlage des Clients, z. B. {@code /gyms/:id}; nur der Bereich wird übernommen
     * @param device Geräteklasse; unbekannte zählen als {@code other}
     */
    public void record(String route, String device, Double lcp, Double inp, Double cls) {
        String area = area(route);
        String deviceClass = device != null && DEVICES.contains(device.toLowerCase(Locale.ROOT)) ? device.toLowerCase(Locale.ROOT) : "other";
        if (lcp != null && lcp >= 0 && lcp <= MAX_MILLIS) {
            summary(LCP, "milliseconds", area, deviceClass, 1_000, 2_500, 4_000).record(lcp);
        }
        if (inp != null && inp >= 0 && inp <= MAX_MILLIS) {
            summary(INP, "milliseconds", area, deviceClass, 100, 200, 500).record(inp);
        }
        if (cls != null && cls >= 0 && cls <= MAX_CLS) {
            summary(CLS, null, area, deviceClass, 0.05, 0.1, 0.25).record(cls);
        }
    }

    /** {@code /gyms/:id} → {@code /gyms/:id}, {@code /plans/abc/edit} → {@code /plans/:id}, Unbekanntes → {@code other}. */
    static String area(String route) {
        if (route == null || route.length() > 200 || !route.startsWith("/")) {
            return "other";
        }
        String[] segments = route.substring(1).split("/", -1);
        String first = segments[0].toLowerCase(Locale.ROOT);
        if (!AREAS.contains(first)) {
            return "other";
        }
        boolean detail = segments.length > 1 && !segments[1].isEmpty();
        return "/" + first + (detail ? (first.isEmpty() ? "" : "/:id") : "");
    }

    private DistributionSummary summary(String name, String unit, String area, String device, double... slos) {
        return summaries.computeIfAbsent(name + '|' + area + '|' + device, key ->
            DistributionSummary.builder(name)
                .description("Web Vitals aus dem Betrieb je Bereich und Geräteklasse (#126)")
                .baseUnit(unit)
                .tag("route", area)
                .tag("device", device)
                .serviceLevelObjectives(slos)
                .publishPercentileHistogram()
                .minimumExpectedValue(unit == null ? 0.001 : 1.0)
                .maximumExpectedValue(unit == null ? MAX_CLS : MAX_MILLIS)
                .register(meters)
        );
    }
}
