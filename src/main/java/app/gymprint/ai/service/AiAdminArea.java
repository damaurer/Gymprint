package app.gymprint.ai.service;

import app.gymprint.admin.service.AdminArea;
import org.springframework.stereotype.Component;

/** Bereich „KI-Konfiguration“ der Administration (#96); ohne offene Punkte. */
@Component
class AiAdminArea implements AdminArea {

    static final String KEY = "ai";

    @Override
    public String key() {
        return KEY;
    }
}
