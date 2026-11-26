package app.gymprint.exercise.web.rest;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

/** Annahme von gzip für den Gesamtabzug (#54): Gewichte aus Accept-Encoding gelten, auch q=0. */
class ExerciseResourceTest {

    @Test
    void gzipOnlyWhenTheClientAcceptsIt() {
        assertThat(ExerciseResource.acceptsGzip("gzip, deflate, br")).isTrue();
        assertThat(ExerciseResource.acceptsGzip("br;q=1.0, GZIP;q=0.5")).isTrue();
        assertThat(ExerciseResource.acceptsGzip("*")).isTrue();
        assertThat(ExerciseResource.acceptsGzip(null)).isFalse();
        assertThat(ExerciseResource.acceptsGzip("identity")).isFalse();
        assertThat(ExerciseResource.acceptsGzip("gzip;q=0")).isFalse();
        assertThat(ExerciseResource.acceptsGzip("gzip;q=0.000, *")).as("ausdrücklich ausgeschlossen schlägt *").isFalse();
        assertThat(ExerciseResource.acceptsGzip("*;q=0")).isFalse();
        assertThat(ExerciseResource.acceptsGzip("x-gzip")).isTrue();
    }
}
