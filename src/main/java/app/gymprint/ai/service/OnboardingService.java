package app.gymprint.ai.service;

import app.gymprint.account.service.UserProfileService;
import app.gymprint.ai.domain.AgentRunStatus;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.domain.ChatRole;
import app.gymprint.ai.domain.Conversation;
import app.gymprint.ai.domain.OnboardingConversation;
import app.gymprint.ai.domain.OnboardingStatus;
import app.gymprint.ai.repository.AgentRunRepository;
import app.gymprint.ai.repository.OnboardingConversationRepository;
import app.gymprint.ai.service.OnboardingStore.OnboardingDto;
import app.gymprint.gym.service.GymPreferenceSyncHandler;
import app.gymprint.gym.service.GymService;
import app.gymprint.profile.domain.ProfileSection;
import app.gymprint.profile.service.HealthConsentService;
import app.gymprint.profile.service.ProfileErrors;
import app.gymprint.profile.service.ProfileService;
import app.gymprint.program.service.ProgramProposalService;
import app.gymprint.program.service.ProgramService;
import app.gymprint.program.service.ProgramSettingsSyncHandler;
import app.gymprint.program.service.ProposalDecisions;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.time.Clock;
import java.time.DayOfWeek;
import java.time.Instant;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.databind.JsonNode;

/**
 * Erstgespräch auf dem Server (#111, docs/02 §3.7.14, FA-ONB-03 bis FA-ONB-14): starten oder fortsetzen, Antwort
 * senden (Lauf mit Ereignisstrom wie im Chat, Priorität des Chats), Einwilligung für Gesundheitsangaben, „Reicht so“,
 * Korrektur der Zusammenfassung, Bestätigung und Abbruch. Der Zustand liegt auf dem Server, jedes Gerät setzt nahtlos
 * fort. Vor der Bestätigung schreibt das Gespräch nichts in Profil oder Einstellungen; die Bestätigung schreibt alles in
 * einer Transaktion mit Herkunft „Erstgespräch“ und startet danach den ersten Planvorschlag (Auslöser „erstmalig“).
 */
@Service
public class OnboardingService {

    private static final Logger LOG = LoggerFactory.getLogger(OnboardingService.class);
    private static final Set<AgentRunStatus> ACTIVE = EnumSet.of(AgentRunStatus.QUEUED, AgentRunStatus.RUNNING);
    /** Höchstlänge des Freitexts einer Einschränkung wie im Profil ({@code ProfileValues.MAX_NOTE}). */
    private static final int LIMITATION_NOTE_MAX = 500;
    private static final List<OnboardingStatus> OPEN = List.of(OnboardingStatus.RUNNING, OnboardingStatus.SUMMARY);

    private final OnboardingConversationRepository onboardings;
    private final AgentRunRepository runs;
    private final OnboardingStore store;
    private final OnboardingTexts texts;
    private final OnboardingResolver resolver;
    private final OnboardingMetrics metrics;
    private final AgentRunService agent;
    private final AiAccessGuard guard;
    private final ProfileService profiles;
    private final HealthConsentService consents;
    private final GymService gyms;
    private final GymPreferenceSyncHandler gymPreferences;
    private final ProgramSettingsSyncHandler programSettings;
    private final ProgramService programs;
    private final ProgramProposals proposals;
    private final ProposalDecisions decisions;
    private final UserProfileService accounts;
    private final Clock clock;
    private final TransactionTemplate tx;

    OnboardingService(
        OnboardingConversationRepository onboardings,
        AgentRunRepository runs,
        OnboardingStore store,
        OnboardingTexts texts,
        OnboardingResolver resolver,
        OnboardingMetrics metrics,
        AgentRunService agent,
        AiAccessGuard guard,
        ProfileService profiles,
        HealthConsentService consents,
        GymService gyms,
        GymPreferenceSyncHandler gymPreferences,
        ProgramSettingsSyncHandler programSettings,
        ProgramService programs,
        ProgramProposals proposals,
        ProposalDecisions decisions,
        UserProfileService accounts,
        Clock clock,
        PlatformTransactionManager transactions
    ) {
        this.onboardings = onboardings;
        this.runs = runs;
        this.store = store;
        this.texts = texts;
        this.resolver = resolver;
        this.metrics = metrics;
        this.agent = agent;
        this.guard = guard;
        this.profiles = profiles;
        this.consents = consents;
        this.gyms = gyms;
        this.gymPreferences = gymPreferences;
        this.programSettings = programSettings;
        this.programs = programs;
        this.proposals = proposals;
        this.decisions = decisions;
        this.accounts = accounts;
        this.clock = clock;
        this.tx = new TransactionTemplate(transactions);
    }

