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

    /** Je Schlüssel ein Eintrag; melden mehrere Module denselben Bereich (Prüfliste: Übungen und Geräte, #90), zählt die Summe. */
    public List<AreaDto> areas() {
        java.util.Map<String, Long> open = new java.util.LinkedHashMap<>();
        areas.forEach(area -> open.merge(area.key(), area.openItems(), Long::sum));
        return open.entrySet().stream().map(entry -> new AreaDto(entry.getKey(), entry.getValue())).toList();
    }

    public long openItems() {
        return areas.stream().mapToLong(AdminArea::openItems).sum();
    }

    /** Bereich mit Zahl der offenen Punkte. */
    public record AreaDto(String key, long openItems) {}
}
