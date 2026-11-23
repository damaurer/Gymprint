package app.gymprint.security;

/** Rollen aus Keycloak (Realm-Rollen, im Claim {@code roles}). */
public final class AuthoritiesConstants {

    public static final String ADMIN = "ROLE_ADMIN";
    public static final String USER = "ROLE_USER";

    private AuthoritiesConstants() {}
}
