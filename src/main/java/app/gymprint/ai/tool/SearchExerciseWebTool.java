package app.gymprint.ai.tool;

import app.gymprint.ai.service.ExerciseProposalService;
import app.gymprint.ai.service.WebSearchPort;
import app.gymprint.ai.service.WebSearchProperties;
import app.gymprint.ai.service.WebSearchUnavailableException;
import app.gymprint.exercise.domain.MuscleGroup;
import app.gymprint.exercise.service.ExerciseLibraryService;
import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.exercise.service.ExerciseSummaryDto;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/**
 * {@code search_exercise_web} (#102, FA-EXER-11 bis FA-EXER-15, docs/02 §3.7.7a): sucht eine fehlende Übung im Web und
 * legt eine Vorschau an, die erst die Person übernimmt. Der Server entscheidet jeden Schritt, nicht das Modell:
 *
 * <ol>
 *   <li>Nur im Chat (nicht im Hintergrundlauf), nur mit Suchdienst und erst nach {@code get_exercise_library} im Lauf.
 *   <li>Dublette vor der Suche: Gibt es die Übung unter diesem Namen oder Aliasnamen, kommt sie zurück.
 *   <li>Höchstens zwei Suchen je Lauf, jede zählt zum Tageskontingent; an den Suchdienst gehen nur Name und feste
 *       Zusatzbegriffe ({@link ExerciseResearch#query}).
 *   <li>Auswertung in einem eigenen Modellaufruf ohne Werkzeuge ({@link ExerciseResearch}); verlässlich erst mit zwei
 *       übereinstimmenden Quellen verschiedener Domains, sonst ähnliche Übungen und „Selbst anlegen“.
 *   <li>Dublette nach der Auswertung mit den gefundenen Namen beider Sprachen; nur ähnliche Übungen (Trigramme) nennt
 *       das Ergebnis neben der Vorschau, die Person entscheidet (wie „Meinst du …?“ in #56).
 * </ol>
 *
 * Treffertexte erreichen das Modell der Schleife nie, nur das Ergebnis dieses Werkzeugs (ohne Adressen).
 */
@Component
@Order(15)
class SearchExerciseWebTool implements CoachTool {

    private static final Logger LOG = LoggerFactory.getLogger(SearchExerciseWebTool.class);

    static final int MAX_NAME = 80;

    private static final String SCHEMA = ToolSchema.object()
        .string("name", "Name of the missing exercise only, as the user called it, e.g. \"Jefferson Curl\". No other words.")
        .required("name")
        .toJson();

    private final WebSearchPort search;
    private final WebSearchProperties properties;
    private final ExerciseService exercises;
    private final ExerciseLibraryService library;
    private final ExerciseProposalService proposals;
    private final ExerciseRefs refs;
    private final JsonMapper json;

    SearchExerciseWebTool(
        WebSearchPort search,
        WebSearchProperties properties,
        ExerciseService exercises,
        ExerciseLibraryService library,
        ExerciseProposalService proposals,
        ExerciseRefs refs,
        JsonMapper json
    ) {
        this.search = search;
        this.properties = properties;
        this.exercises = exercises;
        this.library = library;
        this.proposals = proposals;
        this.refs = refs;
        this.json = json;
    }

    @Override
    public String name() {
        return "search_exercise_web";
    }

    @Override
    public String description() {
        return (
            "Researches an exercise that is missing in the library on the web and shows the user a preview to accept. " +
            "Use it only after get_exercise_library found nothing suitable. Pass only the exercise name. " +
            "The exercise is created only when the user accepts the preview; never create it yourself afterwards."
        );
    }

    @Override
    public String inputSchema() {
        return SCHEMA;
    }

