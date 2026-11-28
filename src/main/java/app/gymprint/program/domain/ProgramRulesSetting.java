package app.gymprint.program.domain;

import app.gymprint.domain.AbstractEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.util.UUID;

/**
 * Regeln der Planaktualisierung (#110, FA-ADM-09): genau eine Zeile mit {@link #ID}, angelegt vom Changelog. Die Werte
 * stehen als JSON in {@code rules}; fehlende Werte gelten als Standard ({@code ProgramRules.DEFAULTS}).
 */
@Entity
@Table(name = "program_rules")
public class ProgramRulesSetting extends AbstractEntity {

    public static final UUID ID = UUID.fromString("00000000-0000-0000-0000-0000000000b1");

    @Column(name = "rules", nullable = false)
    private String rules = "{}";

    /** Nur für JPA. */
    protected ProgramRulesSetting() {}

    public String getRules() {
        return rules;
    }

    public void changeRules(String rules) {
        this.rules = rules;
    }
}
