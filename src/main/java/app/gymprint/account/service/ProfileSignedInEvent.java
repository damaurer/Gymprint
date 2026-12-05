package app.gymprint.account.service;

import java.util.UUID;

/**
 * Eine Person hat sich angemeldet und ihr Profil ist abgeglichen (#43). Läuft synchron in der Transaktion des
 * Abgleichs, z. B. nimmt #46 damit die Einladung an.
 *
 * @param profileId Profil-ID (Eigentümer)
 * @param keycloakSubject Benutzer-ID in Keycloak
 */
public record ProfileSignedInEvent(UUID profileId, String keycloakSubject) {}
