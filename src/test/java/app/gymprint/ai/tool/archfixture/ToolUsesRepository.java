package app.gymprint.ai.tool.archfixture;

import app.gymprint.ai.repository.AiOwnRepositoryFixture;

/** Gegenprobe für ArchitectureRules: ein Werkzeug greift direkt auf ein Repository zu (verboten, #99). */
public class ToolUsesRepository {

    AiOwnRepositoryFixture repository;
}
