package app.gymprint.domain;

/**
 * Entität, die einer Person gehören kann, aber auch ohne Eigentümer besteht (#56, ADR 0031): eine Übung des
 * Grundbestands hat keinen Eigentümer, eine eigene Übung gehört einer Person, ein Vorschlag für alle verliert ihn mit
 * der Kontolöschung. Sie deklariert {@code ownerId} selbst (nullbar), statt {@link OwnedEntity} zu erben; ihr
 * Repository bietet Methoden mit Eigentümer für alles, was eigene Datensätze liest oder ändert. Wie bei
 * {@link OwnedEntity} braucht sie einen {@code UserDataContributor}.
 */
public interface OptionallyOwned extends Owned {}
