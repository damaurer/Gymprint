package app.gymprint.ai.service;

import org.springframework.ai.chat.client.advisor.api.CallAdvisor;

/**
 * Platz in der Advisor-Kette jedes Modellaufrufs (#96, ADR 0069): Beans dieses Typs hängt {@link ChatModelRegistry} in
 * jeden {@code ChatClient}, nach Ausfallschutz und Metriken ({@link AiResilienceAdvisor#ORDER}) und vor dem Aufruf des
 * Modells; {@link #getOrder()} muss größer als {@link AiResilienceAdvisor#ORDER} sein (prüft {@link ChatModelRegistry}
 * beim Start). Hier setzt #97 die Anonymisierung ein (docs/02 §3.7.16); erst danach dürfen echte Anbieter freigeschaltet
 * werden ({@code gymprint.ai.allowed-providers}).
 */
public interface AiRequestAdvisor extends CallAdvisor {}
