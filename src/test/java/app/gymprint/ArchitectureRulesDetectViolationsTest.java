package app.gymprint;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.ai.archfixture.AiUsesForeignRepository;
import app.gymprint.ai.archfixture.AiUsesOwnRepository;
import app.gymprint.ai.archfixture.AiUsesRival;
import app.gymprint.ai.repository.AiOwnRepositoryFixture;
import app.gymprint.example.repository.ExampleNoteRepository;
import app.gymprint.rival.archfixture.RivalFixture;
import archfixture.domain.BadEntity;
import archfixture.repository.BadRepository;
import archfixture.web.BadController;
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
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
    void aiUsingForeignRepositoryIsDetectedButOwnRepositoryIsAllowed() {
        JavaClasses foreign = new ClassFileImporter().importClasses(AiUsesForeignRepository.class, ExampleNoteRepository.class);
        assertThat(ArchitectureRules.AI_CHANGES_DATA_ONLY_THROUGH_SERVICES.evaluate(foreign).hasViolation()).isTrue();
        JavaClasses own = new ClassFileImporter().importClasses(AiUsesOwnRepository.class, AiOwnRepositoryFixture.class);
        assertThat(ArchitectureRules.AI_CHANGES_DATA_ONLY_THROUGH_SERVICES.evaluate(own).hasViolation()).isFalse();
    }

    @Test
    void aiUsingRivalIsDetected() {
        JavaClasses classes = new ClassFileImporter().importClasses(AiUsesRival.class, RivalFixture.class);
        assertThat(ArchitectureRules.AI_DOES_NOT_ACCESS_RIVAL.evaluate(classes).hasViolation()).isTrue();
    }
}
