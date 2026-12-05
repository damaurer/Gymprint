package app.gymprint.importexport.service;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.util.unit.DataSize;
import org.springframework.validation.annotation.Validated;

/**
 * Import einer Sicherung (#94, ADR 0067).
 *
 * @param maxSize größte Datei; größere werden mit 413 abgelehnt, ohne sie ganz zu lesen
 * @param maxRecords höchstens so viele Datensätze in einer Datei (Schutz gegen künstlich aufgeblähte Dateien)
 */
@Validated
@ConfigurationProperties(prefix = "gymprint.import")
public record ImportProperties(@NotNull DataSize maxSize, @Min(1) int maxRecords) {}
