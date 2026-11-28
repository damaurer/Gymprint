package app.gymprint.notification;

import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.Executors;

/**
 * Simulierter Push-Dienst für {@link PushIT} (#91) und die Mitteilungen der Kontrahenten (#118): nimmt Zustellungen unter {@code /push/<name>} an, merkt sich Köpfe
 * und Rumpf und antwortet je Endpoint mit einer vorgegebenen Folge von Status (danach 201).
 */
public final class FakePushService implements AutoCloseable {

    public record Received(String path, Map<String, List<String>> headers, byte[] body) {
        public String header(String name) {
            return headers.entrySet().stream().filter(e -> e.getKey().equalsIgnoreCase(name)).map(e -> e.getValue().getFirst()).findFirst().orElse(null);
        }
    }

    public record Answer(int status, String retryAfter) {}

    private final HttpServer server;
    private final List<Received> received = new CopyOnWriteArrayList<>();
    private final Map<String, Deque<Answer>> answers = new ConcurrentHashMap<>();

    public FakePushService() throws IOException {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.setExecutor(Executors.newVirtualThreadPerTaskExecutor());
        server.createContext("/push/", exchange -> {
            String path = exchange.getRequestURI().getPath();
            received.add(new Received(path, Map.copyOf(exchange.getRequestHeaders()), exchange.getRequestBody().readAllBytes()));
            Deque<Answer> queue = answers.get(path);
            Answer answer = queue == null ? null : queue.poll();
            int status = answer == null ? 201 : answer.status();
            if (answer != null && answer.retryAfter() != null) {
                exchange.getResponseHeaders().add("Retry-After", answer.retryAfter());
            }
            exchange.sendResponseHeaders(status, -1);
            exchange.close();
        });
        server.start();
    }

    public String endpoint(String name) {
        return "http://127.0.0.1:" + server.getAddress().getPort() + "/push/" + name;
    }

    /** Die nächsten Antworten für diesen Endpoint, danach wieder 201. */
    public void answer(String name, Answer... sequence) {
        answers.computeIfAbsent("/push/" + name, key -> new ArrayDeque<>()).addAll(List.of(sequence));
    }

    public List<Received> receivedFor(String name) {
        return received.stream().filter(r -> r.path().equals("/push/" + name)).toList();
    }

    @Override
    public void close() {
        server.stop(0);
    }
}
