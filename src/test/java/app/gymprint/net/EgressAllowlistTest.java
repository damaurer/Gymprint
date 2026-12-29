package app.gymprint.net;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.Properties;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.config.YamlPropertiesFactoryBean;
import org.springframework.core.io.ClassPathResource;

/**
 * Die feste Freigabeliste des ausgehenden Proxys (deploy/egress/allowlist.txt, #123, ADR 0096) enthält jedes Ziel, das
 * die Konfiguration kennt: die Push-Dienste und die Adressen der KI-Anbieter. Sonst scheiterte ein Versand erst in der
 * Produktion.
 */
class EgressAllowlistTest {

    private static final Path ALLOWLIST = Path.of("deploy/egress/allowlist.txt");

    @Test
    void pushServicesAreAllowed() throws IOException {
        List<String> pushHosts = Arrays.stream(application().getProperty("gymprint.push.allowed-hosts").split(",")).map(String::trim).toList();

        assertThat(pushHosts).isNotEmpty().allSatisfy(host -> assertThat(allowed(host)).as("Push-Dienst %s in %s", host, ALLOWLIST).isTrue());
    }

    @Test
    void aiProviderRegionsAreAllowed() throws IOException {
        List<String> hosts = application()
            .stringPropertyNames()
            .stream()
            .filter(name -> name.startsWith("gymprint.ai.regions."))
            .map(name -> URI.create(application().getProperty(name)).getHost())
            .toList();

        assertThat(hosts).isNotEmpty().allSatisfy(host -> assertThat(allowed(host)).as("KI-Anbieter %s in %s", host, ALLOWLIST).isTrue());
    }

    @Test
    void foodReferenceSourcesAreAllowed() throws IOException {
        for (String source : List.of("usda", "open-food-facts")) {
            String host = URI.create(application().getProperty("gymprint.nutrition.references." + source + ".url")).getHost();
            assertThat(allowed(host)).as("Quelle für Nährwerte %s in %s", host, ALLOWLIST).isTrue();
        }
    }

    /** Datenfeeds der Hersteller (#133, ADR 0105) gibt nur jede Umgebung selbst frei: kein festes Ziel ohne Eintrag hier. */
    @Test
    void manufacturerFeedHostsHaveNoFixedDefault() throws IOException {
        String hosts = application().getProperty("gymprint.gym.manufacturer-sync.allowed-hosts");

        assertThat(hosts).isEqualTo("${GYMPRINT_GYM_MANUFACTURER_SYNC_ALLOWED_HOSTS:}");
        assertThat(Files.readString(Path.of("deploy/egress.local.txt.example"))).contains("GYMPRINT_GYM_MANUFACTURER_SYNC_ALLOWED_HOSTS");
    }

    @Test
    void allowlistHasOnlyDomains() throws IOException {
        assertThat(entries()).isNotEmpty().allMatch(entry -> entry.matches("\\.?[a-z0-9-]+(\\.[a-z0-9-]+)+"), "nur Domains, keine Adressen mit Pfad oder Port");
    }

    /** Eintrag wie bei Squid {@code dstdomain}: ".example.org" deckt die Domain und alle Subdomains, sonst genau. */
    private static boolean allowed(String host) throws IOException {
        String bare = host.startsWith(".") ? host.substring(1) : host;
        return entries()
            .stream()
            .anyMatch(entry -> entry.startsWith(".") ? bare.equals(entry.substring(1)) || bare.endsWith(entry) : !host.startsWith(".") && bare.equals(entry));
    }

    private static List<String> entries() throws IOException {
        return Files.readAllLines(ALLOWLIST)
            .stream()
            .map(line -> line.replaceAll("#.*", "").strip())
            .filter(line -> !line.isEmpty())
            .toList();
    }

    private static Properties application() {
        var yaml = new YamlPropertiesFactoryBean();
        yaml.setResources(new ClassPathResource("application.yml"));
        return yaml.getObject();
    }
}
