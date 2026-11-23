package app.gymprint;

import app.gymprint.config.AsyncSyncConfiguration;
import app.gymprint.config.DatabaseTestcontainer;
import app.gymprint.config.TestSecurityConfiguration;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.springframework.boot.test.context.SpringBootTest;

/**
 * Base composite annotation for integration tests.
 */
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@SpringBootTest(
    classes = {
        GymprintApp.class,
        AsyncSyncConfiguration.class,
        TestSecurityConfiguration.class,
        app.gymprint.config.JacksonHibernateConfiguration.class,
        DatabaseTestcontainer.class,
    }
)
public @interface IntegrationTest {}
