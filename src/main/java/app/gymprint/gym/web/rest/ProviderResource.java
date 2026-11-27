package app.gymprint.gym.web.rest;

import app.gymprint.gym.service.GymDtos.ProviderDto;
import app.gymprint.gym.service.GymService;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Size;
import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Anbietersuche (#80, FA-GYM-17): aktive Anbieter nach Namen, ähnlichste zuerst. */
@RestController
@RequestMapping("/api/providers")
public class ProviderResource {

    private final GymService gyms;

    public ProviderResource(GymService gyms) {
        this.gyms = gyms;
    }

    public record ProvidersDto(List<ProviderDto> items) {}

    @GetMapping
    @RateLimited(name = "gym-search", key = RateLimitKey.USER)
    public ProvidersDto search(@RequestParam(required = false) @Size(max = 100) String q, @RequestParam(defaultValue = "20") @Min(1) @Max(50) int limit) {
        return new ProvidersDto(gyms.providers(q, limit));
    }
}
