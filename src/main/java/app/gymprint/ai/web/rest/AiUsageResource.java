package app.gymprint.ai.web.rest;

import app.gymprint.ai.service.AiCostService;
import app.gymprint.account.service.CurrentUserService;
import java.time.YearMonth;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * „Verbrauch“ der eigenen Person (#254, ADR 0110, FA-AI-19): KI-Kosten beim Anbieter je Monat und Art und das heutige
 * Tageskontingent. Nur die eigenen Werte (Eigentümer aus dem Sicherheitskontext, kein Personen-Parameter); Monate als
 * {@code YYYY-MM}, ohne Angabe die letzten sechs bis heute.
 */
@RestController
public class AiUsageResource {

    private final AiCostService costs;
    private final CurrentUserService currentUser;

    public AiUsageResource(AiCostService costs, CurrentUserService currentUser) {
        this.costs = costs;
        this.currentUser = currentUser;
    }

    @GetMapping("/api/ai/usage")
    public AiCostService.Overview usage(@RequestParam(required = false) YearMonth from, @RequestParam(required = false) YearMonth to) {
        return costs.overview(currentUser.ownerId(), from, to);
    }
}
