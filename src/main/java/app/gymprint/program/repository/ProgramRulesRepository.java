package app.gymprint.program.repository;

import app.gymprint.program.domain.ProgramRulesSetting;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.repository.Repository;

/** Regeln der Planaktualisierung (#110), eine Zeile ({@link ProgramRulesSetting#ID}). */
public interface ProgramRulesRepository extends Repository<ProgramRulesSetting, UUID> {
    Optional<ProgramRulesSetting> findById(UUID id);

    ProgramRulesSetting saveAndFlush(ProgramRulesSetting setting);
}