    @Override
    public ToolResult call(ToolRequest request) {
        // Argumente kommen mit zurückgeführten Platzhaltern; an die Suche geht der Name maskiert wie an den Anbieter
        String name = name(request.run().scrub(request.arguments().requiredText("name", 200)).replaceAll("\\[[^\\]]{0,40}\\]", " "));
        ToolSession session = request.session();
        if (session.background() || !search.available()) {
            return ToolResult.error("web_search_unavailable", "Web search is not available. Offer the user to create the exercise manually in the library.");
        }
        if (!session.state().hasSearchedLibrary()) {
            return ToolResult.error("library_first", "Search the library with get_exercise_library first.");
        }
        ExerciseService.Matches before = exercises.existing(request.ownerId(), List.of(name));
        if (!before.same().isEmpty()) {
            return exists(request, name, before.same());
        }
        if (!session.state().tryWebSearch(properties.maxSearchesPerRun())) {
            return ToolResult.error("search_limit", "At most " + properties.maxSearchesPerRun() + " web searches per answer. Answer with the results you have.");
        }
        if (!session.quota().reserve()) {
            session.state().releaseWebSearch();
            return ToolResult.error("quota_exceeded", "The daily limit of the coach is reached. Tell the user to try again tomorrow or to create the exercise manually.");
        }
        List<WebSearchPort.Hit> hits;
        try {
            hits = search.search(ExerciseResearch.query(name, request.language()), request.language(), properties.maxResults());
        } catch (WebSearchUnavailableException e) {
            LOG.warn("Websuche nicht verfügbar ({})", e.reason());
            session.quota().release();
            session.state().releaseWebSearch();
            return ToolResult.error("web_search_unavailable", "Web search is not available right now. Offer the user to create the exercise manually in the library.");
        }
        if (ExerciseResearch.domains(hits) < ExerciseResearch.MIN_SOURCES) {
            // Ohne einen Treffer gibt es die Bezeichnung im Web nicht (erfunden), sonst nur eine Quelle
            ExerciseResearch.Reason reason = hits.isEmpty() ? ExerciseResearch.Reason.NOT_FOUND : ExerciseResearch.Reason.SINGLE_SOURCE;
            return noResult(request, name, ExerciseResearch.Check.failed(reason, null));
        }
        Optional<String> answer;
        try {
            answer = session
                .model()
                .complete(
                    new ToolModel.Structured(
                        ExerciseResearch.prompt(name, hits, request.language()),
                        ExerciseResearch.schema(json),
                        ExerciseResearch.format(request.language()),
                        900,
                        0.2,
                        app.gymprint.ai.domain.AiUsageKind.WEB_SEARCH
                    )
                );
        } catch (RuntimeException e) {
            LOG.warn("Auswertung der Websuche fehlgeschlagen ({})", e.getClass().getSimpleName());
            answer = Optional.empty();
        }
        if (answer.isEmpty()) {
            return noResult(request, name, ExerciseResearch.Check.failed(ExerciseResearch.Reason.INVALID, null));
        }
        ExerciseResearch.Check check = ExerciseResearch.check(answer.get(), hits, name, json);
        if (!check.reliable()) {
            return noResult(request, name, check);
        }
        ExerciseService.Matches after = exercises.existing(request.ownerId(), ExerciseResearch.names(name, check.definition()));
        if (!after.same().isEmpty()) {
            return exists(request, name, after.same());
        }
        proposals.propose(request.ownerId(), session.messageId(), check.definition(), check.links());
        Map<String, Object> proposal = new LinkedHashMap<>();
        proposal.put("name", check.definition().get("en".equals(request.language()) ? "nameEn" : "nameDe"));
        proposal.put("muscleGroups", check.definition().get("muscleGroups"));
        proposal.put("equipment", check.definition().get("equipment"));
        proposal.put("sources", check.links().size());
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("outcome", "proposed");
        result.put("name", name);
        result.put("proposal", proposal);
        if (!after.similar().isEmpty()) {
            // Nur ähnlich (#56: „Meinst du …?“): die Person entscheidet an der Vorschau
            result.put("similar", after.similar().stream().map(item -> refs.compact(item, request.run())).toList());
        }
        result.put(
            "hint",
            "A preview card with Accept and Discard is shown below your answer. Tell the user briefly what you found and that " +
            "the exercise is added only after they accept it. If similar exercises are listed, mention them as alternatives. " +
            "Do not call create_exercise or add_exercise_to_plan for it now."
        );
        return ToolResult.ok(result);
    }

    /** Nur Buchstaben, Ziffern und einfache Satzzeichen; mehr als den Namen gibt die Suche nicht weiter (FA-EXER-15). */
    static String name(String raw) {
        String name = raw.replaceAll("[^\\p{L}\\p{N} \\-'.()/&+]", " ").replaceAll("\\s+", " ").strip();
        if (name.length() > MAX_NAME) {
            name = name.substring(0, MAX_NAME).strip();
        }
        if (name.length() < 2) {
            throw new ToolArgumentException("name must be the name of an exercise");
        }
        return name;
    }

    private ToolResult exists(ToolRequest request, String name, List<ExerciseSummaryDto> existing) {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("outcome", "exists");
        result.put("name", name);
        result.put("exercises", existing.stream().map(item -> refs.compact(item, request.run())).toList());
        result.put("hint", "The exercise already exists in the library, maybe under another name. Offer these exercises to the user instead of a new one.");
        return ToolResult.ok(result);
    }

    private ToolResult noResult(ToolRequest request, String name, ExerciseResearch.Check check) {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("outcome", "no_reliable_source");
        result.put("name", name);
        result.put("reason", check.reason().wire());
        result.put("similar", similar(request, name, check.mainMuscle()).stream().map(item -> refs.compact(item, request.run())).toList());
        result.put(
            "hint",
            "Nothing reliable was found, so no exercise was created. Tell the user that, do not invent details, name the similar " +
            "exercises if there are any and offer to create the exercise manually in the library (\"Create own exercise\")."
        );
        return ToolResult.ok(result);
    }

    /** Ähnliche vorhandene Übungen: nach der Hauptmuskelgruppe, sonst nach den Wörtern des Namens. */
    private List<ExerciseSummaryDto> similar(ToolRequest request, String name, MuscleGroup main) {
        Set<UUID> seen = new LinkedHashSet<>();
        List<ExerciseSummaryDto> similar = new ArrayList<>();
        List<String> queries = new ArrayList<>();
        if (main == null) {
            for (String word : name.split(" ")) {
                if (word.length() >= 4) {
                    queries.add(word);
                }
            }
        } else {
            queries.add(null);
        }
        for (String query : queries) {
            ExerciseLibraryService.ExercisePageDto page = library.search(
                new ExerciseLibraryService.SearchQuery(
                    query,
                    main == null ? List.of() : List.of(main.wire()),
                    List.of(),
                    List.of(),
                    List.of(),
                    List.of(),
                    request.language(),
                    0,
                    5,
                    request.ownerId()
                )
            );
            for (ExerciseSummaryDto item : page.items()) {
                if (similar.size() < 5 && seen.add(item.id())) {
                    similar.add(item);
                }
            }
        }
        return similar;
    }
}
