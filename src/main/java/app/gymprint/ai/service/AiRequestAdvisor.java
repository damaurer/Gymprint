package app.gymprint.ai.service;

import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;

/**
 * Platz in der Advisor-Kette jedes Modellaufrufs (#96, ADR 0069): Beans dieses Typs hängt {@link ChatModelRegistry} in
 * jeden {@code ChatClient}, nach Ausfallschutz und Metriken ({@link AiResilienceAdvisor#ORDER}) und vor dem Aufruf des
 * Modells; {@link #getOrder()} muss größer als {@link AiResilienceAdvisor#ORDER} sein (prüft {@link ChatModelRegistry}
 * beim Start). Pflicht ist die Anonymisierung ({@code AnonymizationAdvisor}, #97, docs/02 §3.7.16): ohne sie baut
 * {@link ChatModelRegistry} keinen Client. Jeder Advisor gilt für {@code call()} und {@code stream()} (#98): Spring AI
 * überspringt einen Advisor, der nur {@link CallAdvisor} ist, beim Strom stillschweigend.
 */
public interface AiRequestAdvisor extends CallAdvisor, StreamAdvisor {}
