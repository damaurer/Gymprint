package app.gymprint.ai.tool;

import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Was die Werkzeuge in einem Lauf schon getan haben (#102): Die Websuche ist nur nach einer Suche in der Bibliothek
 * zulässig und höchstens {@code max} Mal je Lauf (docs/02 §3.7.7a Punkt 1). Der Server prüft das hier, nicht das
 * Modell. {@link #NONE} (ohne Lauf) merkt sich nichts und lässt keine Websuche zu.
 */
public final class ToolRunState {

    public static final ToolRunState NONE = new ToolRunState(false);

    private final boolean tracking;
    private final AtomicBoolean librarySearched = new AtomicBoolean();
    private final AtomicInteger webSearches = new AtomicInteger();

    private ToolRunState(boolean tracking) {
        this.tracking = tracking;
    }

    /** Neuer Zustand für einen Lauf. */
    public static ToolRunState create() {
        return new ToolRunState(true);
    }

    /** {@code get_exercise_library} hat in diesem Lauf gesucht. */
    public void librarySearched() {
        if (tracking) {
            librarySearched.set(true);
        }
    }

    public boolean hasSearchedLibrary() {
        return librarySearched.get();
    }

    /** Zählt eine Websuche, wenn noch weniger als {@code max} gelaufen sind. */
    public boolean tryWebSearch(int max) {
        if (!tracking) {
            return false;
        }
        while (true) {
            int current = webSearches.get();
            if (current >= max) {
                return false;
            }
            if (webSearches.compareAndSet(current, current + 1)) {
                return true;
            }
        }
    }

    /** Gibt eine gezählte Websuche zurück, die nichts gesucht hat (Kontingent, Suchdienst nicht erreichbar). */
    public void releaseWebSearch() {
        webSearches.updateAndGet(current -> Math.max(0, current - 1));
    }

    public int webSearches() {
        return webSearches.get();
    }
}
