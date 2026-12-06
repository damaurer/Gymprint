package app.gymprint.web.filter;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

class RoutePreloadsTest {

    private static final String MANIFEST = """
        {"routes": [
          {"path": "", "guarded": true, "areas": ["dashboard"], "modules": ["chunk-home.js"]},
          {"path": "gyms/:id", "guarded": true, "areas": ["gyms"], "modules": ["chunk-gym.js", "chunk-equipment.js"]},
          {"path": "plans/:id/edit", "guarded": true, "areas": ["plans"], "modules": ["chunk-a&b.js"]}
        ]}
        """;

    private final RoutePreloads preloads = RoutePreloads.parse(JsonMapper.shared().readTree(MANIFEST));

    @Test
    void guestsGetNoHints() {
        assertThat(preloads.links("/gyms/1", false, "de", "de-DE", "main-ABC.js")).isEmpty();
    }

    @Test
    void signedInPagesPreloadAccountTranslationsAndChunks() {
        String html = preloads.links("/gyms/0b7c?tab=equipment", true, "de", null, "main-ABC.js");

        assertThat(html)
            .startsWith("<link rel=\"modulepreload\" fetchpriority=\"high\" href=\"main-ABC.js\">")
            .contains("<link rel=\"preload\" as=\"fetch\" crossorigin href=\"/api/account\">")
            .contains("<link rel=\"preload\" as=\"fetch\" crossorigin href=\"/api/account/consent\">")
            .contains("href=\"/i18n/de.json\"")
            .contains("href=\"/i18n/gyms/de.json\"")
            .contains("<link rel=\"modulepreload\" fetchpriority=\"low\" href=\"chunk-gym.js\">")
            .contains("<link rel=\"modulepreload\" fetchpriority=\"low\" href=\"chunk-equipment.js\">")
            .doesNotContain("chunk-home.js")
            .doesNotContain("/en.json");
    }

    @Test
    void rootPathMatchesTheHomeRoute() {
        assertThat(preloads.links("/", true, null, "de", null)).contains("chunk-home.js").contains("/i18n/dashboard/de.json");
    }

    @Test
    void unknownRoutesKeepTheBasics() {
        String html = preloads.links("/gyms/1/unknown", true, "de", null, null);

        assertThat(html).contains("/api/account").contains("/i18n/de.json").doesNotContain("modulepreload");
    }

    @Test
    void escapesFileNames() {
        assertThat(preloads.links("/plans/1/edit", true, "de", null, null)).contains("href=\"chunk-a&amp;b.js\"");
    }

    @Test
    void choosesTheLanguageLikeTheApp() {
        assertThat(RoutePreloads.languages("en", "de-DE")).containsExactly("en", "de");
        assertThat(RoutePreloads.languages(null, "en-US,en;q=0.9")).containsExactly("en", "de");
        assertThat(RoutePreloads.languages("fr", "fr-FR")).containsExactly("de");
        assertThat(RoutePreloads.languages(null, null)).containsExactly("de");
        assertThat(preloads.links("/", true, "en", null, null)).contains("/i18n/en.json").contains("/i18n/dashboard/en.json").contains("/i18n/de.json");
    }

    @Test
    void missingManifestMeansNoRoutes() {
        assertThat(new RoutePreloads(java.util.List.of()).links("/gyms/1", true, "de", null, null)).doesNotContain("modulepreload");
    }

    @Test
    void homePreloadsTheDashboardWhileTheLocalCopyIsIncomplete() {
        assertThat(preloads.links("/", true, "de", null, null, "Europe/Berlin", false))
            .contains("<link rel=\"preload\" as=\"fetch\" crossorigin href=\"/api/dashboard?zone=Europe/Berlin\">");
        // Wie Angular: `+` als %2B
        assertThat(preloads.links("/", true, "de", null, null, "Etc/GMT+1", false)).contains("/api/dashboard?zone=Etc/GMT%2B1\"");
        // Lokale Kopie vollständig: Die Startseite rechnet selbst
        assertThat(preloads.links("/", true, "de", null, null, "Europe/Berlin", true)).doesNotContain("/api/dashboard");
        // Ohne oder mit unbrauchbarer Zeitzone nichts raten
        assertThat(preloads.links("/", true, "de", null, null, null, false)).doesNotContain("/api/dashboard");
        assertThat(preloads.links("/", true, "de", null, null, "x\"><script>", false)).doesNotContain("/api/dashboard");
        assertThat(preloads.links("/plans/1/edit", true, "de", null, null, "UTC", false)).doesNotContain("/api/dashboard");
        assertThat(preloads.links("/", false, "de", null, null, "UTC", false)).isEmpty();
    }

    @Test
    void theSnapshotIsPreloadedOnEveryPageUntilTheLocalCopyIsComplete() {
        assertThat(preloads.links("/plans/1/edit", true, "de", null, null, null, false)).contains("href=\"/api/sync/snapshot\"");
        assertThat(preloads.links("/", true, "de", null, null, "UTC", false)).contains("href=\"/api/sync/snapshot\"");
        assertThat(preloads.links("/plans/1/edit", true, "de", null, null, null, true)).doesNotContain("/api/sync/snapshot");
        // Ohne Angaben zum Gerät keine Daten
        assertThat(preloads.links("/plans/1/edit", true, "de", null, null)).doesNotContain("/api/sync/snapshot");
    }

    @Test
    void gymPagePreloadsTheGym() {
        String id = "b7c1e0f0-0000-4000-8000-000000000001";
        assertThat(preloads.links("/gyms/" + id, true, "de", null, null, null, true))
            .contains("<link rel=\"preload\" as=\"fetch\" crossorigin href=\"/api/gyms/" + id + "\">");
        // Nur echte IDs, keine Unterseiten
        assertThat(preloads.links("/gyms/new", true, "de", null, null, null, true)).doesNotContain("/api/gyms/");
        assertThat(preloads.links("/gyms/" + id + "/history", true, "de", null, null, null, true)).doesNotContain("/api/gyms/");
    }

    @Test
    void findsTheMainScriptInIndexHtml() {
        String index = "<head></head><body><gp-root></gp-root><script src=\"main-JYUZRECO.js\" type=\"module\"></script></body>";

        assertThat(RoutePreloads.mainScript(index)).isEqualTo("main-JYUZRECO.js");
        assertThat(RoutePreloads.mainScript("<body></body>")).isNull();
    }
}
