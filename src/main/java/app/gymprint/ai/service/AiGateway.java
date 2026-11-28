package app.gymprint.ai.service;

import app.gymprint.ai.anonymization.AiAnonymizer;
import app.gymprint.ai.anonymization.AiRun;
import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiTask;
import java.util.List;
import java.util.UUID;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.stereotype.Service;

/**
 * Einziger Weg zu einem Sprachmodell für Anfragen einer Person (#96, #97, ADR 0069, ADR 0070): erst
 * {@link AiAccessGuard}, dann der {@code ChatClient} der aktiven Konfiguration aus {@link ChatModelRegistry} und ein
 * neuer {@link AiRun} für die Anonymisierung. Trainer, Planerzeugung und Sprachbefehle holen sich hier ihren Client;
 * der Eigentümer kommt aus dem Sicherheitskontext.
 */
@Service
public class AiGateway {

    private final AiAccessGuard guard;
    private final ChatModelRegistry registry;
    private final AiAnonymizer anonymizer;

    public AiGateway(AiAccessGuard guard, ChatModelRegistry registry, AiAnonymizer anonymizer) {
        this.guard = guard;
        this.registry = registry;
        this.anonymizer = anonymizer;
    }

    /** Client für einen Lauf ohne Debug; die Prüfung gilt für diesen Lauf, daher je Anfrage neu holen und danach schließen. */
    public Client client(UUID ownerId, AiTask task) {
        return client(ownerId, task, false);
    }

    /**
     * Client für einen Lauf; {@code debugRequested}: der Lauf wurde von einem Administrator gestartet (#103). Debug gilt
     * nur, wenn auch die aktive Konfiguration es erlaubt.
     */
    public Client client(UUID ownerId, AiTask task, boolean debugRequested) {
        AiModelConfig config = guard.check(ownerId, task.purpose());
        ChatClient chat = registry.active(config);
        return new Client(
            chat,
            anonymizer.begin(ownerId, task),
            anonymizer,
            config.getMaxIterations(),
            config.getContextWindow(),
            config.getDailyQuota(),
            debugRequested && config.isDebugAllowed()
        );
    }

    /**
     * Client für eine Aufgabe ohne Person (#104, Stapellauf für den Grundbestand): dieselbe Konfiguration, Kette und
     * Anonymisierung, aber ohne Angaben zu einer Person und ohne Tageskontingent. Nur für Aufgaben ohne Personendaten.
     */
    public Client withoutPerson(AiTask task) {
        if (task != AiTask.LIBRARY_DESCRIPTION) {
            throw new IllegalArgumentException("task needs a person: " + task);
        }
        AiModelConfig config = guard.checkWithoutPerson(task.purpose());
        ChatClient chat = registry.active(config);
        return new Client(chat, anonymizer.withoutPerson(task), anonymizer, config.getMaxIterations(), config.getContextWindow(), 0, false);
    }

    /**
     * Client samt Lauf und den Grenzen der Konfiguration, die der Aufrufer selbst einhält. Anfragen nur über
     * {@link #prompt()}: Ohne den Lauf im Kontext lehnt die Anonymisierung ab.
     *
     * @param maxIterations Höchstzahl der Schritte eines Agentenlaufs
     * @param contextWindow Kontextgröße in Tokens
     * @param dailyQuota Anfragen je Person und Tag (zählt der Aufrufer, z. B. der Chat)
     * @param debugAllowed der Lauf schreibt Debug-Daten (Administrator und Freigabe, #103; nur anonymisierte Fassungen)
     */
    public record Client(ChatClient chat, AiRun run, AiAnonymizer anonymizer, int maxIterations, int contextWindow, int dailyQuota, boolean debugAllowed) implements AutoCloseable {
        /** Anfrage im Lauf dieses Clients. */
        public ChatClient.ChatClientRequestSpec prompt() {
            return chat.prompt().advisors(advisor -> advisor.param(AiRun.CONTEXT_KEY, run));
        }

        /** Werkzeuge mit Rückführung der Platzhalter dieses Laufs. */
        public List<ToolCallback> tools(ToolCallback... tools) {
            return anonymizer.tools(run, tools);
        }

        /** Verwirft die Zuordnung der Platzhalter. */
        @Override
        public void close() {
            run.close();
        }
    }
}
