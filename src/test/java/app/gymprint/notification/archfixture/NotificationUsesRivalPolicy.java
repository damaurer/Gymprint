package app.gymprint.notification.archfixture;

import app.gymprint.rival.service.RivalAccessPolicy;

/** Gegenprobe für ArchitectureRules: ein fremdes Modul nutzt die öffentliche Zugriffsregel (erlaubt). */
public class NotificationUsesRivalPolicy {

    RivalAccessPolicy policy;
}
