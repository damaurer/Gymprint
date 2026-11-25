package app.gymprint.admin.service;

import java.util.List;
import org.springframework.stereotype.Service;

/** Sammelt die angemeldeten Bereiche samt offenen Punkten (Prüflisten-Zähler, #44). */
@Service
public class AdminOverviewService {

    private final List<AdminArea> areas;

    public AdminOverviewService(List<AdminArea> areas) {
        this.areas = List.copyOf(areas);
    }

    public List<AreaDto> areas() {
        return areas.stream().map(area -> new AreaDto(area.key(), area.openItems())).toList();
    }

    public long openItems() {
        return areas.stream().mapToLong(AdminArea::openItems).sum();
    }

    /** Bereich mit Zahl der offenen Punkte. */
    public record AreaDto(String key, long openItems) {}
}
