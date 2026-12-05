package app.gymprint.gym.service;

import app.gymprint.admin.service.AdminArea;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Bereiche der Administration aus dem Modul {@code gym} (#90, ADR 0063): {@code moderation} (offene Meldungen und
 * Hinweise öffentlicher Gyms), {@code review} (ungeprüfte Gerätedatensätze, zählt zur Prüfliste der Übungen dazu) und
 * {@code catalog} (Gerätekatalog, offene Vorschläge für Typ und Hersteller seit #132) und
 * {@code manufacturer-sources} (Herstellerquellen, #133).
 */
@Configuration(proxyBeanMethods = false)
class GymAdminAreas {

    static final String MODERATION = "moderation";
    static final String REVIEW = "review";
    static final String CATALOG = "catalog";
    static final String MANUFACTURER_SOURCES = "manufacturer-sources";

    @Bean
    AdminArea gymModerationArea(GymModeration moderation) {
        return area(MODERATION, moderation::openItems);
    }

    @Bean
    AdminArea equipmentReviewArea(EquipmentAdmin equipment) {
        return area(REVIEW, equipment::openReviewItems);
    }

    /** Seit #132 mit offenen Vorschlägen für Gerätetyp und Hersteller der Gerätedatensätze. */
    @Bean
    AdminArea equipmentCatalogArea(app.gymprint.gym.service.catalog.EquipmentCatalogService catalog) {
        return area(CATALOG, catalog::openSuggestions);
    }

    /** Herstellerquellen (#133): pausierte Quellen; ihre Prüfpunkte zählen seit #134 zur Prüfliste. */
    @Bean
    AdminArea manufacturerSourcesArea(app.gymprint.gym.service.manufacturer.ManufacturerSourceService sources) {
        return area(MANUFACTURER_SOURCES, sources::pausedSources);
    }

    /** Prüfpunkte der Herstellerabfrage (unbekannter Typ, unsichere Übung, Dublette) in der Prüfliste (#134). */
    @Bean
    AdminArea manufacturerReviewArea(app.gymprint.gym.service.manufacturer.ManufacturerSourceService sources) {
        return area(REVIEW, sources::openReviews);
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
