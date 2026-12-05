package app.gymprint.domain;

import jakarta.persistence.Column;
import jakarta.persistence.EntityListeners;
import jakarta.persistence.Id;
import jakarta.persistence.MappedSuperclass;
import jakarta.persistence.PostLoad;
import jakarta.persistence.PostPersist;
import jakarta.persistence.Transient;
import jakarta.persistence.Version;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;
import org.hibernate.proxy.HibernateProxy;
import org.hibernate.proxy.LazyInitializer;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.domain.Persistable;
import org.springframework.data.jpa.domain.support.AuditingEntityListener;

/**
 * Basis aller Entitäten (ADR 0005, docs/02 §3.3).
 *
 * <ul>
 *   <li>{@code id}: UUID ohne Generator. Der Client darf sie offline erzeugen; Wiederholungen derselben Änderung sind
 *       damit idempotent. Der Server erzeugt sie mit {@link UUID#randomUUID()}, wenn keine vorgegeben ist.
 *   <li>{@link #isNew()} über ein transientes Kennzeichen: {@code save()} ruft bei neuen Entitäten {@code persist}
 *       auf, also genau ein {@code INSERT} ohne vorheriges {@code SELECT}.
 *   <li>{@code version}: optimistisches Sperren; veraltete Stände scheitern mit einem Konflikt.
 *   <li>{@code createdAt}, {@code updatedAt}: UTC-Zeitpunkte, gepflegt über JPA-Auditing.
 * </ul>
 */
@MappedSuperclass
@EntityListeners(AuditingEntityListener.class)
public abstract class AbstractEntity implements Persistable<UUID> {

    @Id
    @Column(name = "id", nullable = false, updatable = false)
    private UUID id;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    @CreatedDate
    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @LastModifiedDate
    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @Transient
    private boolean isNew = true;

    /** Nur für JPA. */
    protected AbstractEntity() {}

    /** Neue Entität mit vorgegebener ID (vom Client oder {@link UUID#randomUUID()}). */
    protected AbstractEntity(UUID id) {
        this.id = Objects.requireNonNull(id, "id");
    }

    @Override
    public UUID getId() {
        return id;
    }

    public long getVersion() {
        return version;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }

    @Override
    public boolean isNew() {
        return isNew;
    }

    @PostLoad
    @PostPersist
    void markNotNew() {
        isNew = false;
    }

    /**
     * Gleich bei gleicher Klasse und ID. Hibernate-Proxys werden dabei nicht geladen, auch nicht abgehängte: die Klasse
     * kommt aus dem Proxy selbst ({@link #entityClass}), die ID über {@link #getId()}, weil diese finale Methode auch
     * auf einem Proxy läuft, dessen eigene Felder leer sind.
     */
    @Override
    public final boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof AbstractEntity entity) || entityClass(this) != entityClass(other)) {
            return false;
        }
        UUID ownId = getId();
        return ownId != null && ownId.equals(entity.getId());
    }

    @Override
    public final int hashCode() {
        // Stabil über den ganzen Lebenszyklus, auch in Sets vor dem Speichern; lädt keinen Proxy
        return entityClass(this).hashCode();
    }

    /**
     * Entitätsklasse ohne Laden; {@code Hibernate.getClass} lädt den Proxy, {@code getClassLazy} braucht für nicht
     * geladene Proxys eine offene Sitzung.
     */
    private static Class<?> entityClass(Object entity) {
        LazyInitializer lazy = HibernateProxy.extractLazyInitializer(entity);
        return lazy != null ? lazy.getPersistentClass() : entity.getClass();
    }
}
