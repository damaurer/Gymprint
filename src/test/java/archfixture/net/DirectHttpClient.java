package archfixture.net;

import java.net.http.HttpClient;
import org.springframework.http.client.JdkClientHttpRequestFactory;

/** Verstoß gegen OUTBOUND_HTTP_ONLY_THROUGH_OUTBOUND_HTTP: Clients ohne den ausgehenden Proxy. */
public class DirectHttpClient {

    HttpClient client() {
        return HttpClient.newBuilder().build();
    }

    JdkClientHttpRequestFactory requests() {
        return new JdkClientHttpRequestFactory();
    }
}
