package app.gymprint.account.service;

import java.time.Instant;

/**
 * Stand der Einwilligung einer Person (#45): aktuelle Fassung, zuletzt bestätigte Fassung samt Zeitpunkt und ob die
 * App vor der weiteren Nutzung fragen muss. Ohne aktivierte Fassung ist {@code currentVersion} {@code null} und nichts
 * erforderlich.
 */
public record ConsentStatusDto(Integer currentVersion, Integer acceptedVersion, Instant acceptedAt, boolean required) {}