    /** Ergebnis einer Antwort: der Lauf (Ereignisstrom) oder nach der Bestätigung eine Rückfrage zum Vorschlag (#108). */
    public record TurnResult(OnboardingDto onboarding, AgentRunService.StartedRun run, ProgramProposalService.Started followUp) {}

    /**
     * Ergebnis der Bestätigung: der erste Vorschlag (leer, wenn er nicht starten konnte) und die Zustimmung zur
     * Standorterkennung, die nur auf dem Gerät gespeichert wird ({@code DeviceSetting}, docs/02 §3.3).
     */
    public record Confirmed(OnboardingDto onboarding, ProgramProposalService.Started proposal, Boolean locationDetection) {}

    // --- Lesen ------------------------------------------------------------------------------------------------------

    /** Offenes Gespräch der Person (zum Fortsetzen auf jedem Gerät). */
    public Optional<OnboardingDto> current(UUID ownerId) {
        return tx.execute(status -> onboardings.findFirstByOwnerIdAndStatusInOrderByStartedAtDescIdDesc(ownerId, OPEN).map(this::dto));
    }

    public OnboardingDto get(UUID ownerId, UUID id) {
        return tx.execute(status -> dto(store.require(ownerId, id)));
    }

    private OnboardingDto dto(OnboardingConversation onboarding) {
        OnboardingDto dto = store.dto(onboarding, store.state(onboarding));
        boolean working = runs.existsByOwnerIdAndConversationIdAndStatusIn(onboarding.getOwnerId(), onboarding.getConversationId(), ACTIVE);
        return new OnboardingDto(
            dto.id(),
            dto.conversationId(),
            dto.status(),
            dto.repeated(),
            dto.questions(),
            dto.remaining(),
            dto.pending(),
            dto.fields(),
            dto.assumptions(),
            dto.consent(),
            working,
            dto.proposalId(),
            dto.startedAt(),
            dto.endedAt(),
            dto.messages()
        );
    }

    // --- Starten ----------------------------------------------------------------------------------------------------

    /**
     * Startet ein Gespräch oder liefert das offene (FA-ONB-13). Gab es schon ein bestätigtes oder stehen die
     * Pflichtangaben im Profil, ist es ein erneutes Gespräch (FA-ONB-14): gespeicherte Werte als „bestätigt“ vorbelegt,
     * gefragt wird nur nach Änderungen. Ohne Trainer 503, ohne dass etwas entsteht.
     */
    public OnboardingDto start(UUID ownerId) {
        guard.check(ownerId, AiPurpose.CHAT);
        Optional<OnboardingDto> open = current(ownerId);
        if (open.isPresent()) {
            return open.get();
        }
        String language = language(ownerId);
        try {
            OnboardingDto started = tx.execute(status -> {
                Instant now = clock.instant();
                OnboardingState state = new OnboardingState();
                boolean repeated = preload(ownerId, state, language);
                Conversation conversation = store.conversation(ownerId, now);
                store.message(ownerId, conversation.getId(), ChatRole.ASSISTANT, texts.text(language, repeated ? "onboarding.greeting.repeated" : "onboarding.greeting"));
                if (repeated) {
                    state.pending = new OnboardingState.Question(
                        OnboardingState.ASK_CHANGES,
                        null,
                        List.of(new OnboardingState.Chip(texts.text(language, "onboarding.chip.nothingChanged"), OnboardingRules.ENOUGH))
                    );
                } else {
                    state.pending = new OnboardingState.Question(OnboardingState.ASK_OPEN, null, List.of());
                }
                OnboardingConversation onboarding = new OnboardingConversation(UUID.randomUUID(), ownerId, conversation.getId(), repeated, store.write(state), now);
                return dto(store.save(onboarding, state));
            });
            metrics.started(started.repeated());
            return started;
        } catch (DataIntegrityViolationException e) {
            // gleichzeitig gestartet: der eindeutige Teilindex entscheidet
            return current(ownerId).orElseThrow(OnboardingClosedException::new);
        }
    }

