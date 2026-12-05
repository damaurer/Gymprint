package app.gymprint.config;

import app.gymprint.account.service.ConsentService;
import app.gymprint.account.service.CurrentUserService;
import app.gymprint.account.service.PrivacyNoticeService;
import app.gymprint.account.web.ConsentRequiredInterceptor;
import app.gymprint.web.filter.CorrelationIdFilter;
import app.gymprint.web.filter.RequestLoggingFilter;
import app.gymprint.web.ratelimit.RateLimitInterceptor;
import app.gymprint.web.ratelimit.RateLimitProperties;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

/** Querschnitt für alle Anfragen: Korrelations-ID, Anfrageprotokoll, Ratenbegrenzung (ADR 0006), Einwilligung (#45). */
@Configuration(proxyBeanMethods = false)
public class WebConfiguration implements WebMvcConfigurer {

    private final RateLimitProperties rateLimits;
    private final CurrentUserService currentUser;
    private final ConsentService consents;
    private final PrivacyNoticeService notices;

    public WebConfiguration(
        RateLimitProperties rateLimits,
        CurrentUserService currentUser,
        ConsentService consents,
        PrivacyNoticeService notices
    ) {
        this.rateLimits = rateLimits;
        this.currentUser = currentUser;
        this.consents = consents;
        this.notices = notices;
    }

    /** Vor allen anderen Filtern, auch vor Spring Security, damit jeder Logeintrag die ID trägt. */
    @Bean
    FilterRegistrationBean<CorrelationIdFilter> correlationIdFilter() {
        FilterRegistrationBean<CorrelationIdFilter> registration = new FilterRegistrationBean<>(new CorrelationIdFilter());
        registration.setOrder(Ordered.HIGHEST_PRECEDENCE);
        return registration;
    }

    @Bean
    FilterRegistrationBean<RequestLoggingFilter> requestLoggingFilter() {
        FilterRegistrationBean<RequestLoggingFilter> registration = new FilterRegistrationBean<>(new RequestLoggingFilter());
        registration.setOrder(Ordered.HIGHEST_PRECEDENCE + 1);
        return registration;
    }

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(new RateLimitInterceptor(rateLimits)).addPathPatterns("/api/**");
        // Fachendpunkte nur mit Einwilligung; Konto (dort wird sie erteilt), öffentliche Hinweise und die
        // Administration (globale Daten, eigene Rolle) bleiben erreichbar
        registry
            .addInterceptor(new ConsentRequiredInterceptor(currentUser, consents, notices))
            .addPathPatterns("/api/**")
            .excludePathPatterns("/api/account", "/api/account/**", "/api/public/**", "/api/admin/**");
        // Der Import (#94) schreibt Trainingsdaten und verlangt deshalb die Einwilligung, obwohl er unter dem Konto liegt
        registry.addInterceptor(new ConsentRequiredInterceptor(currentUser, consents, notices)).addPathPatterns("/api/account/import", "/api/account/import/**");
    }
}
