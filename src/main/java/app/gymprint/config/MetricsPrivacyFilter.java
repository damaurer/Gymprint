package app.gymprint.config;

import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.Tag;
import io.micrometer.core.instrument.config.MeterFilter;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Pattern;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

/**
 * Letzte Sicherung gegen Personenbezug in Metriken (#124, docs/03 B6, TNFA-05): Tag-Werte, die wie eine UUID oder eine
 * E-Mail-Adresse aussehen, werden vor dem Registrieren durch {@code redacted} ersetzt. Messwerte nennen Personen, Gyms
 * oder Inhalte nie; der Filter verhindert nur, dass ein Fehler das in die Prometheus-Ausgabe trägt. Er protokolliert
 * einmal je Messwert dessen Namen und den Tag-Schlüssel, nie den Wert. Geprüft in {@code MetricsPrivacyIT}.
 */
@Component
public class MetricsPrivacyFilter implements MeterFilter {

    private static final Logger LOG = LoggerFactory.getLogger(MetricsPrivacyFilter.class);

    static final String REDACTED = "redacted";
    static final Pattern UUID = Pattern.compile("(?i).*[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}.*");
    static final Pattern EMAIL = Pattern.compile(".*[^\\s@]+@[^\\s@]+\\.[^\\s@]+.*");

    private final Set<String> reported = ConcurrentHashMap.newKeySet();

    @Override
    public Meter.Id map(Meter.Id id) {
        List<Tag> tags = id.getTags();
        List<Tag> cleaned = null;
        for (int i = 0; i < tags.size(); i++) {
            Tag tag = tags.get(i);
            if (personal(tag.getValue())) {
                if (cleaned == null) {
                    cleaned = new ArrayList<>(tags);
                }
                cleaned.set(i, Tag.of(tag.getKey(), REDACTED));
                if (reported.add(id.getName() + "/" + tag.getKey())) {
                    LOG.warn("Tag {} des Messwerts {} sah personenbezogen aus und wurde ersetzt", tag.getKey(), id.getName());
                }
            }
        }
        return cleaned == null ? id : id.replaceTags(cleaned);
    }

    static boolean personal(String value) {
        return value != null && (UUID.matcher(value).matches() || EMAIL.matcher(value).matches());
    }
}
