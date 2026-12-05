package app.gymprint;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.ai.archfixture.AiAdminReadsProfile;
import app.gymprint.ai.archfixture.AiReadsHealthData;
import app.gymprint.ai.archfixture.AiUsesForeignRepository;
import app.gymprint.ai.archfixture.AiUsesOwnRepository;
import app.gymprint.ai.archfixture.AiUsesRival;
import app.gymprint.ai.repository.AiOwnRepositoryFixture;
import app.gymprint.ai.tool.archfixture.ToolUsesRepository;
import app.gymprint.example.repository.ExampleNoteRepository;
import app.gymprint.notification.archfixture.NotificationUsesRivalPolicy;
import app.gymprint.notification.archfixture.NotificationUsesRivalProfile;
import app.gymprint.rival.archfixture.RivalFixture;
import archfixture.domain.BadEntity;
import archfixture.net.DirectHttpClient;
import archfixture.domain.OwnFieldEntity;
import archfixture.domain.OwnedFixtureEntity;
import archfixture.repository.BadRepository;
import archfixture.repository.GoodOwnedRepository;
import archfixture.repository.LeakyRepository;
import archfixture.repository.PlainOwnedRepository;
import archfixture.web.BadController;
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.lang.EvaluationResult;
import org.junit.jupiter.api.Test;

/** Gegenprobe: Die Regeln melden absichtliche Verstöße aus {@code archfixture} (außerhalb von app.gymprint, damit Spring sie nicht findet). */
class ArchitectureRulesDetectViolationsTest {

    private final JavaClasses fixture = new ClassFileImporter().importClasses(BadController.class, BadRepository.class, BadEntity.class);

    @Test
    void controllerUsingRepositoryIsDetected() {
        assertThat(ArchitectureRules.CONTROLLERS_DO_NOT_USE_REPOSITORIES.evaluate(fixture).hasViolation()).isTrue();
    }

    @Test
    void genericCrudRepositoryIsDetected() {
        assertThat(ArchitectureRules.REPOSITORIES_ARE_OWNER_BOUND.evaluate(fixture).hasViolation()).isTrue();
    }

    @Test
    void entityWithoutBaseClassIsDetected() {
        assertThat(ArchitectureRules.ENTITIES_EXTEND_ABSTRACT_ENTITY.evaluate(fixture).hasViolation()).isTrue();
    }

    @Test
    void repositoryOfOwnedEntityWithoutOwnedRepositoryIsDetected() {
        JavaClasses classes = new ClassFileImporter().importClasses(PlainOwnedRepository.class, GoodOwnedRepository.class, OwnedFixtureEntity.class);
        EvaluationResult result = ArchitectureRules.OWNED_ENTITY_REPOSITORIES_EXTEND_OWNED_REPOSITORY.evaluate(classes);
        assertThat(result.getFailureReport().getDetails()).singleElement().asString().contains(PlainOwnedRepository.class.getName());
    }

    @Test
    void repositoryMethodWithoutOwnerIsDetected() {
        JavaClasses classes = new ClassFileImporter().importClasses(LeakyRepository.class, GoodOwnedRepository.class, OwnedFixtureEntity.class);
        EvaluationResult result = ArchitectureRules.OWNED_REPOSITORY_METHODS_ARE_OWNER_BOUND.evaluate(classes);
        // findById, …OwnerIdOrName, …OwnerIdNot, OwnerId nur in OrderBy und @Query ohne ownerId; GoodOwnedRepository ist erlaubt
        assertThat(result.getFailureReport().getDetails())
            .hasSize(5)
            .anySatisfy(detail -> assertThat(detail).contains("findAllByOwnerIdNot("))
            .anySatisfy(detail -> assertThat(detail).contains("findTop10ByOrderByOwnerIdAsc("))
            .anySatisfy(detail -> assertThat(detail).contains("LeakyRepository.findById("))
            .anySatisfy(detail -> assertThat(detail).contains("findAllByOwnerIdOrName("))
            .anySatisfy(detail -> assertThat(detail).contains("byName("))
            .noneSatisfy(detail -> assertThat(detail).contains("GoodOwnedRepository"));
    }

    @Test
    void derivedQueryNamesAreOwnerBoundOnlyWithEqualityOnOwnerId() {
        assertThat(ArchitectureRules.isOwnerBoundDerivedQuery("findByIdAndOwnerId")).isTrue();
        assertThat(ArchitectureRules.isOwnerBoundDerivedQuery("findFirstByOwnerIdOrderByNoticeVersionDescDecidedAtDesc")).isTrue();
        assertThat(ArchitectureRules.isOwnerBoundDerivedQuery("deleteAllByOwnerIdAndVisibility")).isTrue();
        assertThat(ArchitectureRules.isOwnerBoundDerivedQuery("existsByOwnerIdIsAndName")).isTrue();
        assertThat(ArchitectureRules.isOwnerBoundDerivedQuery("countByOwnerIdNot")).isFalse();
        assertThat(ArchitectureRules.isOwnerBoundDerivedQuery("findAllByOwnerIdIn")).isFalse();
        assertThat(ArchitectureRules.isOwnerBoundDerivedQuery("findAllByOwnerIdIsNotNull")).isFalse();
        assertThat(ArchitectureRules.isOwnerBoundDerivedQuery("findAllByPreviousOwnerId")).isFalse();
        assertThat(ArchitectureRules.isOwnerBoundDerivedQuery("findAllByOrderByOwnerId")).isFalse();
        assertThat(ArchitectureRules.isOwnerBoundDerivedQuery("findAllByNameOrOwnerId")).isFalse();
    }

