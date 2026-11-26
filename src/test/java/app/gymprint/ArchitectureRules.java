package app.gymprint;

import static com.tngtech.archunit.base.DescribedPredicate.not;
import static com.tngtech.archunit.core.domain.JavaClass.Predicates.resideInAPackage;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

import app.gymprint.domain.AbstractEntity;
import com.tngtech.archunit.lang.ArchRule;
import jakarta.persistence.Entity;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.ListCrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

/** Architekturregeln aus ADR 0001, ADR 0005 und docs/02 §3.1; geprüft in {@link ArchitectureTest}. */
final class ArchitectureRules {

    /** Fachmodule aus docs/02 §3.1. */
    static final String[] MODULES = {
        "admin",
        "ai",
        "catalog",
        "gym",
        "importexport",
        "notification",
        "profile",
        "program",
        "rival",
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

    static final ArchRule AI_CHANGES_DATA_ONLY_THROUGH_SERVICES = noClasses()
        .that()
        .resideInAPackage("app.gymprint.ai..")
        .should()
        .dependOnClassesThat(resideInAPackage("app.gymprint.(*).repository..").and(not(resideInAPackage("app.gymprint.ai.."))))
        .because("das Modul ai verändert Fachdaten anderer Module nur über deren Dienste (eigene Repositories sind erlaubt)")
        .allowEmptyShould(true);

    static final ArchRule RIVAL_READS_WORKOUTS_ONLY_THROUGH_EVENTS = noClasses()
        .that()
        .resideInAPackage("app.gymprint.rival..")
        .should()
        .dependOnClassesThat()
        .resideInAnyPackage("app.gymprint.workout.domain..", "app.gymprint.workout.repository..", "app.gymprint.workout.service..", "app.gymprint.workout.web..")
        .because("rival liest Trainingsdaten nur über Domain-Events aus app.gymprint.workout.event (docs/02 §3.1)")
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

    static final ArchRule NO_FIELD_INJECTION = noClasses()
        .should()
        .dependOnClassesThat()
        .haveFullyQualifiedName("org.springframework.beans.factory.annotation.Autowired")
        .because("Abhängigkeiten über den Konstruktor")
        .allowEmptyShould(true);
}
