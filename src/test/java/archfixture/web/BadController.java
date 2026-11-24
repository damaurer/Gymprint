package archfixture.web;

import archfixture.repository.BadRepository;

/** Absichtlicher Verstoß: Controller greift auf ein Repository zu (nur für ArchitectureRulesDetectViolationsTest). */
public class BadController {

    private final BadRepository repository;

    public BadController(BadRepository repository) {
        this.repository = repository;
    }

    public long count() {
        return repository.count();
    }
}