    /** Gespeicherte Angaben als „bestätigt“ vorbelegen; {@code true}, wenn es ein erneutes Gespräch ist. */
    private boolean preload(UUID ownerId, OnboardingState state, String language) {
        ProfileService.CoachProfile profile = profiles.coachProfile(ownerId);
        boolean confirmedBefore = onboardings.existsByOwnerIdAndStatus(ownerId, OnboardingStatus.CONFIRMED);
        boolean profileComplete = profile.mainGoal() != null && profile.experience() != null && profile.daysPerWeek() != null && profile.sessionMinutes() != null;
        if (!confirmedBefore && !profileComplete) {
            return false;
        }
        preset(state, OnboardingField.GOAL, profile.mainGoal());
        preset(state, OnboardingField.SECONDARY_GOAL, profile.secondaryGoal());
        preset(state, OnboardingField.EXPERIENCE, profile.experience());
        preset(state, OnboardingField.TRAINING_YEARS, profile.trainingYears());
        preset(state, OnboardingField.DAYS_PER_WEEK, profile.daysPerWeek());
        preset(state, OnboardingField.SESSION_MINUTES, profile.sessionMinutes());
        if (!profile.preferredWeekdays().isEmpty()) {
            preset(state, OnboardingField.PREFERRED_DAYS, profile.preferredWeekdays().stream().map(day -> OnboardingExtraction.WEEKDAYS.get(day.getValue() - 1)).toList());
        }
        profile.health().ifPresent(health -> {
            if (!health.bodyAreas().isEmpty() || !health.avoidedMovements().isEmpty()) {
                preset(state, OnboardingField.LIMITATIONS, OnboardingTurns.limitationValue(health.bodyAreas(), health.avoidedMovements(), null));
            }
            state.consent = OnboardingState.CONSENT_GRANTED;
        });
        gymPreferences.read(ownerId, ownerId).ifPresent(preference -> {
            Object home = preference.get("homeGymId");
            Object provider = preference.get("providerId");
            if (home != null) {
                gyms.readable(ownerId, UUID.fromString(String.valueOf(home))).ifPresent(gym -> preset(state, OnboardingField.GYM, gymValue("gym", gym.id(), gym.name())));
            } else if (provider != null) {
                gyms.activeProvider(UUID.fromString(String.valueOf(provider))).ifPresent(found -> preset(state, OnboardingField.GYM, gymValue("provider", found.id(), found.name())));
            }
        });
        programSettings.read(ownerId, ownerId).ifPresent(settings -> preset(state, OnboardingField.AUTO_UPDATE, settings.get("autoUpdate")));
        // Erneutes Gespräch: optionale Felder gelten als angefragt
        for (OnboardingField field : OnboardingField.values()) {
            state.field(field).asked = Math.max(1, state.field(field).asked);
        }
        return true;
    }

    private static Map<String, Object> gymValue(String kind, UUID id, String name) {
        Map<String, Object> value = new LinkedHashMap<>();
        value.put("kind", kind);
        value.put("id", id.toString());
        value.put("name", name);
        return value;
    }

    private static void preset(OnboardingState state, OnboardingField field, Object value) {
        if (value == null) {
            return;
        }
        OnboardingState.Field entry = state.field(field);
        entry.value = value;
        entry.status = OnboardingState.CONFIRMED;
        entry.confidence = 1.0;
        entry.changed = false;
    }

    // --- Antworten --------------------------------------------------------------------------------------------------

