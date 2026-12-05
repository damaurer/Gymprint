package app.gymprint;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

/** Einstiegspunkt des Gymprint-Monolithen: REST-API und Auslieferung der Angular-PWA. */
@SpringBootApplication
@ConfigurationPropertiesScan
public class GymprintApplication {

    public static void main(String[] args) {
        SpringApplication.run(GymprintApplication.class, args);
    }
}
