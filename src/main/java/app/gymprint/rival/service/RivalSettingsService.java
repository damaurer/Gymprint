package app.gymprint.rival.service;

import app.gymprint.admin.service.AdminAuditService;
import app.gymprint.rival.repository.RivalSettingStore;
import app.gymprint.rival.repository.RivalSettingStore.SettingRow;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.time.Clock;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.orm.ObjectOptimisticLockingFailureException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Werte des Kontrahenten-Modus, die die Administration einstellt (#121): die Höchstzahl der Kontrahenten je Person
 * (FA-RIVAL-19, E-66, Standard {@code gymprint.rival.max-rivals}). Gelesen bei jedem Verbinden, wirkt also beim nächsten
 * Verbinden ohne Neustart; eine Senkung trennt keine bestehenden Verbindungen.
 */
@Service
public class RivalSettingsService {

    public static final String TARGET = "rival_setting";
    public static final String ACTION = "rival.settings.change";
    static final int MIN_RIVALS = 1;
    static final int MAX_RIVALS = 1000;

    private final RivalSettingStore store;
    private final RivalProperties properties;
    private final AdminAuditService audit;
    private final Clock clock;

    RivalSettingsService(RivalSettingStore store, RivalProperties properties, AdminAuditService audit, Clock clock) {
        this.store = store;
        this.properties = properties;
        this.audit = audit;
        this.clock = clock;
    }

    /** Stand für die Administration: geltende Höchstzahl, Standard, Stand und Protokoll. */
    public record SettingsDto(int maxRivals, int defaultMaxRivals, long version, List<AdminAuditService.AuditEventDto> history) {}

    /** Geltende Höchstzahl. */
    @Transactional(readOnly = true)
    public int maxRivals() {
        Integer stored = store.get().maxRivals();
        return stored == null ? properties.maxRivals() : stored;
    }

    @Transactional(readOnly = true)
    public SettingsDto settings() {
        SettingRow row = store.get();
        return dto(row);
    }

    /** Ändert die Höchstzahl ({@code 1} bis {@code 1000}); anderer Stand 409, außerhalb 400 mit {@code field}. */
    @Transactional
    public SettingsDto change(java.util.UUID actorId, long version, int maxRivals) {
        if (maxRivals < MIN_RIVALS || maxRivals > MAX_RIVALS) {
            throw new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.rival.settingsInvalid") {
                @Override
                public Map<String, Object> getProperties() {
                    return Map.of("field", "maxRivals");
                }
            };
        }
        SettingRow before = store.get();
        if (before.version() != version) {
            throw new ObjectOptimisticLockingFailureException(TARGET, 1);
        }
        int previous = before.maxRivals() == null ? properties.maxRivals() : before.maxRivals();
        if (previous != maxRivals || before.maxRivals() == null) {
            if (!store.changeMaxRivals(maxRivals, version, clock.instant())) {
                throw new ObjectOptimisticLockingFailureException(TARGET, 1);
            }
            if (previous != maxRivals) {
                audit.record(actorId, ACTION, TARGET, null, "maxRivals=" + previous + "->" + maxRivals);
            }
        }
        return dto(store.get());
    }

    private SettingsDto dto(SettingRow row) {
        int max = row.maxRivals() == null ? properties.maxRivals() : row.maxRivals();
        return new SettingsDto(max, properties.maxRivals(), row.version(), audit.listByTargetTypes(List.of(TARGET), 20));
    }
}
