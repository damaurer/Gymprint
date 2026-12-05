package app.gymprint;

import static com.tngtech.archunit.base.DescribedPredicate.not;
import static com.tngtech.archunit.core.domain.JavaClass.Predicates.resideInAPackage;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.methods;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

import app.gymprint.domain.AbstractEntity;
import app.gymprint.domain.OptionallyOwned;
import app.gymprint.domain.OwnedEntity;
import app.gymprint.repository.OwnedRepository;
import com.tngtech.archunit.base.DescribedPredicate;
import com.tngtech.archunit.core.domain.JavaClass;
import com.tngtech.archunit.core.domain.JavaMethod;
import com.tngtech.archunit.core.domain.JavaModifier;
import com.tngtech.archunit.core.domain.JavaParameterizedType;
import com.tngtech.archunit.core.domain.JavaType;
import com.tngtech.archunit.lang.ArchCondition;
import com.tngtech.archunit.lang.ArchRule;
import com.tngtech.archunit.lang.ConditionEvents;
import com.tngtech.archunit.lang.SimpleConditionEvent;
import jakarta.persistence.Entity;
import java.net.http.HttpClient;
import java.util.Arrays;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.ListCrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestTemplate;

/** Architekturregeln aus ADR 0001, ADR 0005 und docs/02 §3.1; geprüft in {@link ArchitectureTest}. */
final class ArchitectureRules {

    /** Fachmodule aus docs/02 §3.1. */
    static final String[] MODULES = {
        "account",
        "admin",
        "ai",
        "catalog",
        "exercise",
        "gym",
        "importexport",
        "notification",
        "nutrition",
        "profile",
        "program",
        "rival",
        "settings",
        "sync",
        "workout",
    };

    private ArchitectureRules() {}

    static final ArchRule CONTROLLERS_DO_NOT_USE_REPOSITORIES = noClasses()
        .that()
        .resideInAPackage("..web..")
        .should()
        .dependOnClassesThat()
        .resideInAPackage("..repository..")
        .because("Controller arbeiten nur über Dienste (docs/02 §3.1)")
        .allowEmptyShould(true);

    static final ArchRule AI_DOES_NOT_ACCESS_RIVAL = noClasses()
        .that()
        .resideInAPackage("app.gymprint.ai..")
        .should()
        .dependOnClassesThat()
        .resideInAPackage("app.gymprint.rival..")
        .because("der Agent hat keinen Zugriff auf den Kontrahenten-Modus (docs/02 §3.1)")
        .allowEmptyShould(true);

    /**
     * Gesundheitsangaben (Körperdaten, Einschränkungen, Geburtsjahr und Größe im Profil) liest nur das Modul profile
     * (#105, docs/02 §3.2, NFA-10): keine Entität mit solchen Feldern und kein Repository des Moduls außerhalb davon.
     */
    static final ArchRule HEALTH_DATA_STAYS_IN_PROFILE = noClasses()
        .that()
        .resideOutsideOfPackage("app.gymprint.profile..")
        .should()
        .dependOnClassesThat()
        .haveFullyQualifiedName("app.gymprint.profile.domain.BodyMeasurement")
        .orShould()
        .dependOnClassesThat()
        .haveFullyQualifiedName("app.gymprint.profile.domain.Limitation")
        .orShould()
        .dependOnClassesThat()
        .haveFullyQualifiedName("app.gymprint.profile.domain.FitnessProfile")
        .orShould()
        .dependOnClassesThat()
        .resideInAPackage("app.gymprint.profile.repository..")
        .because("Gesundheitsangaben liest nur der Profil-Service, der die Einwilligung prüft (docs/02 §3.2)")
        .allowEmptyShould(true);

    /** Keine Admin-API liest das Fitnessprofil (#105, docs/02 §3.2): weder Klassen der Administration noch Admin-Endpunkte. */
    static final ArchRule NO_ADMIN_READS_PROFILE = noClasses()
        .that()
        .resideInAPackage("app.gymprint.admin..")
        .or()
        .haveSimpleNameContaining("Admin")
        .should()
        .dependOnClassesThat()
        .resideInAPackage("app.gymprint.profile..")
        .because("Gesundheitsangaben und Profil sieht nur die Person selbst (docs/02 §3.2)")
        .allowEmptyShould(true);

    static final ArchRule AI_CHANGES_DATA_ONLY_THROUGH_SERVICES = noClasses()
        .that()
        .resideInAPackage("app.gymprint.ai..")
        .should()
        .dependOnClassesThat(resideInAPackage("app.gymprint.(*).repository..").and(not(resideInAPackage("app.gymprint.ai.."))))
        .because("das Modul ai verändert Fachdaten anderer Module nur über deren Dienste (eigene Repositories sind erlaubt)")
        .allowEmptyShould(true);

