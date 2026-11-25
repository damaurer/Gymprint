package app.gymprint.account.domain;

import app.gymprint.domain.AbstractEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.util.UUID;

/**
 * Einstellungen für Einladungen, die die Administration ändert (FA-AUTH-10). Es gibt höchstens eine Zeile mit
 * {@link #ID}; fehlt sie, gilt der Standard aus {@code gymprint.invitations.member-quota} (docs/03 B4).
 */
@Entity
@Table(name = "invitation_policy")
public class InvitationPolicy extends AbstractEntity {

    public static final UUID ID = UUID.fromString("6f1d3c1e-46a0-4c6e-9b1a-000000000046");

    /** Wie viele offene oder angenommene Einladungen ein Mitglied haben darf; 0 schaltet die Funktion ab. */
    @Column(name = "member_quota", nullable = false)
    private int memberQuota;

    protected InvitationPolicy() {}

    public InvitationPolicy(int memberQuota) {
        super(ID);
        this.memberQuota = memberQuota;
    }

    public int getMemberQuota() {
        return memberQuota;
    }

    public void changeMemberQuota(int memberQuota) {
        this.memberQuota = memberQuota;
    }
}
