package app.gymprint.program.service;

import app.gymprint.admin.service.AdminArea;
import org.springframework.stereotype.Component;

/** Bereich „Planaktualisierung“ der Administration (#110, FA-ADM-09); ohne offene Punkte. */
@Component
class ProgramAdminArea implements AdminArea {

    static final String KEY = "program";

    @Override
    public String key() {
        return KEY;
    }
}
