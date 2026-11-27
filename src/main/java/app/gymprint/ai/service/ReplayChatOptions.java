package app.gymprint.ai.service;

import java.util.List;
import java.util.Map;
import java.util.Objects;
import org.jspecify.annotations.Nullable;
import org.springframework.ai.model.tool.DefaultToolCallingChatOptions;
import org.springframework.ai.model.tool.StructuredOutputChatOptions;
import org.springframework.ai.tool.ToolCallback;

/**
 * Optionen des {@link ReplayChatModel} (#96): wie bei einem echten Anbieter mit Werkzeugen und JSON-Schema, damit der
 * {@code ChatClient} Werkzeugaufrufe und strukturierte Ausgabe genauso behandelt.
 */
final class ReplayChatOptions extends DefaultToolCallingChatOptions implements StructuredOutputChatOptions {

    private final @Nullable String outputSchema;

    private ReplayChatOptions(
        @Nullable List<ToolCallback> toolCallbacks,
        @Nullable Map<String, Object> toolContext,
        @Nullable String model,
        @Nullable Double frequencyPenalty,
        @Nullable Integer maxTokens,
        @Nullable Double presencePenalty,
        @Nullable List<String> stopSequences,
        @Nullable Double temperature,
        @Nullable Integer topK,
        @Nullable Double topP,
        @Nullable String outputSchema
    ) {
        super(toolCallbacks, toolContext, model, frequencyPenalty, maxTokens, presencePenalty, stopSequences, temperature, topK, topP);
        this.outputSchema = outputSchema;
    }

    static Builder create() {
        return new Builder();
    }

    @Override
    public @Nullable String getOutputSchema() {
        return outputSchema;
    }

    @Override
    public Builder mutate() {
        Builder builder = new Builder()
            .model(getModel())
            .frequencyPenalty(getFrequencyPenalty())
            .maxTokens(getMaxTokens())
            .presencePenalty(getPresencePenalty())
            .stopSequences(getStopSequences())
            .temperature(getTemperature())
            .topK(getTopK())
            .topP(getTopP())
            .toolCallbacks(getToolCallbacks())
            .toolContext(getToolContext());
        return builder.outputSchema(outputSchema);
    }

    @Override
    public boolean equals(@Nullable Object other) {
        return super.equals(other) && Objects.equals(outputSchema, ((ReplayChatOptions) other).outputSchema);
    }

    @Override
    public int hashCode() {
        return Objects.hash(super.hashCode(), outputSchema);
    }

    static final class Builder extends DefaultToolCallingChatOptions.Builder<Builder> implements StructuredOutputChatOptions.Builder<Builder> {

        private @Nullable String outputSchema;

        @Override
        public Builder outputSchema(@Nullable String outputSchema) {
            this.outputSchema = outputSchema;
            return this;
        }

        @Override
        public Builder clone() {
            Builder copy = super.clone();
            copy.outputSchema = outputSchema;
            return copy;
        }

        @Override
        public Builder combineWith(org.springframework.ai.chat.prompt.ChatOptions.Builder<?> other) {
            super.combineWith(other);
            if (other instanceof Builder that && that.outputSchema != null) {
                this.outputSchema = that.outputSchema;
            }
            return this;
        }

        @Override
        public ReplayChatOptions build() {
            return new ReplayChatOptions(
                toolCallbacks,
                toolContext,
                model,
                frequencyPenalty,
                maxTokens,
                presencePenalty,
                stopSequences,
                temperature,
                topK,
                topP,
                outputSchema
            );
        }
    }
}