    static final ArchRule AI_TOOLS_USE_ONLY_SERVICES = noClasses()
        .that()
        .resideInAPackage("app.gymprint.ai.tool..")
        .should()
        .dependOnClassesThat(
            resideInAPackage("app.gymprint..repository..").or(resideInAPackage("app.gymprint..web..").and(not(resideInAPackage("app.gymprint.web.rest.errors.."))))
        )
        .because("Werkzeuge des Agenten rufen nur Dienste auf, die Eigentum und Prüfungen durchsetzen (#99, docs/02 §3.7.8)")
        .allowEmptyShould(true);

    static final ArchRule RIVAL_READS_WORKOUTS_ONLY_THROUGH_EVENTS = noClasses()
        .that()
        .resideInAPackage("app.gymprint.rival..")
        .should()
        .dependOnClassesThat()
        .resideInAnyPackage("app.gymprint.workout.domain..", "app.gymprint.workout.repository..", "app.gymprint.workout.service..", "app.gymprint.workout.web..")
        .because("rival liest Trainingsdaten nur über Domain-Events aus app.gymprint.workout.event (docs/02 §3.1)")
        .allowEmptyShould(true);

    /**
     * Andere Module sehen vom Kontrahenten-Modus nur Domänenereignisse und die öffentliche Service-Schnittstelle (#115,
     * docs/02 §3.8a): keine Entität, kein Repository, kein Controller des Moduls außerhalb davon.
     */
    static final ArchRule RIVAL_INTERNALS_STAY_IN_RIVAL = noClasses()
        .that()
        .resideOutsideOfPackage("app.gymprint.rival..")
        .should()
        .dependOnClassesThat()
        .resideInAnyPackage("app.gymprint.rival.domain..", "app.gymprint.rival.repository..", "app.gymprint.rival.web..")
        .because("fremde Module greifen auf den Kontrahenten-Modus nur über Dienste und Ereignisse zu (docs/02 §3.8a)")
        .allowEmptyShould(true);

    private static final Pattern MODULE_OF = Pattern.compile("^app\\.gymprint\\.([a-z]+)\\..*");

    private static final ArchCondition<JavaClass> USE_ONLY_OWN_REPOSITORIES = new ArchCondition<>("nur Repositories des eigenen Moduls verwenden") {
        @Override
        public void check(JavaClass origin, ConditionEvents events) {
            Matcher own = MODULE_OF.matcher(origin.getPackageName() + ".");
            if (!own.matches()) {
                return;
            }
            origin
                .getDirectDependenciesFromSelf()
                .forEach(dependency -> {
                    String target = dependency.getTargetClass().getPackageName();
                    Matcher other = MODULE_OF.matcher(target + ".");
                    if (other.matches() && !other.group(1).equals(own.group(1)) && target.startsWith("app.gymprint." + other.group(1) + ".repository")) {
                        events.add(SimpleConditionEvent.violated(dependency, dependency.getDescription()));
                    }
                });
        }
    };

    /**
     * Kein Modul liest oder schreibt über Repositories eines anderen Moduls (#31, #64); es nutzt dessen Dienste oder hört
     * auf Domänenereignisse. Das technische Paket {@code app.gymprint.repository} ist kein Modul.
     */
    static final ArchRule MODULES_USE_ONLY_OWN_REPOSITORIES = classes()
        .that()
        .resideInAPackage("app.gymprint..")
        .should(USE_ONLY_OWN_REPOSITORIES)
        .because("Module greifen nur über Dienste oder Domänenereignisse auf fremde Daten zu (docs/02 §3.1)")
        .allowEmptyShould(true);

    static final ArchRule NO_CYCLES_BETWEEN_MODULES = slices()
        .matching("app.gymprint.(*)..")
        .namingSlices("Modul $1")
        .should()
        .beFreeOfCycles()
        .allowEmptyShould(true);

    static final ArchRule REPOSITORIES_ARE_OWNER_BOUND = noClasses()
        .that()
        .resideInAPackage("..repository..")
        .should()
        .beAssignableTo(CrudRepository.class)
        .orShould()
        .beAssignableTo(ListCrudRepository.class)
        .orShould()
        .beAssignableTo(PagingAndSortingRepository.class)
        .because("Repositories bieten nur eigentümergebundene Methoden, kein findAll/findById (ADR 0005)")
        .allowEmptyShould(true);

