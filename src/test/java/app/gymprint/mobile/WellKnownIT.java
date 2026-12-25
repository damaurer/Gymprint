package app.gymprint.mobile;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.test.AbstractRepositoryIT;
import org.hamcrest.Matchers;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;

/** Dateien unter /.well-known für die Apps (ADR 0126): ohne Anmeldung, als JSON, nicht die Seite der App. */
class WellKnownIT extends AbstractRepositoryIT {

    @Test
    void servesDigitalAssetLinksForTheAndroidApp() throws Exception {
        mockMvc
            .perform(get("/.well-known/assetlinks.json"))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
            .andExpect(header().string("Cache-Control", Matchers.containsString("max-age=3600")))
            .andExpect(jsonPath("$[0].relation").value(Matchers.hasItem("delegate_permission/common.handle_all_urls")))
            .andExpect(jsonPath("$[0].target.namespace").value("android_app"))
            .andExpect(jsonPath("$[0].target.package_name").value("app.gymprint"))
            .andExpect(jsonPath("$[0].target.sha256_cert_fingerprints[0]").value(Matchers.startsWith("14:6D:E9")));
    }

    @Test
    void servesAppleAppSiteAssociationWithoutSignInPaths() throws Exception {
        mockMvc
            .perform(get("/.well-known/apple-app-site-association"))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.applinks.details[0].appIDs[0]").value("ABCDE12345.app.gymprint"))
            .andExpect(jsonPath("$.applinks.details[0].components[?(@['/'] == '/oauth2/*')].exclude").value(Matchers.contains(true)))
            .andExpect(jsonPath("$.applinks.details[0].components[?(@['/'] == '/api/*')].exclude").value(Matchers.contains(true)))
            .andExpect(jsonPath("$.applinks.details[0].components[?(@['/'] == '/admin/*')].exclude").value(Matchers.contains(true)))
            .andExpect(jsonPath("$.applinks.details[0].components[-1]['/']").value("/*"))
            .andExpect(jsonPath("$.webcredentials.apps[0]").value("ABCDE12345.app.gymprint"));
    }
}
