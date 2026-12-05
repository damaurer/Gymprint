package app.gymprint;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

/**
 * Architekturregeln über den Hauptcode (ADR 0001, 0005, 0006). Ein Verstoß bricht {@code ./mvnw verify} ab; dass die
 * Regeln Verstöße wirklich finden, zeigt {@link ArchitectureRulesDetectViolationsTest}.
 */
@AnalyzeClasses(packagesOf = GymprintApplication.class, importOptions = ImportOption.DoNotIncludeTests.class)
class ArchitectureTest {

    @ArchTest
    static final ArchRule controllersDoNotUseRepositories = ArchitectureRules.CONTROLLERS_DO_NOT_USE_REPOSITORIES;

    @ArchTest
    static final ArchRule aiDoesNotAccessRival = ArchitectureRules.AI_DOES_NOT_ACCESS_RIVAL;

    @ArchTest
    static final ArchRule healthDataStaysInProfile = ArchitectureRules.HEALTH_DATA_STAYS_IN_PROFILE;

    @ArchTest
    static final ArchRule noAdminReadsProfile = ArchitectureRules.NO_ADMIN_READS_PROFILE;

    @ArchTest
    static final ArchRule aiChangesDataOnlyThroughServices = ArchitectureRules.AI_CHANGES_DATA_ONLY_THROUGH_SERVICES;

    @ArchTest
    static final ArchRule aiToolsUseOnlyServices = ArchitectureRules.AI_TOOLS_USE_ONLY_SERVICES;

    @ArchTest
    static final ArchRule rivalReadsWorkoutsOnlyThroughEvents = ArchitectureRules.RIVAL_READS_WORKOUTS_ONLY_THROUGH_EVENTS;

    @ArchTest
    static final ArchRule rivalInternalsStayInRival = ArchitectureRules.RIVAL_INTERNALS_STAY_IN_RIVAL;

    @ArchTest
    static final ArchRule modulesUseOnlyOwnRepositories = ArchitectureRules.MODULES_USE_ONLY_OWN_REPOSITORIES;

    @ArchTest
    static final ArchRule noCyclesBetweenModules = ArchitectureRules.NO_CYCLES_BETWEEN_MODULES;

    @ArchTest
    static final ArchRule repositoriesAreOwnerBound = ArchitectureRules.REPOSITORIES_ARE_OWNER_BOUND;

    @ArchTest
    static final ArchRule entitiesExtendAbstractEntity = ArchitectureRules.ENTITIES_EXTEND_ABSTRACT_ENTITY;

    @ArchTest
    static final ArchRule entitiesLiveInDomain = ArchitectureRules.ENTITIES_LIVE_IN_DOMAIN;

    @ArchTest
    static final ArchRule noFieldInjection = ArchitectureRules.NO_FIELD_INJECTION;

    @ArchTest
    static final ArchRule ownedEntityRepositoriesExtendOwnedRepository = ArchitectureRules.OWNED_ENTITY_REPOSITORIES_EXTEND_OWNED_REPOSITORY;

    @ArchTest
    static final ArchRule ownedRepositoryMethodsAreOwnerBound = ArchitectureRules.OWNED_REPOSITORY_METHODS_ARE_OWNER_BOUND;

    @ArchTest
    static final ArchRule ownedEntitiesExtendOwnedEntity = ArchitectureRules.OWNED_ENTITIES_EXTEND_OWNED_ENTITY;

    @ArchTest
    static final ArchRule gymDtosHaveNoPerson = ArchitectureRules.GYM_DTOS_HAVE_NO_PERSON;

    @ArchTest
    static final ArchRule outboundHttpOnlyThroughOutboundHttp = ArchitectureRules.OUTBOUND_HTTP_ONLY_THROUGH_OUTBOUND_HTTP;
}
