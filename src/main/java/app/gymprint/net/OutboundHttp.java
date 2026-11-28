package app.gymprint.net;

import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;

/**
 * Einziger Weg zu HTTP-Clients (#123, ADR 0096). In der Produktion hat Gymprint keinen direkten Weg ins Internet,
 * sondern nur den ausgehenden Proxy mit Domain-Freigabe ({@code -Dhttps.proxyHost}, deploy/egress). Der
 * {@link HttpClient} des JDK nimmt den Proxy aus den Systemeigenschaften aber nur, wenn er ausdrücklich
 * {@link ProxySelector#getDefault()} bekommt; ohne Angabe ginge er direkt und scheiterte im internen Netz.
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
