package app.gymprint.ai.anonymization;

import app.gymprint.ai.domain.AiTask;
import java.time.Clock;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.UUID;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

/**
 * Beginnt Läufe (#97): sammelt die Angaben zur Person aus allen {@link AiSubjectSource}s und legt den Bezugstag in
 * ihrer Zeitzone fest. Nur {@code AiGateway} und der Verbindungstest beginnen Läufe.
 */
@Component
public class AiAnonymizer {

    private final List<AiSubjectSource> sources;
    private final Clock clock;
    private final JsonMapper json;
    private final FreeTextMasker masker = FreeTextMasker.load();

    public AiAnonymizer(List<AiSubjectSource> sources, Clock clock, JsonMapper json) {
        this.sources = List.copyOf(sources);
        this.clock = clock;
        this.json = json;
    }

    /** Lauf für eine Person. */
    @Transactional(readOnly = true)
    public AiRun begin(UUID ownerId, AiTask task) {
        AiSubject.Builder subject = AiSubject.builder(ownerId);
        for (AiSubjectSource source : sources) {
            source.contribute(ownerId, subject);
        }
        return forSubject(subject.build(), task);
    }

    /** Lauf ohne Person, z. B. für die Prüfanfragen des Verbindungstests. */
    public AiRun withoutPerson(AiTask task) {
        return forSubject(AiSubject.builder(null).build(), task);
    }

    /** Lauf mit vorgegebenen Angaben (Kanarienprüfung, Tests). */
    public AiRun forSubject(AiSubject subject, AiTask task) {
        return new AiRun(task, subject, LocalDate.now(clock.withZone(subject.zone())), masker, json);
    }

    /** Werkzeuge für einen Lauf: Platzhalter in Argumenten werden zu echten IDs, unbekannte nie zu einem Zugriff. */
    public List<ToolCallback> tools(AiRun run, ToolCallback... tools) {
        List<ToolCallback> wrapped = new ArrayList<>();
        Arrays.stream(tools).forEach(tool -> wrapped.add(tool instanceof AnonymizedToolCallback ? tool : new AnonymizedToolCallback(tool, run, json)));
        return wrapped;
    }
}
