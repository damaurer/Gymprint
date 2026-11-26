package app.gymprint.example;

import static app.gymprint.example.ExampleNoteBuilder.aNote;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.example.domain.ExampleNote;
import app.gymprint.example.repository.ExampleNoteRepository;
import app.gymprint.example.service.ExampleNoteDto;
import app.gymprint.example.service.ExampleNoteService;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestIds;
import app.gymprint.test.TestUser;
import app.gymprint.web.rest.errors.NotFoundException;
import jakarta.persistence.EntityManager;
import java.util.Set;
import java.util.UUID;
import org.hibernate.Hibernate;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.orm.ObjectOptimisticLockingFailureException;

/** Akzeptanzkriterien aus #30 und #43 am Beispielmodul: ein INSERT, Auditing, Version, Konflikt, Eigentümerprinzip. */
class ExampleNoteIT extends AbstractRepositoryIT {

    @Autowired
    private ExampleNoteRepository notes;

    @Autowired
    private ExampleNoteService service;

    @Autowired
    private EntityManager entityManager;

    @Test
    void clientIdIsSavedWithExactlyOneInsert() {
        UUID clientId = TestIds.id();
        UUID owner = newOwner();
        statistics().clear();

        tx.executeWithoutResult(status -> notes.save(aNote().withId(clientId).ownedBy(owner).build()));

        assertThat(statistics().getPrepareStatementCount()).as("SQL-Anweisungen insgesamt").isEqualTo(1);
        assertThat(statistics().getEntityInsertCount()).isEqualTo(1);
        assertThat(statistics().getEntityLoadCount()).as("kein SELECT vor dem INSERT").isZero();
    }

    @Test
    void auditingAndVersionAreMaintained() throws InterruptedException {
        UUID owner = newOwner();
        ExampleNoteDto created = service.create(owner, null, "Bankdrücken");
        assertThat(created.version()).isZero();
        assertThat(created.createdAt()).isNotNull().isEqualTo(created.updatedAt());

        Thread.sleep(5);
        ExampleNoteDto changed = service.changeText(owner, created.id(), created.version(), "Bankdrücken 3 × 8").orElseThrow();

        assertThat(changed.version()).isEqualTo(1);
        assertThat(changed.createdAt()).isEqualTo(created.createdAt());
        assertThat(changed.updatedAt()).isAfter(created.updatedAt());
    }

    @Test
    void staleVersionFailsWithConflict() {
        UUID owner = newOwner();
        UUID id = tx.execute(status -> notes.save(aNote().ownedBy(owner).build()).getId());
        // Zwei Geräte haben denselben Stand geladen
        ExampleNote first = tx.execute(status -> notes.findByIdAndOwnerId(id, owner).orElseThrow());
        ExampleNote second = tx.execute(status -> notes.findByIdAndOwnerId(id, owner).orElseThrow());

        first.changeText("Gerät 1");
        tx.executeWithoutResult(status -> notes.save(first));

        second.changeText("Gerät 2");
        assertThatThrownBy(() -> tx.executeWithoutResult(status -> notes.save(second))).isInstanceOf(
            ObjectOptimisticLockingFailureException.class
        );
        assertThatThrownBy(() -> service.changeText(owner, id, 0, "veraltet")).isInstanceOf(ObjectOptimisticLockingFailureException.class);
        assertThat(service.find(owner, id)).get().extracting(ExampleNoteDto::text).isEqualTo("Gerät 1");
    }

    @Test
    void foreignIdIsNotFound() throws Exception {
        TestUser sportler1 = newUser();
        UUID id = service.create(sportler1.ownerId(), null, "Meine Notiz").id();

        assertThat(service.find(newOwner(), id)).isEmpty();
        mockMvc
            .perform(get("/api/example-notes/{id}", id).with(sportler1.login()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.text").value("Meine Notiz"))
            .andExpect(jsonPath("$.ownerId").doesNotExist());
        // Eine Zeile je Ressource (Definition of Done in #2): lesen und ändern ergeben für die zweite Person 404
        expectNotFoundForOtherUser(get("/api/example-notes/{id}", id));
        expectNotFoundForOtherUser(put("/api/example-notes/{id}", id).contentType(MediaType.APPLICATION_JSON).content("{\"version\": 0, \"text\": \"fremd\"}"));
        assertThat(service.find(sportler1.ownerId(), id)).get().extracting(ExampleNoteDto::text).isEqualTo("Meine Notiz");
    }

    @Test
    void ownerComesFromTheSignInNotFromTheRequest() throws Exception {
        TestUser sportler1 = newUser();
        TestUser sportler2 = newUser();
        // Ein eingeschmuggelter Eigentümer im Inhalt wird ignoriert
        String body = "{\"text\": \"Notiz\", \"ownerId\": \"" + sportler2.ownerId() + "\"}";
        String id = com.jayway.jsonpath.JsonPath.read(
            mockMvc
                .perform(post("/api/example-notes").with(sportler1.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isCreated())
                .andReturn()
                .getResponse()
                .getContentAsString(),
            "$.id"
        );
        assertThat(notes.findByIdAndOwnerId(UUID.fromString(id), sportler1.ownerId())).isPresent();
        assertThat(notes.findByIdAndOwnerId(UUID.fromString(id), sportler2.ownerId())).isEmpty();
    }

    @Test
    void requireOwnedThrowsNotFoundForForeignIds() {
        UUID owner = newOwner();
        UUID id = service.create(owner, null, "Notiz").id();
        assertThat(notes.requireOwned(id, owner).getText()).isEqualTo("Notiz");
        assertThatThrownBy(() -> notes.requireOwned(id, newOwner())).isInstanceOf(NotFoundException.class);
    }

    @Test
    void equalsAndHashCodeDoNotLoadProxies() {
        UUID owner = newOwner();
        UUID id = tx.execute(status -> notes.save(aNote().ownedBy(owner).build()).getId());
        ExampleNote loaded = tx.execute(status -> notes.findByIdAndOwnerId(id, owner).orElseThrow());
        // Nach dem Commit ist der Proxy abgehängt und nicht geladen; Laden würde jetzt scheitern
        ExampleNote reference = tx.execute(status -> entityManager.getReference(ExampleNote.class, id));
        assertThat(Hibernate.isInitialized(reference)).isFalse();

        assertThat(reference).isEqualTo(loaded);
        assertThat(loaded).isEqualTo(reference);
        assertThat(Set.of(loaded)).contains(reference);
        assertThat(reference).isNotEqualTo(aNote().ownedBy(owner).build());
        assertThat(Hibernate.isInitialized(reference)).isFalse();
    }
}
