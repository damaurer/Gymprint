package app.gymprint.ai.web.rest;

import app.gymprint.ai.service.RunEvent;
import app.gymprint.ai.service.RunSubscriber;
import java.io.IOException;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;
import tools.jackson.databind.json.JsonMapper;

/**
 * Eine SSE-Verbindung zu einem Lauf (#98). Ein eigener virtueller Thread schreibt aus einem begrenzten Puffer, damit ein
 * langsamer Client den Lauf nie aufhält; läuft der Puffer über, endet die Verbindung, und der Client verbindet neu
 * (erhält dann den gespeicherten Stand).
 */
final class SseRunSubscriber implements RunSubscriber {

    static final int BUFFER = 2_000;
    private static final Object HEARTBEAT = new Object();
    private static final Object COMPLETE = new Object();

    private final SseEmitter emitter;
    private final JsonMapper json;
    private final boolean admin;
    private final BlockingQueue<Object> outbox = new LinkedBlockingQueue<>(BUFFER);
    private volatile boolean open = true;
    private final Thread writer;

    SseRunSubscriber(SseEmitter emitter, JsonMapper json, boolean admin) {
        this.emitter = emitter;
        this.json = json;
        this.admin = admin;
        this.writer = Thread.ofVirtual().name("gp-agent-run-sse").start(this::write);
    }

    @Override
    public boolean offer(RunEvent event) {
        return enqueue(event);
    }

    @Override
    public boolean heartbeat() {
        return enqueue(HEARTBEAT);
    }

    @Override
    public void complete() {
        if (!outbox.offer(COMPLETE)) {
            close();
        }
    }

    @Override
    public boolean connected() {
        return open;
    }

    @Override
    public boolean admin() {
        return admin;
    }

    /** Die Verbindung ist zu (Client weg, Zeitlimit, Fehler). */
    void close() {
        open = false;
        writer.interrupt();
    }

    private boolean enqueue(Object item) {
        if (!open) {
            return false;
        }
        if (!outbox.offer(item)) {
            close();
            emitter.complete();
            return false;
        }
        return true;
    }

    private void write() {
        try {
            while (open) {
                Object item = outbox.take();
                if (item == COMPLETE) {
                    open = false;
                    emitter.complete();
                    return;
                }
                if (item == HEARTBEAT) {
                    emitter.send(SseEmitter.event().comment("heartbeat"));
                    continue;
                }
                RunEvent event = (RunEvent) item;
                emitter.send(SseEmitter.event().id(Long.toString(event.id())).name(event.type()).data(json.writeValueAsString(event.data())));
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } catch (IOException | IllegalStateException e) {
            // Client getrennt: der Lauf geht weiter
            open = false;
        }
    }
}
