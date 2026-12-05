package app.gymprint.config;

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

/** Querschnitt für alle Anfragen: Korrelations-ID, Anfrageprotokoll, Ratenbegrenzung (ADR 0006). */
@Configuration(proxyBeanMethods = false)
public class WebConfiguration implements WebMvcConfigurer {

    private final RateLimitProperties rateLimits;

    public WebConfiguration(RateLimitProperties rateLimits) {
        this.rateLimits = rateLimits;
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
    }
}
