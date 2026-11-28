package app.gymprint.ai.tool;

import app.gymprint.ai.service.ProgramProposals;
import app.gymprint.program.service.ProgramProposalService;
import app.gymprint.program.service.ProgramService;
import app.gymprint.web.rest.errors.GymprintException;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

/**
 * {@code request_program_proposal} (#107, docs/02 §3.7.9): fordert im Hintergrund einen Vorschlag für ein
 * Wochenprogramm an (neu oder als neue Fassung des aktiven Programms). Das Ergebnis kommt nicht in diesem Lauf: Die
 * Person sieht es im Programm-Bildschirm. Chip „Programmvorschlag angefordert“, Ziel {@code /program}.
 */
@Component
@Order(92)
class RequestProgramProposalTool implements CoachTool {

    private static final String SCHEMA = ToolSchema.object()
        .string("wish", "Optional: what the user wants changed or wishes for the program, in the user's words (max. 500 characters).")
        .string("gym", "Optional gym reference from an earlier result; default is the user's fixed gym or most used location.")
        .toJson();

    private final ProgramProposals proposals;
    private final ProgramService programs;

    RequestProgramProposalTool(ProgramProposals proposals, ProgramService programs) {
        this.proposals = proposals;
        this.programs = programs;
    }

    @Override
    public String name() {
        return "request_program_proposal";
    }

    @Override
    public String description() {
        return (
            "Requests a proposal for a weekly training PROGRAM (several training days) based on the profile, gym and history. " +
            "Use it when the user asks for a program or wants the program reworked. It runs in the background; the user reviews the proposal in the program screen."
        );
    }

    @Override
    public String inputSchema() {
        return SCHEMA;
    }

    @Override
    public ToolResult call(ToolRequest request) {
        Optional<String> wish = request.arguments().text("wish", 500);
        Optional<UUID> gymRef = request.arguments().reference("gym");
        ProgramProposalService.GymRequest gym = gymRef.map(id -> new ProgramProposalService.GymRequest(id, false)).orElse(ProgramProposalService.GymRequest.DEFAULT);
        ProgramProposalService.Started started;
        try {
            // ohne Programm erstmalig (wie im Programm-Bildschirm), sonst eine Anforderung zum bestehenden Programm
            ProgramProposalService.Trigger trigger = programs.active(request.ownerId()).isPresent()
                ? ProgramProposalService.Trigger.MANUAL
                : ProgramProposalService.Trigger.INITIAL;
            started = proposals.request(request.ownerId(), trigger, gym, wish.map(request.run()::restoreText).orElse(null));
        } catch (app.gymprint.web.rest.errors.NotFoundException e) {
            return ToolResult.error("unknown_reference", "Use only references from this conversation.");
        } catch (GymprintException e) {
            if (!"error.program.proposalLimit".equals(e.getErrorKey())) {
                return ToolResult.error("unavailable", "Program proposals are not available right now.");
            }
            return ToolResult.error("limit_reached", "No further program proposal can be requested today. Tell the user to try again tomorrow.");
        }
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("outcome", started.created() ? "requested" : "running");
        body.put("status", "generating");
        body.put(
            "next",
            started.created()
                ? "Tell the user briefly that the proposal is being created and will appear in the program screen. Do not describe a program yourself."
                : "A proposal is already being created. Tell the user it will appear in the program screen shortly."
        );
        return ToolResult.ok(body);
    }
}
