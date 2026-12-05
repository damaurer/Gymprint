package app.gymprint.ai.batch;

import app.gymprint.ai.service.AiGateway;
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

/**
 * Startet den Stapellauf im Profil {@code batch} und beendet danach die Anwendung (#104, docs/03 „Übungsbeschreibungen
 * ergänzen“). Nutzt die aktive Modellkonfiguration des Zwecks {@code chat}, die die Administration eingerichtet hat.
 */
@Component
@Profile("batch")
class LibraryDescriptionRunner implements ApplicationRunner {

    private static final Logger LOG = LoggerFactory.getLogger(LibraryDescriptionRunner.class);

    private final AiGateway gateway;
    private final LibraryDescriptionProperties properties;
    private final Clock clock;
    private final ConfigurableApplicationContext context;

    LibraryDescriptionRunner(AiGateway gateway, LibraryDescriptionProperties properties, Clock clock, ConfigurableApplicationContext context) {
        this.gateway = gateway;
        this.properties = properties;
        this.clock = clock;
        this.context = context;
    }

    @Override
    public void run(ApplicationArguments args) throws Exception {
        int code = 0;
        try {
            LibraryDescriptionBatch batch = new LibraryDescriptionBatch(new GatewayDescriptionModel(gateway), duration -> Thread.sleep(duration));
            batch.run(
                new LibraryDescriptionBatch.Options(
                    properties.input(),
                    properties.output() == null ? properties.input() : properties.output(),
                    properties.state(),
                    properties.report(),
                    properties.limit(),
                    properties.ratePerMinute(),
                    properties.priceInputPerMillion(),
                    properties.priceOutputPerMillion(),
                    properties.estimate(),
                    LocalDate.ofInstant(clock.instant(), ZoneId.of("Europe/Berlin"))
                )
            );
        } catch (RuntimeException e) {
            // Nur die Art: Antworten und Texte gehören nicht ins Protokoll (TNFA-05)
            LOG.error("Description batch stopped: {}", e.getClass().getSimpleName());
            code = 1;
        }
        int exit = code;
        System.exit(SpringApplication.exit(context, () -> exit));
    }
}
