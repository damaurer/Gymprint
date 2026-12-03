package app.gymprint.net;

import java.net.Proxy;
import java.net.ProxySelector;
import java.net.URI;
import java.util.List;
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;

/**
 * Einziger Weg zu HTTP-Clients (#123, ADR 0096). In der Produktion hat Gymprint keinen direkten Weg ins Internet,
 * sondern nur den ausgehenden Proxy mit Domain-Freigabe ({@code -Dhttps.proxyHost}, deploy/egress). Externe Clients
 * bekommen {@link ProxySelector#getDefault()} ausdrücklich (auch die Vorgabe des JDK), damit kein Client für ein externes
 * Ziel den Proxy mit {@code NO_PROXY} oder einem eigenen Selector umgeht.
 *
 * <p>Clients für Ziele im internen Netz (Photon) nehmen {@link #internal()}; ArchUnit verbietet, Clients anders zu
 * bauen ({@code OUTBOUND_HTTP_ONLY_THROUGH_OUTBOUND_HTTP}).
 */
public final class OutboundHttp {

    private OutboundHttp() {}

    /** Client für Ziele im Internet: über den ausgehenden Proxy, sofern {@code https.proxyHost} gesetzt ist. */
    public static HttpClient.Builder external() {
        return HttpClient.newBuilder().proxy(ProxySelector.getDefault());
    }

    /**
     * Proxy für ein Ziel im Internet, für Clients, die keinen JDK-{@link HttpClient} nehmen (das Anthropic-SDK baut
     * OkHttp, #252): dieselbe Wahl wie {@link #external()}, ohne Proxy-Einstellung {@link Proxy#NO_PROXY}.
     */
    public static Proxy externalProxy(URI target) {
        ProxySelector selector = ProxySelector.getDefault();
        List<Proxy> proxies = selector == null ? List.of() : selector.select(target);
        return proxies.isEmpty() ? Proxy.NO_PROXY : proxies.getFirst();
    }

    /** Client für Dienste im internen Netz, nie über den Proxy (der sie nicht freigibt). */
    public static HttpClient.Builder internal() {
        return HttpClient.newBuilder().proxy(HttpClient.Builder.NO_PROXY);
    }

    /** {@link JdkClientHttpRequestFactory} für {@code RestClient} mit Zielen im Internet. */
    public static JdkClientHttpRequestFactory externalRequests(Duration connectTimeout, Duration readTimeout) {
        JdkClientHttpRequestFactory requests = new JdkClientHttpRequestFactory(external().connectTimeout(connectTimeout).build());
        requests.setReadTimeout(readTimeout);
        return requests;
    }
}
