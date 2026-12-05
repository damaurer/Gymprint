package app.gymprint.ai.service;

import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPurpose;
import java.util.UUID;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

/**
 * Einziger Weg zu einem Sprachmodell für Anfragen einer Person (#96, ADR 0069): erst {@link AiAccessGuard}, dann der
 * {@code ChatClient} der aktiven Konfiguration aus {@link ChatModelRegistry}. Trainer, Planerzeugung und
 * Sprachbefehle (#97 ff.) holen sich hier ihren Client; der Eigentümer kommt aus dem Sicherheitskontext.
 */
@Service
public class AiGateway {

    private final AiAccessGuard guard;
    private final ChatModelRegistry registry;

    public AiGateway(AiAccessGuard guard, ChatModelRegistry registry) {
        this.guard = guard;
        this.registry = registry;
    }

    /** Client für einen Aufruf; die Prüfung gilt für diesen Aufruf, daher je Anfrage neu holen. */
    public Client client(UUID ownerId, AiPurpose purpose) {
        AiModelConfig config = guard.check(ownerId, purpose);
        return new Client(registry.active(config), config.getMaxIterations(), config.getContextWindow(), config.getDailyQuota(), config.isDebugAllowed());
    }

    /**
     * Client samt den Grenzen der Konfiguration, die der Aufrufer selbst einhält.
     *
     * @param chat der Client mit der Advisor-Kette der Plattform
     * @param maxIterations Höchstzahl der Schritte eines Agentenlaufs
     * @param contextWindow Kontextgröße in Tokens
     * @param dailyQuota Anfragen je Person und Tag (zählt der Aufrufer, z. B. der Chat)
     * @param debugAllowed Debug-Ansicht für Administratoren erlaubt
     */
    public record Client(ChatClient chat, int maxIterations, int contextWindow, int dailyQuota, boolean debugAllowed) {}
}
