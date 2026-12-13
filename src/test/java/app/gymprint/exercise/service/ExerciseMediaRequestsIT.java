package app.gymprint.exercise.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.test.AbstractRepositoryIT;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Aufträge für den Render-Dienst und Manifest der Animationen (ADR 0118). */
class ExerciseMediaRequestsIT extends AbstractRepositoryIT {

    @Autowired
    ExerciseMediaRequests requests;

    @Autowired
    JdbcTemplate jdbc;

    @Autowired
    JsonMapper json;

    @TempDir
    Path queue;

    @Test
    void writesOnlyExercisesForEveryoneWithTheirNormValuesAndOnlyOnChange() throws Exception {
        assertThat(requests.write(queue)).isTrue();
        JsonNode file = json.readTree(Files.readString(queue.resolve(ExerciseMediaRequests.FILE)));
        assertThat(file.path("version").asInt()).isEqualTo(1);
        List<JsonNode> exercises = file.path("exercises").valueStream().toList();
        Set<String> slugs = exercises.stream().map(e -> e.path("slug").asString()).collect(Collectors.toSet());

        JsonNode squat = exercises.stream().filter(e -> e.path("slug").asString().equals("ex-squat")).findFirst()
                .orElseThrow();
        assertThat(squat.path("movementPattern").asString()).isEqualTo("squat");
        assertThat(squat.path("equipment").asString()).isEqualTo("barbell");
        assertThat(squat.path("muscleGroups").isArray()).isTrue();
        assertThat(squat.path("nameEn").asString()).isEqualTo("Barbell Squat");
        assertThat(squat.propertyNames())
                .containsExactlyInAnyOrder("slug", "nameEn", "movementPattern", "equipment", "muscleGroups");

        // Genau die Übungen für alle, aktiv und nicht zusammengeführt; eigene (private) nie
        List<String> listed = jdbc.queryForList(
                "select slug from exercise where visibility = 'public' and active and merged_into_id is null",
                String.class);
        assertThat(slugs).containsExactlyInAnyOrderElementsOf(listed);

        assertThat(java.nio.file.attribute.PosixFilePermissions.toString(
                Files.getPosixFilePermissions(queue.resolve(ExerciseMediaRequests.FILE)))).isEqualTo("rw-r--r--");
        assertThat(requests.write(queue)).isFalse();
        try (var files = Files.list(queue)) {
            assertThat(files.map(p -> p.getFileName().toString())).containsExactly(ExerciseMediaRequests.FILE);
        }
    }

    @Test
    void manifestIsPublicWithVersionTwoAndAnEtag() throws Exception {
        String etag = mockMvc.perform(get("/exercise-media/manifest.json"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.version").value(2))
                .andExpect(jsonPath("$.clips").isMap())
                .andExpect(header().string(HttpHeaders.CACHE_CONTROL, "no-cache"))
                .andReturn().getResponse().getHeader(HttpHeaders.ETAG);
        assertThat(etag).isNotBlank();
        mockMvc.perform(get("/exercise-media/manifest.json").header(HttpHeaders.IF_NONE_MATCH, etag))
                .andExpect(status().isNotModified());
    }
}