    /**
     * Antwort der Person ({@code chip}: Wert eines Antwortvorschlags, {@code audio}: auf dem Gerät gesprochen). Startet
     * einen Lauf; nach der Bestätigung wird sie zur Rückfrage zum ersten Vorschlag (FA-ONB-12, #108).
     */
    public TurnResult send(UUID ownerId, UUID id, String text, String chip, boolean audio, boolean admin) {
        OnboardingConversation onboarding = tx.execute(status -> store.require(ownerId, id));
        if (onboarding.getStatus() == OnboardingStatus.CONFIRMED && onboarding.getProposalId() != null) {
            return followUp(ownerId, onboarding, text);
        }
        OnboardingStore.requireOpen(onboarding);
        if (OnboardingState.Turn.CONSENT_GRANTED.equals(chip) || OnboardingState.Turn.CONSENT_DECLINED.equals(chip)) {
            return consent(ownerId, id, OnboardingState.Turn.CONSENT_GRANTED.equals(chip), app.gymprint.profile.domain.HealthDataConsent.CURRENT_VERSION, admin);
        }
        AgentRunService.StartedRun run = agent.sendOnboarding(ownerId, onboarding.getConversationId(), text, admin, started -> {
            OnboardingConversation current = store.require(ownerId, id);
            OnboardingStore.requireOpen(current);
            OnboardingState state = store.state(current);
            state.turn = new OnboardingState.Turn(OnboardingState.Turn.MESSAGE, started.userMessageId().toString(), chip);
            if (audio) {
                state.audioAnswers++;
            }
            store.save(current, state);
        });
        metrics.answer(audio);
        return new TurnResult(get(ownerId, id), run, null);
    }

    /**
     * Einwilligung für Gesundheitsangaben im Gespräch (FA-ONB-05): erteilt (in der gezeigten Fassung, über den
     * {@code HealthConsentService}) übernimmt der nächste Lauf die vorgemerkten Stellen; abgelehnt schwärzt er sie in
     * der gespeicherten Nachricht und sagt, dass er die Angabe nicht verwendet.
     */
    public TurnResult consent(UUID ownerId, UUID id, boolean granted, int version, boolean admin) {
        OnboardingConversation onboarding = tx.execute(status -> store.require(ownerId, id));
        OnboardingStore.requireOpen(onboarding);
        OnboardingState before = store.state(onboarding);
        if (!OnboardingState.CONSENT_OPEN.equals(before.consent)) {
            throw new OnboardingClosedException();
        }
        if (granted) {
            consents.grant(ownerId, version);
        }
        String language = language(ownerId);
        String kind = granted ? OnboardingState.Turn.CONSENT_GRANTED : OnboardingState.Turn.CONSENT_DECLINED;
        String text = texts.text(language, granted ? "onboarding.user.consentGranted" : "onboarding.user.consentDeclined");
        AgentRunService.StartedRun run = agent.sendOnboarding(ownerId, onboarding.getConversationId(), text, admin, started -> {
            OnboardingConversation current = store.require(ownerId, id);
            OnboardingState state = store.state(current);
            state.turn = new OnboardingState.Turn(kind, started.userMessageId().toString(), null);
            store.save(current, state);
        });
        return new TurnResult(get(ownerId, id), run, null);
    }

    /** „Reicht so, erstell den Plan“ (FA-ONB-07): sofort die Zusammenfassung mit genannten Annahmen, ohne Modell. */
    public OnboardingDto enough(UUID ownerId, UUID id) {
        String language = language(ownerId);
        return tx.execute(status -> {
            OnboardingConversation onboarding = store.require(ownerId, id);
            OnboardingStore.requireOpen(onboarding);
            requireIdle(onboarding);
            OnboardingState state = store.state(onboarding);
            store.message(ownerId, onboarding.getConversationId(), ChatRole.USER, texts.text(language, "onboarding.user.enough"));
            List<String> notices = new ArrayList<>();
            boolean inSummary = OnboardingStore.summary(onboarding);
            OnboardingRules.Step step = OnboardingRules.next(state, true, inSummary, onboarding.isRepeated());
            if (!state.passages.isEmpty()) {
                store.redact(ownerId, state);
                OnboardingTurns.declineLimitations(state);
                notices.add(texts.text(language, "onboarding.notice.consentLapsed"));
            }
            notices.addAll(texts.assumptions(language, step.assumed(), state));
            state.pending.chips = new ArrayList<>(texts.chips(language, step, state));
            String summary = (String.join(" ", notices) + (notices.isEmpty() ? "" : "\n\n") + texts.summary(language, state)).strip();
            store.message(ownerId, onboarding.getConversationId(), ChatRole.ASSISTANT, summary);
            onboarding.changeStatus(OnboardingStatus.SUMMARY, null);
            if (!inSummary) {
                metrics.summary(state.questions);
            }
            return dto(store.save(onboarding, state));
        });
    }

