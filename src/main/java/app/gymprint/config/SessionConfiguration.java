package app.gymprint.config;

import app.gymprint.security.NoOpOidcSessionRegistry;
import java.time.Duration;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.BeanClassLoaderAware;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.convert.ConversionService;
import org.springframework.core.convert.support.GenericConversionService;
import org.springframework.core.serializer.support.DeserializingConverter;
import org.springframework.core.serializer.support.SerializingConverter;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.endpoint.OAuth2AccessTokenResponseClient;
import org.springframework.security.oauth2.client.endpoint.OAuth2RefreshTokenGrantRequest;
import org.springframework.security.oauth2.client.oidc.session.OidcSessionRegistry;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.web.DefaultOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.web.HttpSessionOAuth2AuthorizedClientRepository;
import org.springframework.security.oauth2.client.web.OAuth2AuthorizedClientRepository;

/**
 * Sitzungen und Tokens auf dem Server (Backend-for-Frontend, #42, ADR 0017). Spring Session legt die Sitzung in
 * PostgreSQL ab (Tabellen aus Liquibase, {@code core/0003-http-session.yaml}); darin liegen auch die Tokens von
 * Keycloak. Dadurch überlebt die Anmeldung Neustarts und Deployments, und der Browser sieht nur das Sitzungscookie.
 */
@Configuration(proxyBeanMethods = false)
public class SessionConfiguration implements BeanClassLoaderAware {

    private static final Logger LOG = LoggerFactory.getLogger(SessionConfiguration.class);

    private ClassLoader classLoader;

    @Override
    public void setBeanClassLoader(ClassLoader classLoader) {
        this.classLoader = classLoader;
    }

    /** Tokens in der Sitzung statt im Speicher (Vorgabe von Spring Boot), damit sie einen Neustart überleben. */
    @Bean
    OAuth2AuthorizedClientRepository authorizedClientRepository() {
        return new HttpSessionOAuth2AuthorizedClientRepository();
    }

    /** Erneuert das Access-Token mit dem Refresh-Token, eine Minute vor Ablauf (TokenRefreshFilter). */
    @Bean
    OAuth2AuthorizedClientManager authorizedClientManager(
        ClientRegistrationRepository registrations,
        OAuth2AuthorizedClientRepository clients,
        OAuth2AccessTokenResponseClient<OAuth2RefreshTokenGrantRequest> refreshTokens
    ) {
        var provider = OAuth2AuthorizedClientProviderBuilder.builder()
            .authorizationCode()
            .refreshToken(refresh -> refresh.clockSkew(Duration.ofMinutes(1)).accessTokenResponseClient(refreshTokens))
            .build();
        var manager = new DefaultOAuth2AuthorizedClientManager(registrations, clients);
        manager.setAuthorizedClientProvider(provider);
        return manager;
    }

    /** Back-Channel-Logout löscht Sitzungen direkt in Spring Session (SessionBackChannelLogoutHandler). */
    @Bean
    OidcSessionRegistry oidcSessionRegistry() {
        return new NoOpOidcSessionRegistry();
    }

    /**
     * Serialisierung der Sitzungsattribute. Passt ein gespeichertes Attribut nach einem Update nicht mehr zu den
     * Klassen (z. B. neue Spring-Security-Version), gilt es als fehlend: Die Person meldet sich neu an, statt
     * einen Fehler 500 zu bekommen.
     */
    @Bean("springSessionConversionService")
    ConversionService springSessionConversionService() {
        var service = new GenericConversionService();
        var deserializer = new DeserializingConverter(classLoader);
        service.addConverter(Object.class, byte[].class, new SerializingConverter());
        service.addConverter(byte[].class, Object.class, source -> {
            try {
                return deserializer.convert(source);
            } catch (RuntimeException e) {
                LOG.warn("Sitzungsattribut nicht lesbar, wird verworfen ({})", e.getClass().getSimpleName());
                return null;
            }
        });
        return service;
    }
}
