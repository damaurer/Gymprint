<#-- Rahmen aller HTML-E-Mails (#47, ADR 0022). Nur Layout, die Inhalte kommen unverändert aus base.
     E-Mail-Programme kennen keine CSS-Variablen: Die Farben entsprechen den hellen Tokens aus
     frontend/src/styles/tokens.scss (ground, surface, text, text-secondary, action, on-action, outline). -->
<#macro emailLayout>
<!DOCTYPE html>
<html lang="${locale.language}" dir="${(ltr)?then('ltr','rtl')}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<title>Gymprint</title>
<style>
  .gp-content p { margin: 0 0 16px; }
  .gp-content a { display: inline-block; padding: 14px 24px; border-radius: 16px; background: #00b8d4; color: #001318 !important; font-weight: 700; text-decoration: none; }
  .gp-content strong { color: #0b1020; }
</style>
</head>
<body style="margin:0;padding:0;background:#f3f5fa;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f3f5fa;">
  <tr>
    <td align="center" style="padding:24px 16px;">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;">
        <tr>
          <td style="padding:0 0 16px;font-family:'Space Grotesk',Inter,Arial,sans-serif;font-size:19px;font-weight:700;letter-spacing:.16em;color:#0b1020;">
            GYMPRINT
          </td>
        </tr>
        <tr>
          <td class="gp-content" style="padding:28px 24px;border:1px solid rgba(11,16,32,.14);border-radius:24px;background:#ffffff;font-family:Inter,Arial,sans-serif;font-size:16px;line-height:1.5;color:#3a4459;">
            <#nested>
          </td>
        </tr>
        <tr>
          <td style="padding:16px 8px 0;font-family:Inter,Arial,sans-serif;font-size:13px;line-height:1.45;color:#566179;">
            ${msg("gpEmailFooter")}
          </td>
        </tr>
      </table>
    </td>
  </tr>
</table>
</body>
</html>
</#macro>
