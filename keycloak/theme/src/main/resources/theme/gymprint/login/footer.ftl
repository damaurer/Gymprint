<#-- Fußzeile unter der Karte (#47): vorgesehener Erweiterungspunkt von keycloak.v2, keine Seitenlogik. -->
<#-- Hinweis zur Einladung nur auf Anmeldung und Passwort-Seiten, nicht bei Passkey oder zweitem Faktor (ADR 0120). -->
<#macro content>
<#if !(pageId??) || !pageId?starts_with("webauthn") && !pageId?starts_with("login-otp") && !pageId?starts_with("login-config-totp")>
<p id="gp-invitation-only" class="gp-footer-hint">${msg("gpInvitationOnly")}</p>
</#if>
</#macro>