    /** Ungültige Korrektur (400). */
    static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.type("onboarding-invalid"), "error.ai.onboardingInvalid");
    }

    /**
     * Korrektur durch Antippen (FA-ONB-08): ein Feld mit neuem Wert, geprüft wie die Extraktion (Bereiche, Listen;
     * Gym über die Gym-Suche, Übungen über die Bibliothek). Einschränkungen nur mit Einwilligung (403). {@code null}
     * leert ein optionales Feld.
     */
    public OnboardingDto correct(UUID ownerId, UUID id, String fieldName, JsonNode value) {
        OnboardingField field = OnboardingRules.field(fieldName);
        if (field == null) {
            throw invalid();
        }
        if (field == OnboardingField.LIMITATIONS && !profiles.healthConsent(ownerId)) {
            throw ProfileErrors.healthConsentRequired();
        }
        String language = language(ownerId);
        return tx.execute(status -> {
            OnboardingConversation onboarding = store.require(ownerId, id);
            OnboardingStore.requireOpen(onboarding);
            requireIdle(onboarding);
            OnboardingState state = store.state(onboarding);
            OnboardingState.Field entry = state.field(field);
            boolean wasKnown = entry.known();
            if (value == null || value.isNull()) {
                if (field.required()) {
                    throw invalid();
                }
                entry.clear();
                entry.changed = false;
                entry.asked = Math.max(1, entry.asked);
            } else {
                entry.set(corrected(ownerId, field, value, language), 1.0, null, OnboardingState.CONFIRMED);
                state.assumptions.remove(field.wire());
            }
            if (field == OnboardingField.LIMITATIONS) {
                state.consent = OnboardingState.CONSENT_GRANTED;
            }
            if (wasKnown) {
                state.corrections++;
            }
            return dto(store.save(onboarding, state));
        });
    }

    private Object corrected(UUID ownerId, OnboardingField field, JsonNode value, String language) {
        switch (field) {
            case GYM -> {
                if (value.isString()) {
                    Map<String, Object> resolved = resolver.gym(ownerId, value.asString());
                    if (!"gym".equals(resolved.get("kind")) && !"provider".equals(resolved.get("kind"))) {
                        throw invalid();
                    }
                    return resolved;
                }
                String kind = value.path("kind").asString("");
                if ("none".equals(kind)) {
                    return Map.of("kind", "none");
                }
                try {
                    UUID gymId = UUID.fromString(value.path("id").asString(""));
                    return resolver.gymById(ownerId, kind, gymId).orElseThrow(OnboardingService::invalid);
                } catch (IllegalArgumentException e) {
                    throw invalid();
                }
            }
            case PREFERENCES -> {
                List<String> favorites = strings(value.path("favorites"));
                List<String> disliked = strings(value.path("disliked"));
                OnboardingResolver.Resolved liked = resolver.exercises(ownerId, favorites, language);
                OnboardingResolver.Resolved avoided = resolver.exercises(ownerId, disliked, language);
                Map<String, Object> resolved = new LinkedHashMap<>();
                resolved.put("favorites", liked.found());
                resolved.put("disliked", avoided.found());
                List<String> unresolved = new ArrayList<>(liked.unresolved());
                unresolved.addAll(avoided.unresolved());
                resolved.put("unresolved", unresolved);
                return resolved;
            }
            case EXCLUSIONS -> {
                OnboardingResolver.Resolved resolved = resolver.exercises(ownerId, strings(value), language);
                Map<String, Object> result = new LinkedHashMap<>();
                result.put("exercises", resolved.found());
                result.put("unresolved", resolved.unresolved());
                return result;
            }
            case LIMITATIONS -> {
                // Bereiche und Bewegungen wie in der Extraktion; der Freitext aus dem Gespräch bleibt bei einer
                // Korrektur erhalten, sonst ginge er mit der Zusammenfassung verloren
                Object parsed = OnboardingExtraction.value(field, value);
                if (!(parsed instanceof Map<?, ?> limitation)) {
                    throw invalid();
                }
                JsonNode note = value.path("note");
                String text = note.isString() && !note.asString().isBlank() ? OnboardingExtraction.limit(note.asString().strip(), LIMITATION_NOTE_MAX) : null;
                return OnboardingTurns.limitationValue(strings(limitation.get("bodyAreas")), strings(limitation.get("avoidedMovements")), text);
            }
            case NOTES -> {
                List<String> notes = strings(value).stream().map(note -> OnboardingExtraction.limit(note, 300)).limit(5).toList();
                return notes;
            }
            default -> {
                Object parsed = OnboardingExtraction.value(field, value);
                if (parsed == null) {
                    throw invalid();
                }
                return parsed;
            }
        }
    }

    private static List<String> strings(JsonNode node) {
        List<String> values = new ArrayList<>();
        for (JsonNode item : node) {
            if (item.isString() && !item.asString().isBlank() && values.size() < OnboardingExtraction.MAX_ITEMS) {
                values.add(item.asString().strip());
            }
        }
        return values;
    }

    // --- Bestätigen und Abbrechen -----------------------------------------------------------------------------------

    /**
     * Bestätigt die Zusammenfassung (FR-24, FA-ONB-09): eine Transaktion schreibt Fitnessprofil, Vorlieben,
     * Einschränkungen (nur mit Einwilligung), Notizen, Gym-Vorliebe und „Automatisch nach Leistung“, je Abschnitt mit
     * Herkunft „Erstgespräch“. Nur Werte aus diesem Gespräch; vorbelegte bleiben, wie sie sind. Danach startet der erste
     * Vorschlag (#107, Auslöser „erstmalig“), bei einem erneuten Gespräch nur ohne aktives Programm.
     */
    public Confirmed confirm(UUID ownerId, UUID id) {
        String language = language(ownerId);
        Boolean[] location = { null };
        boolean[] propose = { false };
        int[] corrections = { 0 };
        tx.executeWithoutResult(status -> {
            OnboardingConversation onboarding = store.require(ownerId, id);
            if (onboarding.getStatus() != OnboardingStatus.SUMMARY) {
                throw new OnboardingClosedException();
            }
            requireIdle(onboarding);
            OnboardingState state = store.state(onboarding);
            write(ownerId, onboarding.getConversationId(), state);
            OnboardingState.Field locationField = state.fields.get(OnboardingField.LOCATION_DETECTION.wire());
            if (locationField != null && locationField.known() && locationField.value instanceof Boolean value) {
                location[0] = value;
            }
            if (locationField != null) {
                // Gerätezustimmung bleibt nicht auf dem Server (DeviceSetting, docs/02 §3.3)
                locationField.value = null;
            }
            state.pending = null;
            onboarding.changeStatus(OnboardingStatus.CONFIRMED, clock.instant());
            store.save(onboarding, state);
            corrections[0] = state.corrections;
            propose[0] = !onboarding.isRepeated() || programs.active(ownerId).isEmpty();
        });
        metrics.finished("confirmed", corrections[0]);
        ProgramProposalService.Started proposal = null;
        if (propose[0]) {
            try {
                proposal = proposals.request(ownerId, ProgramProposalService.Trigger.INITIAL, ProgramProposalService.GymRequest.DEFAULT, null);
            } catch (RuntimeException e) {
                // Trainer aus oder Grenze erreicht: die Angaben sind trotzdem gespeichert
                LOG.info("Erstgespräch bestätigt, erster Vorschlag nicht gestartet ({})", e.getClass().getSimpleName());
            }
        }
        ProgramProposalService.Started started = proposal;
        OnboardingDto dto = tx.execute(status -> {
            OnboardingConversation onboarding = store.require(ownerId, id);
            if (started != null) {
                onboarding.assignProposal(started.proposalId());
                onboarding = store.save(onboarding, store.state(onboarding));
            }
            store.message(ownerId, onboarding.getConversationId(), ChatRole.ASSISTANT, texts.text(language, started != null ? "onboarding.confirmed" : "onboarding.confirmed.noProposal"));
            return dto(onboarding);
        });
        return new Confirmed(dto, started, location[0]);
    }

    /** Schreibt die Werte aus dem Gespräch (in der Transaktion der Bestätigung). */
    private void write(UUID ownerId, UUID conversationId, OnboardingState state) {
        Map<ProfileSection, String> quotes = new EnumMap<>(ProfileSection.class);
        quote(quotes, ProfileSection.GOAL, state, OnboardingField.GOAL, OnboardingField.SECONDARY_GOAL);
        quote(quotes, ProfileSection.EXPERIENCE, state, OnboardingField.EXPERIENCE, OnboardingField.TRAINING_YEARS);
        quote(quotes, ProfileSection.AVAILABILITY, state, OnboardingField.DAYS_PER_WEEK, OnboardingField.SESSION_MINUTES, OnboardingField.PREFERRED_DAYS);
        quote(quotes, ProfileSection.LIMITATIONS, state, OnboardingField.LIMITATIONS);
        quote(quotes, ProfileSection.PREFERENCES, state, OnboardingField.PREFERENCES, OnboardingField.EXCLUSIONS);
        List<String> notes = new ArrayList<>();
        Object noteValue = changed(state, OnboardingField.NOTES);
        if (noteValue instanceof List<?> list) {
            list.forEach(note -> notes.add(String.valueOf(note)));
        }
        List<UUID> favorites = new ArrayList<>();
        List<UUID> disliked = new ArrayList<>();
        List<UUID> excluded = new ArrayList<>();
        if (changed(state, OnboardingField.PREFERENCES) instanceof Map<?, ?> preferences) {
            ids(preferences.get("favorites"), favorites);
            ids(preferences.get("disliked"), disliked);
            unresolved(preferences.get("unresolved"), notes);
        }
        if (changed(state, OnboardingField.EXCLUSIONS) instanceof Map<?, ?> exclusions) {
            ids(exclusions.get("exercises"), excluded);
            unresolved(exclusions.get("unresolved"), notes);
        }
        ProfileService.Limitations limitations = null;
        if (changed(state, OnboardingField.LIMITATIONS) instanceof Map<?, ?> limitation) {
            limitations = new ProfileService.Limitations(
                strings(limitation.get("bodyAreas")),
                strings(limitation.get("avoidedMovements")),
                limitation.get("note") == null ? null : String.valueOf(limitation.get("note"))
            );
        }
        List<DayOfWeek> weekdays = changed(state, OnboardingField.PREFERRED_DAYS) instanceof List<?> days ? OnboardingExtraction.weekdays(strings(days)) : null;
        profiles.applyConversation(
            ownerId,
            new ProfileService.ConversationAnswers(
                (String) changed(state, OnboardingField.GOAL),
                (String) changed(state, OnboardingField.SECONDARY_GOAL),
                (String) changed(state, OnboardingField.EXPERIENCE),
                integer(changed(state, OnboardingField.TRAINING_YEARS)),
                integer(changed(state, OnboardingField.DAYS_PER_WEEK)),
                weekdays,
                integer(changed(state, OnboardingField.SESSION_MINUTES)),
                limitations,
                favorites,
                disliked,
                excluded,
                notes,
                quotes
            ),
            conversationId
        );
        Instant now = clock.instant();
        if (changed(state, OnboardingField.GYM) instanceof Map<?, ?> gym && gym.get("id") != null) {
            Map<String, Object> patch = new LinkedHashMap<>();
            if ("gym".equals(gym.get("kind"))) {
                patch.put("homeGymId", String.valueOf(gym.get("id")));
                patch.put("providerId", null);
            } else if ("provider".equals(gym.get("kind"))) {
                patch.put("providerId", String.valueOf(gym.get("id")));
                patch.put("homeGymId", null);
            }
            if (!patch.isEmpty()) {
                gymPreferences.apply(ownerId, new SyncOperation(UUID.randomUUID(), GymPreferenceSyncHandler.ENTITY, ownerId, null, SyncOperationType.CREATE, patch, null, now));
            }
        }
        if (changed(state, OnboardingField.AUTO_UPDATE) instanceof Boolean autoUpdate) {
            Map<String, Object> patch = new LinkedHashMap<>();
            patch.put("autoUpdate", autoUpdate);
            programSettings.apply(ownerId, new SyncOperation(UUID.randomUUID(), ProgramSettingsSyncHandler.ENTITY, ownerId, null, SyncOperationType.CREATE, patch, null, now));
        }
    }

    /** Wert, wenn er aus diesem Gespräch stammt und bekannt ist; sonst {@code null}. */
    private static Object changed(OnboardingState state, OnboardingField field) {
        OnboardingState.Field entry = state.fields.get(field.wire());
        return entry != null && entry.changed && entry.known() ? entry.value : null;
    }

    private static void quote(Map<ProfileSection, String> quotes, ProfileSection section, OnboardingState state, OnboardingField... fields) {
        for (OnboardingField field : fields) {
            OnboardingState.Field entry = state.fields.get(field.wire());
            if (entry != null && entry.changed && entry.quote != null) {
                quotes.put(section, entry.quote);
                return;
            }
        }
    }

    private static void ids(Object entries, List<UUID> target) {
        if (entries instanceof List<?> list) {
            for (Object entry : list) {
                if (entry instanceof Map<?, ?> map && map.get("id") != null) {
                    target.add(UUID.fromString(String.valueOf(map.get("id"))));
                }
            }
        }
    }

    /** Übungen, die die Bibliothek nicht kennt, bleiben als Notiz erhalten (FA-ONB-11). */
    private static void unresolved(Object names, List<String> notes) {
        if (names instanceof List<?> list) {
            list.forEach(name -> notes.add(String.valueOf(name)));
        }
    }

    private static List<String> strings(Object value) {
        List<String> result = new ArrayList<>();
        if (value instanceof List<?> list) {
            list.forEach(item -> result.add(String.valueOf(item)));
        }
        return result;
    }

    private static Integer integer(Object value) {
        return value instanceof Number number ? number.intValue() : null;
    }

    /** Bricht ab: nichts wird geschrieben, offene Gesundheitsstellen werden geschwärzt. */
    public OnboardingDto cancel(UUID ownerId, UUID id) {
        OnboardingDto dto = tx.execute(status -> {
            OnboardingConversation onboarding = store.require(ownerId, id);
            OnboardingStore.requireOpen(onboarding);
            requireIdle(onboarding);
            OnboardingState state = store.state(onboarding);
            store.redact(ownerId, state);
            if (OnboardingState.CONSENT_OPEN.equals(state.consent)) {
                OnboardingTurns.declineLimitations(state);
            }
            state.pending = null;
            onboarding.changeStatus(OnboardingStatus.CANCELLED, clock.instant());
            return dto(store.save(onboarding, state));
        });
        metrics.finished("cancelled", 0);
        return dto;
    }

    /** Nach der Bestätigung: Rückfrage zum ersten Vorschlag im selben Gespräch (FA-ONB-12, über #108). */
    private TurnResult followUp(UUID ownerId, OnboardingConversation onboarding, String text) {
        ProgramProposalService.GymRequest gym = decisions.followUpGym(ownerId, onboarding.getProposalId());
        ProgramProposalService.Started started = proposals.request(ownerId, ProgramProposalService.Trigger.FOLLOW_UP, gym, OnboardingExtraction.limit(text, 500));
        String language = language(ownerId);
        OnboardingDto dto = tx.execute(status -> {
            OnboardingConversation current = store.require(ownerId, onboarding.getId());
            store.message(ownerId, current.getConversationId(), ChatRole.USER, text);
            store.message(ownerId, current.getConversationId(), ChatRole.ASSISTANT, texts.text(language, "onboarding.followUp"));
            current.assignProposal(started.proposalId());
            return dto(store.save(current, store.state(current)));
        });
        return new TurnResult(dto, null, started);
    }

    private void requireIdle(OnboardingConversation onboarding) {
        if (runs.existsByOwnerIdAndConversationIdAndStatusIn(onboarding.getOwnerId(), onboarding.getConversationId(), ACTIVE)) {
            throw new CoachBusyException(runs.findFirstByOwnerIdAndStatusIn(onboarding.getOwnerId(), ACTIVE).map(run -> run.getId()).orElse(null));
        }
    }

    private String language(UUID ownerId) {
        return OnboardingTexts.language(accounts.get(ownerId).getLanguage());
    }
}
