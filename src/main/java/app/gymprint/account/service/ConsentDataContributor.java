package app.gymprint.account.service;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.account.domain.ConsentRecord;
import app.gymprint.account.repository.ConsentRecordRepository;
import java.time.Instant;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Bestätigte Datenschutzhinweise im Datenvertrag (#45). Exportiert wird der ganze Verlauf. Beim Import wird nichts
 * übernommen: Eine Einwilligung gibt die Person selbst in dieser App, nie eine Datei.
 */
@Component
class ConsentDataContributor implements UserDataContributor {

    static final String SECTION = "consent";
    static final String TYPE = "privacyNotice";

    private final ConsentRecordRepository consents;

    ConsentDataContributor(ConsentRecordRepository consents) {
        this.consents = consents;
    }

    record ConsentEntry(UUID id, int noticeVersion, boolean accepted, Instant decidedAt) {
        static ConsentEntry of(ConsentRecord consent) {
            return new ConsentEntry(consent.getId(), consent.getNoticeVersion(), consent.isAccepted(), consent.getDecidedAt());
        }
    }

    @Override
    public int getOrder() {
        return UserDataOrder.CONSENT;
    }

    @Override
    public String section() {
        return SECTION;
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of(ConsentRecord.class);
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        consents.findAllByOwnerId(ownerId).stream().map(ConsentEntry::of).forEach(entry -> writer.write(TYPE, entry));
    }

    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        // Nicht übernommen, deshalb weder neu noch Konflikt; die Zahl zeigt nur, was die Datei enthielt
        long records = reader.read(TYPE, ConsentEntry.class).size();
        return new ImportResult(SECTION, 0, records, 0);
    }

    @Override
    public void deleteAll(UUID ownerId) {
        consents.deleteAllByOwnerId(ownerId);
    }

    @Override
    public long count(UUID ownerId) {
        return consents.countByOwnerId(ownerId);
    }
}
