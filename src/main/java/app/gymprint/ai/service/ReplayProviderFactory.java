package app.gymprint.ai.service;

import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPurpose;
import java.util.Set;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/**
 * Anbieter {@code replay} (#96): {@link ReplayChatModel} mit den Aufzeichnungen aus {@code gymprint.ai.replay-fixtures}.
 * Ohne Netz und ohne Schlüssel; in CI, Tests und bis zur Anonymisierung (#97) auch in Test- und Produktionsumgebung der
 * einzige erlaubte Anbieter.
 */
@Component
class ReplayProviderFactory implements AiProviderFactory {

    static final String KEY = "replay";
    static final String REGION = "local";

    private final AiProperties properties;
    private final JsonMapper json;
    private volatile ReplayFixtures fixtures;

    ReplayProviderFactory(AiProperties properties, JsonMapper json) {
        this.properties = properties;
        this.json = json;
    }

    @Override
    public String key() {
        return KEY;
    }

    @Override
    public boolean needsApiKey() {
        return false;
    }

    @Override
    public Set<String> regions() {
        return Set.of(REGION);
    }

    @Override
    public String defaultModel(AiPurpose purpose) {
        return "fixtures";
    }

    @Override
    public ChatModel create(AiModelConfig config, String apiKey) {
        return new ReplayChatModel(fixtures(), config.getModel());
    }

    private ReplayFixtures fixtures() {
        ReplayFixtures loaded = fixtures;
        if (loaded == null) {
            loaded = ReplayFixtures.load(properties.replayFixtures(), json);
            fixtures = loaded;
        }
        return loaded;
    }
}
