package app.gymprint.ai.domain;

import app.gymprint.exercise.domain.WireValue;

/**
 * Status eines Agentenlaufs (#98, docs/02 §3.7.1). Aktiv sind {@link #QUEUED} und {@link #RUNNING}; je Person
 * höchstens einer (Index {@code ux_agent_run_owner_id_active}).
 */
public enum AgentRunStatus implements WireValue {
    QUEUED,
    RUNNING,
    DONE,
    ERROR,
    CANCELLED,
}
