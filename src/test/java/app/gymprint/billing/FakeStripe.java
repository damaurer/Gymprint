package app.gymprint.billing;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Simulierte Stripe-API für {@link BillingIT} (#255): beantwortet die Aufrufe von {@code StripeClient}, merkt sich jede
 * Anfrage (Methode, Pfad, Formular, Kopfzeilen) und zählt Meter-Events wie Stripe nur einmal je {@code identifier}.
 */
public final class FakeStripe implements AutoCloseable {

    public record Call(String method, String path, Map<String, String> form, String idempotencyKey, String authorization, String version) {}

    private final HttpServer server;
    private final List<Call> calls = new CopyOnWriteArrayList<>();
    private final AtomicInteger ids = new AtomicInteger();
    private final Deque<Integer> failures = new ArrayDeque<>();
    private volatile String paymentMethodType = "card";
    private volatile long paymentFee = 0;

    public FakeStripe() throws IOException {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.setExecutor(Executors.newVirtualThreadPerTaskExecutor());
        server.createContext("/v1/", this::handle);
        server.start();
    }

    public String url() {
        return "http://127.0.0.1:" + server.getAddress().getPort();
    }

    /** Art des Standard-Zahlungsmittels des Kunden ({@code card}, {@code sepa_debit}, {@code paypal}). */
    public void paymentMethodType(String type) {
        this.paymentMethodType = type;
    }

    /** Gebühr in Cent, die die Balance Transaction der nächsten bezahlten Rechnung meldet. */
    public void paymentFee(long cents) {
        this.paymentFee = cents;
    }

    /** Die nächste Anfrage scheitert mit diesem Status. */
    public synchronized void failNext(int status) {
        failures.add(status);
    }

    public List<Call> calls() {
        return List.copyOf(calls);
    }

    public List<Call> calls(String method, String pathPrefix) {
        return calls.stream().filter(c -> c.method().equals(method) && c.path().startsWith(pathPrefix)).toList();
    }

    /** Meter-Events je Kunde, wie Stripe sie zählt: je {@code identifier} einmal. */
    public Map<String, String> meterEvents() {
        Map<String, String> byIdentifier = new LinkedHashMap<>();
        for (Call call : calls("POST", "/v1/billing/meter_events")) {
            byIdentifier.putIfAbsent(call.form().get("identifier"), call.form().get("payload[value]"));
        }
        return byIdentifier;
    }

    public void reset() {
        calls.clear();
        paymentMethodType = "card";
        paymentFee = 0;
        synchronized (this) {
            failures.clear();
        }
    }

    private void handle(HttpExchange exchange) throws IOException {
        String method = exchange.getRequestMethod();
        String path = exchange.getRequestURI().getPath();
        String body = new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8);
        Map<String, String> form = parse(body);
        form.putAll(parse(exchange.getRequestURI().getRawQuery()));
        calls.add(
            new Call(
                method,
                path,
                form,
                exchange.getRequestHeaders().getFirst("Idempotency-Key"),
                exchange.getRequestHeaders().getFirst("Authorization"),
                exchange.getRequestHeaders().getFirst("Stripe-Version")
            )
        );
        Integer failure;
        synchronized (this) {
            failure = failures.poll();
        }
        if (failure != null) {
            respond(exchange, failure, "{\"error\":{\"message\":\"simuliert\"}}");
            return;
        }
        String answer;
        if (method.equals("POST") && path.equals("/v1/customers")) {
            answer = "{\"id\":\"cus_" + ids.incrementAndGet() + "\"}";
        } else if (method.equals("GET") && path.startsWith("/v1/customers/")) {
            answer = "{\"invoice_settings\":{\"default_payment_method\":{\"id\":\"pm_1\",\"type\":\"" + paymentMethodType + "\"}}}";
        } else if (path.equals("/v1/checkout/sessions")) {
            answer = "{\"id\":\"cs_1\",\"url\":\"https://checkout.stripe.test/c/1\"}";
        } else if (path.equals("/v1/billing_portal/sessions")) {
            answer = "{\"url\":\"https://billing.stripe.test/p/1\"}";
        } else if (path.startsWith("/v1/setup_intents/")) {
            answer = "{\"payment_method\":\"pm_1\"}";
        } else if (method.equals("POST") && path.equals("/v1/subscriptions")) {
            answer = "{\"id\":\"sub_" + ids.incrementAndGet() + "\",\"status\":\"active\"}";
        } else if (path.startsWith("/v1/invoices/")) {
            answer = "{\"payments\":{\"data\":[{\"status\":\"paid\",\"payment\":{\"type\":\"payment_intent\",\"payment_intent\":\"pi_1\"}}]}}";
        } else if (path.startsWith("/v1/payment_intents/")) {
            answer = "{\"latest_charge\":{\"balance_transaction\":{\"fee\":" + paymentFee + "}}}";
        } else {
            answer = "{}";
        }
        respond(exchange, 200, answer);
    }

    private static void respond(HttpExchange exchange, int status, String json) throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().add("Content-Type", "application/json");
        exchange.sendResponseHeaders(status, bytes.length);
        exchange.getResponseBody().write(bytes);
        exchange.close();
    }

    private static Map<String, String> parse(String query) {
        Map<String, String> form = new LinkedHashMap<>();
        if (query == null || query.isBlank()) {
            return form;
        }
        for (String pair : query.split("&")) {
            int eq = pair.indexOf('=');
            String key = URLDecoder.decode(eq < 0 ? pair : pair.substring(0, eq), StandardCharsets.UTF_8);
            String value = eq < 0 ? "" : URLDecoder.decode(pair.substring(eq + 1), StandardCharsets.UTF_8);
            form.put(key, value);
        }
        return form;
    }

    @Override
    public void close() {
        server.stop(0);
    }
}
