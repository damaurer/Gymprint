package app.gymprint.gym.web.rest;

import app.gymprint.gym.service.catalog.EquipmentCatalogService;
import app.gymprint.gym.service.catalog.EquipmentCatalogService.CatalogDto;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import java.util.List;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

/**
 * Spiegel des Gerätekatalogs für den Client (#132, ADR 0104): aktive Gerätetypen und ihre globale Zuordnung, damit
 * Erfassen und Ausführbarkeit offline gehen. {@code ETag} = Revision des Katalogs; {@code If-None-Match} mit der
 * aktuellen ergibt 304. Enthält nur Daten für alle, nichts Personenbezogenes.
 */
@RestController
public class EquipmentCatalogResource {

    private final EquipmentCatalogService catalog;

    public EquipmentCatalogResource(EquipmentCatalogService catalog) {
        this.catalog = catalog;
    }

    @RateLimited(name = "equipment-catalog", key = RateLimitKey.USER)
    @GetMapping("/api/equipment-catalog")
    public ResponseEntity<CatalogDto> catalog(@RequestHeader(name = HttpHeaders.IF_NONE_MATCH, required = false) String ifNoneMatch) {
        String etag = "\"catalog-" + catalog.revision() + "\"";
        if (ifNoneMatch != null && List.of(ifNoneMatch.split("\\s*,\\s*")).contains(etag)) {
            return ResponseEntity.status(HttpStatus.NOT_MODIFIED).eTag(etag).cacheControl(CacheControl.noCache()).build();
        }
        CatalogDto body = catalog.catalog();
        return ResponseEntity.ok().eTag("\"catalog-" + body.revision() + "\"").cacheControl(CacheControl.noCache()).body(body);
    }
}
