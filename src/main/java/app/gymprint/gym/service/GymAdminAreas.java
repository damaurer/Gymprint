package app.gymprint.gym.service;

import app.gymprint.admin.service.AdminArea;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Bereiche der Administration aus dem Modul {@code gym} (#90, ADR 0063): {@code moderation} (offene Meldungen und
 * Hinweise öffentlicher Gyms), {@code review} (ungeprüfte Gerätedatensätze, zählt zur Prüfliste der Übungen dazu) und
 * {@code catalog} (Gerätekatalog, ohne offene Punkte).
 */
@Configuration(proxyBeanMethods = false)
class GymAdminAreas {

    static final String MODERATION = "moderation";
    static final String REVIEW = "review";
    static final String CATALOG = "catalog";

    @Bean
    AdminArea gymModerationArea(GymModeration moderation) {
        return area(MODERATION, moderation::openItems);
    }

    @Bean
    AdminArea equipmentReviewArea(EquipmentAdmin equipment) {
        return area(REVIEW, equipment::openReviewItems);
    }

    @Bean
    AdminArea equipmentCatalogArea() {
        return () -> CATALOG;
    }

    private static AdminArea area(String key, java.util.function.LongSupplier open) {
        return new AdminArea() {
            @Override
            public String key() {
                return key;
            }

            @Override
            public long openItems() {
                return open.getAsLong();
            }
        };
    }
}
