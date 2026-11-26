package app.gymprint.exercise.service;

import app.gymprint.admin.service.AdminArea;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Bereiche der Administration aus der Übungsbibliothek (#57, ADR 0019): {@code review} (Prüfliste, offene Vorschläge
 * zählen in der Navigation) und {@code exercises} (Pflege und Import, ohne offene Punkte).
 */
@Configuration(proxyBeanMethods = false)
class ExerciseAdminAreas {

    static final String REVIEW = "review";
    static final String EXERCISES = "exercises";

    @Bean
    AdminArea exerciseReviewArea(ExerciseAdminService admin) {
        return new AdminArea() {
            @Override
            public String key() {
                return REVIEW;
            }

            @Override
            public long openItems() {
                return admin.openReviewItems();
            }
        };
    }

    @Bean
    AdminArea exerciseLibraryArea() {
        return () -> EXERCISES;
    }
}
