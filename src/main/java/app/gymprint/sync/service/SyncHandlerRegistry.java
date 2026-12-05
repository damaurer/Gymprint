package app.gymprint.sync.service;

import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.springframework.stereotype.Component;

/** Alle {@link SyncHandler} der Fachmodule nach ihrem Namen (#48). Doppelte Namen verhindern den Start. */
@Component
public class SyncHandlerRegistry {

    private final Map<String, SyncHandler> handlers;

    public SyncHandlerRegistry(List<SyncHandler> handlers) {
        this.handlers = handlers.stream().collect(Collectors.toUnmodifiableMap(SyncHandler::entity, Function.identity()));
    }

    public Optional<SyncHandler> find(String entity) {
        return Optional.ofNullable(handlers.get(entity));
    }

    /** Handler in fester Reihenfolge, z. B. für die Erstbefüllung. */
    public List<SyncHandler> all() {
        return handlers.values().stream().sorted(java.util.Comparator.comparing(SyncHandler::entity)).toList();
    }
}
