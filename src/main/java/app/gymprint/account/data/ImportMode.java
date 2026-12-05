package app.gymprint.account.data;

/**
 * Probelauf für die Vorschau oder Ausführung (#94). Beide laufen durch denselben Code und schreiben gleich; den
 * Probelauf rollt {@link UserDataRegistry} am Ende zurück, damit spätere Abschnitte die früheren sehen (ein Plan die
 * importierte Übung). Beiträge lassen im Probelauf nur teure Folgearbeiten weg (Neuberechnung, Erinnerungsplan).
 */
public enum ImportMode {
    PREVIEW,
    APPLY,
}
