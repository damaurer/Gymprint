package app.gymprint.web.rest.errors;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.net.URI;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.AuthenticationException;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/**
 * Problem Details für Fehler, die vor Spring MVC entstehen (Sicherheitsfilter: 401, 403), im selben Format wie
 * {@link GlobalExceptionHandler}.
 */
@Component
public class ProblemResponseWriter {

    private final JsonMapper jsonMapper;

    public ProblemResponseWriter(JsonMapper jsonMapper) {
        this.jsonMapper = jsonMapper;
    }

    public void unauthorized(HttpServletRequest request, HttpServletResponse response, AuthenticationException exception) throws IOException {
        write(response, Problems.of(HttpStatus.UNAUTHORIZED, ProblemTypes.UNAUTHORIZED, "error.unauthorized"));
    }

    public void forbidden(HttpServletRequest request, HttpServletResponse response, AccessDeniedException exception) throws IOException {
        write(response, Problems.of(HttpStatus.FORBIDDEN, ProblemTypes.FORBIDDEN, "error.forbidden"));
    }

    /** Keycloak nicht erreichbar, ein Zugriffstoken lässt sich gerade nicht prüfen (ADR 0127). */
    public void keycloakUnavailable(HttpServletResponse response) throws IOException {
        write(response, Problems.of(HttpStatus.SERVICE_UNAVAILABLE, ProblemTypes.type("keycloak-unavailable"), "error.invitation.keycloakUnavailable"));
    }

    private void write(HttpServletResponse response, ProblemDetail problem) throws IOException {
        Map<String, Object> body = new LinkedHashMap<>();
        URI type = problem.getType();
        body.put("type", type.toString());
        body.put("title", problem.getTitle());
        body.put("status", problem.getStatus());
        if (problem.getProperties() != null) {
            body.putAll(problem.getProperties());
        }
        response.setStatus(problem.getStatus());
        response.setContentType(MediaType.APPLICATION_PROBLEM_JSON_VALUE);
        jsonMapper.writeValue(response.getOutputStream(), body);
    }
}
