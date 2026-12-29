# ADR 0017: Sitzung, Anmeldung und Abmeldung (Backend-for-Frontend)

- Status: Angenommen
- Beteiligte: Maurer, Claude
- Bezug: #42, docs/02 §3.1, FA-AUTH-09, ADR 0006 (Fehler, CSP), ADR 0015 (Realm)
- Ergänzt durch: ADR 0127 (native Apps mit Zugriffstoken, Refresh-Tokens gelten einmal)

## Kontext

Gymprint meldet über Keycloak an. Der Server ist vertraulicher OIDC-Client und hält die Tokens; der Browser bekommt nur ein Sitzungscookie (docs/02 §3.1). Bis #41 lag die Sitzung im Speicher des Servers, die Tokens ebenfalls (Vorgabe von Spring Boot). Ein Neustart oder Deployment meldete also alle ab, und eine Abmeldung in Keycloak erreichte Gymprint nicht.

## Entscheidung

**Sitzung in PostgreSQL:** Spring Session JDBC (`spring-boot-starter-session-jdbc`). Die Tabellen kommen aus Liquibase (`db/changelog/core/0003-http-session.yaml`, `initialize-schema: never`). Sie heißen `http_session` und `http_session_attributes`. Den Namen der Attributtabelle (`<tabelle>_attributes`, Mehrzahl) und die Spalten gibt Spring Session vor; das ist die einzige Abweichung von den Namensregeln aus ADR 0005.

**Tokens in der Sitzung:** `HttpSessionOAuth2AuthorizedClientRepository` statt des Speichers. Access-, Refresh- und ID-Token liegen damit serialisiert in `http_session_attributes` und überleben Neustarts. Ein Attribut, das nach einem Update nicht mehr deserialisierbar ist, gilt als fehlend: Die Person meldet sich neu an, statt einen Fehler 500 zu sehen (`springSessionConversionService`).

**Lebensdauer an Keycloak gekoppelt:** `TokenRefreshFilter` ruft vor jedem `/api`-Aufruf den `OAuth2AuthorizedClientManager` auf. Der erneuert das Access-Token eine Minute vor Ablauf mit dem Refresh-Token. Lehnt Keycloak ab (`invalid_grant`, die SSO-Sitzung ist beendet oder abgelaufen), endet die Gymprint-Sitzung und die App bekommt 401 als Problem Details. Ist Keycloak nur nicht erreichbar, trägt die eigene Sitzung weiter. Die Sitzung selbst gilt höchstens 30 Tage ohne Nutzung, das Cookie ebenso lange (`max-age`), passend zu „Angemeldet bleiben“ im Realm. Ohne „Angemeldet bleiben“ endet sie früher, weil Keycloak die SSO-Sitzung nach seiner Leerlaufzeit beendet.

**Cookie:** `SESSION`, `HttpOnly`, `SameSite=Lax`, `Secure` im Betrieb über `GYMPRINT_SECURE_COOKIES=true` (lokal über HTTP nicht).

**Abmelden:** Die App schickt ein Formular per POST an `/logout` mit dem CSRF-Token im Feld `_csrf`. Spring Security erwartet es dort maskiert wie `XorCsrfTokenRequestAttributeHandler` (Schutz gegen BREACH, `csrf.spa()`); die App maskiert es selbst (`core/auth/csrf.ts`). Der Server beendet die Sitzung und leitet zum RP-initiierten Logout von Keycloak weiter (`id_token_hint`, `post_logout_redirect_uri` = `/welcome`).

**Back-Channel-Logout:** Keycloak meldet beendete SSO-Sitzungen an `/logout/connect/back-channel/keycloak` (`oidcLogout().backChannel()`). Statt der Vorgabe von Spring Security (Sitzungsregister im Speicher und ein Aufruf von `/logout` an sich selbst) löscht `SessionBackChannelLogoutHandler` die passenden Sitzungen direkt über den Principal-Index von Spring Session (`principal_name` = `sub`, bei mitgeschickter `sid` nur diese SSO-Sitzung). Das Register im Speicher ersetzt `NoOpOidcSessionRegistry`. Lokal erreicht Keycloak die App über `host.docker.internal` (compose.yaml).

**Frontend:**
- `signedInGuard` auf dem Rahmen und dem Training: ohne Sitzung zur Willkommensseite.
- `guestGuard` auf `/welcome`: Angemeldete landen im Dashboard.
- Ohne Verbindung oder bei gestörtem Server (5xx) lassen beide die App mit den lokalen Daten weiterlaufen (offline zuerst); nur ein 401 auf `/api/account` gilt als „nicht angemeldet“.
- `unauthorizedInterceptor`: 401 auf einen API-Aufruf zeigt in der Statuszeile „Sitzung abgelaufen“ mit „Erneut anmelden“, auch wenn die App offline gestartet ist und die Person noch nicht laden konnte. Gelöscht wird nichts; gepufferte Daten gehen nach der erneuten Anmeldung hinaus.
- Das CSRF-Token liegt nach jedem Laden der Person zusätzlich in IndexedDB (`gymprint-session`), weil der Service Worker keine Cookies lesen kann (#126).

## Alternativen

- **Sitzung im Speicher, sticky:** einfacher, aber jeder Neustart meldet alle ab, und der Back-Channel-Logout funktioniert nur auf der Instanz mit der Sitzung.
- **Redis für Sitzungen:** ein weiterer Dienst im Betrieb ohne Vorteil bei unserer Last; PostgreSQL ist ohnehin da.
- **Tokens im Browser (SPA als öffentlicher Client):** widerspricht docs/02 §3.1 (keine Tokens im Browser-Speicher).
- **Abmelden per `fetch` mit Header:** Die Weiterleitung zu Keycloak ist dann ein Cross-Origin-Redirect, den `fetch` nicht folgen darf; der Server müsste die Logout-URL als JSON liefern. Das Formular ist einfacher und funktioniert ohne Sonderfall.
- **Back-Channel mit Standardhandler:** braucht das Register im Speicher (geht beim Neustart verloren) und einen HTTP-Aufruf an sich selbst hinter dem Reverse Proxy.

## Folgen

- Gespeicherte Sitzungen hängen an den serialisierten Klassen von Spring Security. Ein Update, das die Serialisierung bricht, meldet alle einmal ab (ohne Fehler).
- Jeder API-Aufruf liest die Sitzung aus PostgreSQL; abgelaufene Sitzungen räumt Spring Session jede Minute auf (Index auf `expiry_time`).
- Der Reverse Proxy muss Keycloak den Pfad `/logout/connect/back-channel/keycloak` intern erreichen lassen (`GYMPRINT_BACKCHANNEL_URL`, docs/betrieb/keycloak.md).