    /** Felder, die eine Person bezeichnen; in Gym-DTOs verboten (E-19, E-59, #88). */
    private static final Pattern PERSON_FIELD = Pattern.compile("(?i).*(changedBy|createdBy|reportedBy|confirmedBy|addedBy|undoneBy|ownerId|userId|profileId|personId|subjectId|reporterId|memberId)$");

    /**
     * Wer ein Gym, ein Gerät oder einen Eintrag im Verlauf geändert hat, sieht niemand (E-19, auch nicht im
     * Kontrahenten-Modus, E-59): Kein DTO des Moduls {@code gym} trägt ein Feld mit einer Personen-ID.
     */
    static final ArchRule GYM_DTOS_HAVE_NO_PERSON = classes()
        .that()
        .resideInAPackage("app.gymprint.gym..")
        .and()
        .haveSimpleNameEndingWith("Dto")
        .should(
            new ArchCondition<JavaClass>("have no field naming a person") {
                @Override
                public void check(JavaClass item, ConditionEvents events) {
                    item
                        .getFields()
                        .stream()
                        .filter(field -> !field.getModifiers().contains(JavaModifier.STATIC))
                        .filter(field -> PERSON_FIELD.matcher(field.getName()).matches())
                        .forEach(field -> events.add(SimpleConditionEvent.violated(item, item.getName() + "." + field.getName() + " bezeichnet eine Person")));
                }
            }
        )
        .because("im Verlauf und an Gym-Daten steht nur „von einem Mitglied“ (FA-GYM-14, E-19, E-59)");

    static final ArchRule ENTITIES_EXTEND_ABSTRACT_ENTITY = classes()
        .that()
        .areAnnotatedWith(Entity.class)
        .should()
        .beAssignableTo(AbstractEntity.class)
        .because("UUID, Version und Zeitstempel kommen aus der Domänenbasis (ADR 0005)")
        .allowEmptyShould(true);

    static final ArchRule ENTITIES_LIVE_IN_DOMAIN = classes()
        .that()
        .areAnnotatedWith(Entity.class)
        .should()
        .resideInAPackage("..domain..")
        .allowEmptyShould(true);

    /**
     * HTTP-Clients nur über {@code app.gymprint.net.OutboundHttp} (#123, ADR 0096): Der JDK-Client ginge sonst ohne den
     * ausgehenden Proxy und scheiterte in der Produktion; {@code RestClient.create()} und {@code new RestTemplate()}
     * wählten den Client selbst.
     */
    static final ArchRule OUTBOUND_HTTP_ONLY_THROUGH_OUTBOUND_HTTP = noClasses()
        .that()
        .resideOutsideOfPackage("app.gymprint.net")
        .should()
        .callMethod(HttpClient.class, "newBuilder")
        .orShould()
        .callMethod(HttpClient.class, "newHttpClient")
        .orShould()
        .callConstructor(JdkClientHttpRequestFactory.class)
        .orShould()
        .callMethod(RestClient.class, "create")
        .orShould()
        .callConstructor(RestTemplate.class)
        .because("ausgehende Verbindungen gehen nur über den Proxy mit Freigabeliste (docs/03 B4)")
        .allowEmptyShould(true);

    static final ArchRule NO_FIELD_INJECTION = noClasses()
        .should()
        .dependOnClassesThat()
        .haveFullyQualifiedName("org.springframework.beans.factory.annotation.Autowired")
        .because("Abhängigkeiten über den Konstruktor")
        .allowEmptyShould(true);

    // --- Eigentümerprinzip (#43, docs/02 §3.2) ---

    /**
     * Methoden ohne Eigentümer, die trotzdem gebunden sind: Speichern einer Entität, die schon eine ownerId trägt, und
     * {@code existsById} für den Import (liefert keine Daten, siehe {@link OwnedRepository}).
     */
    private static final Set<String> SAVE_METHODS = Set.of("save", "saveAndFlush", "saveAll", "saveAllAndFlush", "flush", "existsById");

    /** {@code …OwnerIdOrName…} höbe die Einschränkung auf; {@code OrderBy} ist erlaubt. */
    private static final Pattern OR_CLAUSE = Pattern.compile("Or[A-Z]");

    /** Abgeleitete Abfrage: Präfix und Subjekt bis zum ersten {@code By}, danach die Bedingungen. */
    private static final Pattern DERIVED_QUERY = Pattern.compile("^(?:find|read|get|query|search|stream|count|exists|delete|remove)[A-Za-z0-9]*?By(.*)$");

