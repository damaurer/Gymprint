package app.gymprint.example;

import static app.gymprint.example.ExampleNoteBuilder.aNote;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.example.domain.ExampleNote;
import app.gymprint.example.repository.ExampleNoteRepository;
import app.gymprint.example.service.ExampleNoteDto;
import app.gymprint.example.service.ExampleNoteService;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestIds;
import jakarta.persistence.EntityManager;
import java.util.Set;
import java.util.UUID;
import org.hibernate.Hibernate;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.orm.ObjectOptimisticLockingFailureException;
import org.springframework.test.web.servlet.MockMvc;

/** Akzeptanzkriterien aus #30 am Beispielmodul: ein INSERT, Auditing, Version, Konflikt, Eigentümerprinzip. */
class ExampleNoteIT extends AbstractRepositoryIT {

    @Autowired
    private ExampleNoteRepository notes;

    @Autowired
    private ExampleNoteService service;

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private EntityManager entityManager;

    @Test
    void clientIdIsSavedWithExactlyOneInsert() {
        UUID clientId = TestIds.id();
        statistics().clear();

        tx.executeWithoutResult(status -> notes.save(aNote().withId(clientId).build()));

        assertThat(statistics().getPrepareStatementCount()).as("SQL-Anweisungen insgesamt").isEqualTo(1);
        assertThat(statistics().getEntityInsertCount()).isEqualTo(1);
        assertThat(statistics().getEntityLoadCount()).as("kein SELECT vor dem INSERT").isZero();
    }

    @Test
    void auditingAndVersionAreMaintained() throws InterruptedException {
        UUID owner = TestIds.owner();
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
        UUID owner = TestIds.owner();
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
        UUID owner = TestIds.owner();
        UUID id = service.create(owner, null, "Meine Notiz").id();

        assertThat(service.find(TestIds.owner(), id)).isEmpty();
        mockMvc
            .perform(get("/api/example-notes/{id}", id).with(oidcLogin().idToken(token -> token.subject(owner.toString()))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.text").value("Meine Notiz"))
            .andExpect(jsonPath("$.ownerId").doesNotExist());
        mockMvc
            .perform(get("/api/example-notes/{id}", id).with(oidcLogin().idToken(token -> token.subject(TestIds.owner().toString()))))
            .andExpect(status().isNotFound());
    }

    @Test
    void equalsAndHashCodeDoNotLoadProxies() {
        UUID owner = TestIds.owner();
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