    @Test
    void ownOwnerIdFieldIsDetected() {
        JavaClasses classes = new ClassFileImporter().importClasses(OwnFieldEntity.class, OwnedFixtureEntity.class);
        EvaluationResult result = ArchitectureRules.OWNED_ENTITIES_EXTEND_OWNED_ENTITY.evaluate(classes);
        assertThat(result.getFailureReport().getDetails()).singleElement().asString().contains(OwnFieldEntity.class.getName());
    }

    @Test
    void aiUsingForeignRepositoryIsDetectedButOwnRepositoryIsAllowed() {
        JavaClasses foreign = new ClassFileImporter().importClasses(AiUsesForeignRepository.class, ExampleNoteRepository.class);
        assertThat(ArchitectureRules.AI_CHANGES_DATA_ONLY_THROUGH_SERVICES.evaluate(foreign).hasViolation()).isTrue();
        JavaClasses own = new ClassFileImporter().importClasses(AiUsesOwnRepository.class, AiOwnRepositoryFixture.class);
        assertThat(ArchitectureRules.AI_CHANGES_DATA_ONLY_THROUGH_SERVICES.evaluate(own).hasViolation()).isFalse();
    }

    @Test
    void toolsUsingARepositoryAreDetected() {
        JavaClasses tool = new ClassFileImporter().importClasses(ToolUsesRepository.class, AiOwnRepositoryFixture.class);
        assertThat(ArchitectureRules.AI_TOOLS_USE_ONLY_SERVICES.evaluate(tool).hasViolation()).isTrue();
        JavaClasses service = new ClassFileImporter().importClasses(AiUsesOwnRepository.class, AiOwnRepositoryFixture.class);
        assertThat(ArchitectureRules.AI_TOOLS_USE_ONLY_SERVICES.evaluate(service).hasViolation()).isFalse();
    }

    @Test
    void anyModuleUsingAForeignRepositoryIsDetected() {
        JavaClasses foreign = new ClassFileImporter().importClasses(AiUsesForeignRepository.class, ExampleNoteRepository.class);
        assertThat(ArchitectureRules.MODULES_USE_ONLY_OWN_REPOSITORIES.evaluate(foreign).hasViolation()).isTrue();
        JavaClasses own = new ClassFileImporter().importClasses(AiUsesOwnRepository.class, AiOwnRepositoryFixture.class);
        assertThat(ArchitectureRules.MODULES_USE_ONLY_OWN_REPOSITORIES.evaluate(own).hasViolation()).isFalse();
    }

    @Test
    void aiUsingRivalIsDetected() {
        JavaClasses classes = new ClassFileImporter().importClasses(AiUsesRival.class, RivalFixture.class);
        assertThat(ArchitectureRules.AI_DOES_NOT_ACCESS_RIVAL.evaluate(classes).hasViolation()).isTrue();
    }

    @Test
    void foreignModuleUsingRivalInternalsIsDetected() {
        JavaClasses classes = new ClassFileImporter().importClasses(NotificationUsesRivalProfile.class, app.gymprint.rival.domain.RivalProfile.class);
        assertThat(ArchitectureRules.RIVAL_INTERNALS_STAY_IN_RIVAL.evaluate(classes).hasViolation()).isTrue();
        JavaClasses service = new ClassFileImporter().importClasses(NotificationUsesRivalPolicy.class, app.gymprint.rival.service.RivalAccessPolicy.class);
        assertThat(ArchitectureRules.RIVAL_INTERNALS_STAY_IN_RIVAL.evaluate(service).hasViolation()).isFalse();
    }

    @Test
    void healthDataOutsideProfileIsDetected() {
        JavaClasses classes = new ClassFileImporter().importClasses(AiReadsHealthData.class, app.gymprint.profile.domain.BodyMeasurement.class);
        assertThat(ArchitectureRules.HEALTH_DATA_STAYS_IN_PROFILE.evaluate(classes).hasViolation()).isTrue();
        assertThat(ArchitectureRules.NO_ADMIN_READS_PROFILE.evaluate(new ClassFileImporter().importClasses(AiAdminReadsProfile.class)).hasViolation()).isTrue();
    }

    @Test
    void httpClientWithoutOutboundHttpIsDetected() {
        EvaluationResult result = ArchitectureRules.OUTBOUND_HTTP_ONLY_THROUGH_OUTBOUND_HTTP.evaluate(new ClassFileImporter().importClasses(DirectHttpClient.class));
        assertThat(result.getFailureReport().getDetails()).hasSize(2);
    }
}
