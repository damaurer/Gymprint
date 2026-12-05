package app.gymprint.web.rest.errors;

import app.gymprint.web.ratelimit.RateLimitExceededException;
import java.util.List;
import org.jspecify.annotations.Nullable;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.orm.ObjectOptimisticLockingFailureException;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.AuthenticationException;
import org.springframework.validation.BindingResult;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.method.annotation.HandlerMethodValidationException;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;

/**
 * Einheitliche Fehlerantworten als Problem Details (RFC 9457) mit stabilem {@code type} und i18n-Schlüssel (ADR 0006).
 * Meldungen von Ausnahmen gehen nie an den Client und nie mit Inhalten ins Log (TNFA-05).
 */
@RestControllerAdvice
public class GlobalExceptionHandler extends ResponseEntityExceptionHandler {

    private static final Logger LOG = LoggerFactory.getLogger(GlobalExceptionHandler.class);

    @ExceptionHandler(GymprintException.class)
    ResponseEntity<ProblemDetail> handleGymprint(GymprintException exception) {
        ProblemDetail problem = Problems.of(exception.getStatus(), exception.getType(), exception.getErrorKey());
        exception.getProperties().forEach(problem::setProperty);
        ResponseEntity.BodyBuilder response = ResponseEntity.status(exception.getStatus());
        if (exception.getRetryAfterSeconds() != null) {
            response.header(HttpHeaders.RETRY_AFTER, Long.toString(exception.getRetryAfterSeconds()));
        }
        return response.body(problem);
    }

    @ExceptionHandler(ObjectOptimisticLockingFailureException.class)
    ResponseEntity<ProblemDetail> handleConflict(ObjectOptimisticLockingFailureException exception) {
        return ResponseEntity.status(HttpStatus.CONFLICT).body(Problems.of(HttpStatus.CONFLICT, ProblemTypes.CONFLICT, "error.conflict"));
    }

    @ExceptionHandler(RateLimitExceededException.class)
    ResponseEntity<ProblemDetail> handleRateLimit(RateLimitExceededException exception) {
        return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS)
            .header(HttpHeaders.RETRY_AFTER, Long.toString(exception.getRetryAfterSeconds()))
            .body(Problems.of(HttpStatus.TOO_MANY_REQUESTS, ProblemTypes.TOO_MANY_REQUESTS, "error.tooManyRequests"));
    }

    @ExceptionHandler(AccessDeniedException.class)
    ResponseEntity<ProblemDetail> handleAccessDenied(AccessDeniedException exception) {
        return ResponseEntity.status(HttpStatus.FORBIDDEN).body(Problems.of(HttpStatus.FORBIDDEN, ProblemTypes.FORBIDDEN, "error.forbidden"));
    }

    /** Z. B. {@code CurrentUserService} ohne Anmeldung; sonst beantwortet das schon die Sicherheitskette. */
    @ExceptionHandler(AuthenticationException.class)
    ResponseEntity<ProblemDetail> handleUnauthenticated(AuthenticationException exception) {
        return ResponseEntity.status(HttpStatus.UNAUTHORIZED).body(
            Problems.of(HttpStatus.UNAUTHORIZED, ProblemTypes.UNAUTHORIZED, "error.unauthorized")
        );
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ProblemDetail> handleUnexpected(Exception exception) {
        // Nur Typ und Stack, keine Meldung: Sie kann Inhalte aus der Anfrage enthalten.
        LOG.error("Unerwarteter Fehler: {}", exception.getClass().getName(), withoutMessage(exception));
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR).body(
            Problems.of(HttpStatus.INTERNAL_SERVER_ERROR, ProblemTypes.INTERNAL, "error.internal")
        );
    }

    @Override
    protected @Nullable ResponseEntity<Object> handleMethodArgumentNotValid(
        MethodArgumentNotValidException exception,
        HttpHeaders headers,
        HttpStatusCode status,
        WebRequest request
    ) {
        return validation(fieldErrors(exception.getBindingResult()));
    }

    @Override
    protected @Nullable ResponseEntity<Object> handleHandlerMethodValidationException(
        HandlerMethodValidationException exception,
        HttpHeaders headers,
        HttpStatusCode status,
        WebRequest request
    ) {
        List<FieldError> errors = exception
            .getParameterValidationResults()
            .stream()
            .flatMap(result ->
                result
                    .getResolvableErrors()
                    .stream()
                    .map(error -> new FieldError(result.getMethodParameter().getParameterName(), errorKey(error.getCodes())))
            )
            .toList();
        return validation(errors);
    }

    /** Alle übrigen Fehler aus Spring MVC (falscher Inhaltstyp, unlesbarer Body, fehlender Parameter …). */
    @Override
    protected @Nullable ResponseEntity<Object> handleExceptionInternal(
        Exception exception,
        @Nullable Object body,
        HttpHeaders headers,
        HttpStatusCode status,
        WebRequest request
    ) {
        String key = status.value() == 404 ? "error.notFound" : status.is4xxClientError() ? "error.badRequest" : "error.internal";
        var type = status.value() == 404 ? ProblemTypes.NOT_FOUND : status.is4xxClientError() ? ProblemTypes.BAD_REQUEST : ProblemTypes.INTERNAL;
        return ResponseEntity.status(status).headers(headers).body(Problems.of(status, type, key));
    }

    private static ResponseEntity<Object> validation(List<FieldError> errors) {
        ProblemDetail problem = Problems.of(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
        problem.setProperty(ProblemTypes.FIELD_ERRORS, errors);
        return ResponseEntity.badRequest().body(problem);
    }

    private static List<FieldError> fieldErrors(BindingResult result) {
        return result.getFieldErrors().stream().map(error -> new FieldError(error.getField(), errorKey(error.getCodes()))).toList();
    }

    /** Aus dem Namen der Bean-Validation-Regel (z. B. {@code NotBlank}) wird {@code error.field.notBlank}. */
    static String errorKey(String @Nullable [] codes) {
        if (codes == null || codes.length == 0) {
            return "error.field.invalid";
        }
        String code = codes[codes.length - 1];
        return "error.field." + Character.toLowerCase(code.charAt(0)) + code.substring(1);
    }

    private static Throwable withoutMessage(Exception exception) {
        Throwable copy = new Throwable(exception.getClass().getName());
        copy.setStackTrace(exception.getStackTrace());
        return copy;
    }
}
