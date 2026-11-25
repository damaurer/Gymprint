package app.gymprint.account;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataDocument;
import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.account.domain.UserProfile;
import app.gymprint.account.repository.UserProfileRepository;
import app.gymprint.domain.OwnedEntity;
import app.gymprint.example.service.ExampleNoteService;
import app.gymprint.test.AbstractRepositoryIT;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.metamodel.EntityType;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

/** Datenvertrag der Module (#43): vollständige Abdeckung, Reihenfolge, Zählung, Export, Import und Löschung. */
class UserDataRegistryIT extends AbstractRepositoryIT {

    @Autowired
    private UserDataRegistry registry;

    @Autowired
    private EntityManagerFactory entityManagerFactory;

    @Autowired
    private ExampleNoteService notes;

    @Autowired
    private UserProfileRepository profiles;

    @Test
    void everyEntityWithOwnerIsCoveredByAContributor() {
        Set<Class<?>> owned = entityManagerFactory
            .getMetamodel()
            .getEntities()
            .stream()
            .map(EntityType::getJavaType)
            .filter(type -> OwnedEntity.class.isAssignableFrom(type) || type == UserProfile.class)
            .collect(Collectors.toSet());
        Set<Class<?>> covered = registry.contributors().stream().flatMap(contributor -> contributor.entities().stream()).collect(Collectors.toSet());

        assertThat(owned).as("Entitäten mit Eigentümer").isNotEmpty();
        assertThat(covered).as("ohne UserDataContributor").containsAll(owned);
    }

    @Test
    void contributorsRunInFixedOrderWithProfileFirst() {
        List<String> sections = registry.contributors().stream().map(UserDataContributor::section).toList();
        assertThat(sections).first().isEqualTo("profile");
        assertThat(sections).contains("example");
    }

    @Test
    void countsExportsAndDeletesAllDataOfOnePerson() {
        UUID owner = newOwner();
        UUID other = newOwner();
        notes.create(owner, null, "Kniebeugen");
        notes.create(owner, null, "Kreuzheben");
        notes.create(other, null, "Fremd");

        assertThat(registry.count(owner)).containsEntry("profile", 1L).containsEntry("consent", 1L).containsEntry("example", 2L);

        UserDataDocument export = registry.export(owner);
        assertThat(export.records("profile", "profile")).singleElement().satisfies(node -> {
            assertThat(node.get("id").asString()).isEqualTo(owner.toString());
            assertThat(node.has("keycloakSubject")).isFalse();
        });
        assertThat(export.records("consent", "privacyNotice")).singleElement().satisfies(node -> assertThat(node.get("accepted").asBoolean()).isTrue());
        assertThat(export.records("example", "note")).extracting(node -> node.get("text").asString()).containsExactly("Kniebeugen", "Kreuzheben");

        // Abhängige Daten zuerst, das Profil zuletzt; sonst scheiterte der Fremdschlüssel owner_id
        registry.deleteAll(owner);
        assertThat(registry.count(owner)).containsEntry("profile", 0L).containsEntry("consent", 0L).containsEntry("example", 0L);
        assertThat(profiles.findById(owner)).isEmpty();
        assertThat(registry.count(other)).containsEntry("profile", 1L).containsEntry("example", 1L);
    }

    @Test
    void importPreviewWritesNothingAndRepeatedImportCreatesNoDuplicates() {
        UUID source = newOwner();
        notes.create(source, null, "Bankdrücken");
        UserDataDocument export = registry.export(source);
        UUID target = newOwner();

        Map<String, ImportResult> preview = bySection(registry.importData(target, export, ImportMode.PREVIEW));
        // Die ID gehört source: Sie wird nicht übernommen, die Notiz bekommt beim Import eine neue
        assertThat(preview.get("example")).isEqualTo(new ImportResult("example", 1, 0, 0));
        assertThat(registry.count(target)).containsEntry("example", 0L);

        registry.importData(target, export, ImportMode.APPLY);
        assertThat(registry.count(target)).containsEntry("example", 1L);
        assertThat(registry.count(source)).containsEntry("example", 1L);

        UserDataDocument targetExport = registry.export(target);
        assertThat(targetExport.records("example", "note")).extracting(node -> node.get("text").asString()).containsExactly("Bankdrücken");
        Map<String, ImportResult> again = bySection(registry.importData(target, targetExport, ImportMode.APPLY));
        assertThat(again.get("example")).isEqualTo(new ImportResult("example", 0, 1, 0));
        assertThat(again.get("profile").existing()).isEqualTo(1);
        assertThat(registry.count(target)).containsEntry("example", 1L);
    }

    private static Map<String, ImportResult> bySection(List<ImportResult> results) {
        return results.stream().collect(Collectors.toMap(ImportResult::section, result -> result));
    }
}