    /**
     * Gebunden ist ein abgeleiteter Name nur, wenn eine mit {@code And} verknüpfte Bedingung genau Gleichheit auf
     * {@code OwnerId} verlangt. {@code OwnerIdNot}, {@code OwnerIdIn}, {@code OwnerIdIsNotNull} oder ein
     * {@code OwnerId} nur hinter {@code OrderBy} gäben fremde Daten preis.
     */
    static boolean isOwnerBoundDerivedQuery(String name) {
        Matcher matcher = DERIVED_QUERY.matcher(name);
        if (!matcher.matches()) {
            return false;
        }
        String criteria = matcher.group(1);
        int orderBy = criteria.indexOf("OrderBy");
        if (orderBy >= 0) {
            criteria = criteria.substring(0, orderBy);
        }
        if (OR_CLAUSE.matcher(criteria).find()) {
            return false;
        }
        return Arrays.stream(criteria.split("And(?=[A-Z])")).anyMatch(part -> part.equals("OwnerId") || part.equals("OwnerIdIs") || part.equals("OwnerIdEquals"));
    }

    private static final DescribedPredicate<JavaClass> MANAGE_OWNED_ENTITIES = new DescribedPredicate<>("verwalten Entitäten mit Eigentümer") {
        @Override
        public boolean test(JavaClass repository) {
            return repository.getInterfaces().stream().anyMatch(ArchitectureRules::isRepositoryOfOwnedEntity);
        }
    };

    private static boolean isRepositoryOfOwnedEntity(JavaType type) {
        if (!(type instanceof JavaParameterizedType parameterized) || !parameterized.toErasure().isAssignableTo(Repository.class)) {
            return false;
        }
        var arguments = parameterized.getActualTypeArguments();
        return !arguments.isEmpty() && arguments.getFirst().toErasure().isAssignableTo(OwnedEntity.class);
    }

    static final ArchRule OWNED_ENTITY_REPOSITORIES_EXTEND_OWNED_REPOSITORY = classes()
        .that()
        .resideInAPackage("..repository..")
        .and()
        .areInterfaces()
        .and(MANAGE_OWNED_ENTITIES)
        .should()
        .beAssignableTo(OwnedRepository.class)
        .because("Repositories von Entitäten mit Eigentümer bieten nur eigentümergebundene Methoden (docs/02 §3.2)")
        .allowEmptyShould(true);

    private static final ArchCondition<JavaMethod> BE_OWNER_BOUND = new ArchCondition<>("auf den Eigentümer eingeschränkt sein") {
        @Override
        public void check(JavaMethod method, ConditionEvents events) {
            boolean bound;
            if (!method.getModifiers().contains(JavaModifier.ABSTRACT) || SAVE_METHODS.contains(method.getName())) {
                // default-Methoden rufen nur die übrigen, selbst geprüften Methoden auf
                bound = true;
            } else if (method.isAnnotatedWith(Query.class)) {
                bound = method
                    .getParameters()
                    .stream()
                    .anyMatch(parameter -> parameter.tryGetAnnotationOfType(Param.class).map(param -> "ownerId".equals(param.value())).orElse(false));
            } else {
                bound = isOwnerBoundDerivedQuery(method.getName());
            }
            if (!bound) {
                events.add(
                    SimpleConditionEvent.violated(method, method.getFullName() + " ist nicht auf den Eigentümer eingeschränkt (…ByOwnerId… oder @Param(\"ownerId\"))")
                );
            }
        }
    };

    static final ArchRule OWNED_REPOSITORY_METHODS_ARE_OWNER_BOUND = methods()
        .that()
        .areDeclaredInClassesThat()
        .areAssignableTo(OwnedRepository.class)
        .should(BE_OWNER_BOUND)
        .because("ein freies findById oder findAll gäbe fremde Daten preis (docs/02 §3.2)")
        .allowEmptyShould(true);

    private static final ArchCondition<JavaClass> DECLARE_OWNER_ID = new ArchCondition<>("ein eigenes Feld ownerId deklarieren") {
        @Override
        public void check(JavaClass entity, ConditionEvents events) {
            entity
                .getFields()
                .stream()
                .filter(field -> field.getName().equals("ownerId"))
                .forEach(field -> events.add(SimpleConditionEvent.satisfied(field, entity.getName() + " deklariert ownerId selbst statt OwnedEntity zu erben")));
        }
    };

    static final ArchRule OWNED_ENTITIES_EXTEND_OWNED_ENTITY = noClasses()
        .that()
        .areAnnotatedWith(Entity.class)
        .and()
        .areNotAssignableTo(OptionallyOwned.class)
        .should(DECLARE_OWNER_ID)
        .because("der Eigentümer kommt einheitlich aus OwnedEntity (#43); nur OptionallyOwned (#56) führt ihn selbst und nullbar")
        .allowEmptyShould(true);
}
