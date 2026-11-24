package app.gymprint;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

/** Grundregeln der Paketstruktur (ADR 0001); der Ausbau folgt in #31. */
@AnalyzeClasses(packagesOf = GymprintApplication.class, importOptions = ImportOption.DoNotIncludeTests.class)
class ArchitectureTest {

    @ArchTest
    static final ArchRule controllersDoNotUseRepositories = noClasses()
        .that()
        .resideInAPackage("..web..")
        .should()
        .dependOnClassesThat()
        .resideInAPackage("..repository..")
        .allowEmptyShould(true);

    @ArchTest
    static final ArchRule aiDoesNotAccessRival = noClasses()
        .that()
        .resideInAPackage("app.gymprint.ai..")
        .should()
        .dependOnClassesThat()
        .resideInAPackage("app.gymprint.rival..")
        .allowEmptyShould(true);

    @ArchTest
    static final ArchRule rivalDoesNotUseWorkoutRepositories = noClasses()
        .that()
        .resideInAPackage("app.gymprint.rival..")
        .should()
        .dependOnClassesThat()
        .resideInAPackage("app.gymprint.workout.repository..")
        .allowEmptyShould(true);
}
