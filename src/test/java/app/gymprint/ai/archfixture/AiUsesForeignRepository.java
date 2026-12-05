package app.gymprint.ai.archfixture;

import app.gymprint.example.repository.ExampleNoteRepository;

/** Gegenprobe für ArchitectureRules: ai greift auf das Repository eines anderen Moduls zu (Verstoß). */
public class AiUsesForeignRepository {

    ExampleNoteRepository repository;
}
