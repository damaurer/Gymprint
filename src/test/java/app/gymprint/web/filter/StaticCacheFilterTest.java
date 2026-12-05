package app.gymprint.web.filter;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.mock.web.MockHttpServletRequest;

class StaticCacheFilterTest {

    @ParameterizedTest
    @CsvSource(
        nullValues = "-",
        value = {
            "GET, /main-XI23RQDE.js, immutable",
            "GET, /chunk-B2IMc-d-.js, immutable",
            "HEAD, /styles-2RTSSSBF.css, immutable",
            "GET, /media/inter-AbCdEf12.woff2, immutable",
            "GET, /sw.js, revalidate",
            "GET, /manifest.webmanifest, revalidate",
            "GET, /fonts/inter-latin-wght-normal.woff2, revalidate",
            "GET, /i18n/settings/de.json, revalidate",
            "GET, /icons/sprite.svg, revalidate",
            "GET, /plans, -",
            "GET, /api/account, -",
            "GET, /api/export-ABCDEFGH.js, -",
            "POST, /main-XI23RQDE.js, -",
        }
    )
    void choosesCacheControlPerFile(String method, String path, String expected) {
        String value = StaticCacheFilter.cacheControl(new MockHttpServletRequest(method, path));
        String kind = value == null ? null : value.equals(StaticCacheFilter.IMMUTABLE) ? "immutable" : "revalidate";
        assertThat(kind).isEqualTo(expected);
    }

    @Test
    void hashedFilesLiveForAYear() {
        assertThat(StaticCacheFilter.IMMUTABLE).isEqualTo("max-age=31536000, public, immutable");
        assertThat(StaticCacheFilter.REVALIDATE).isEqualTo("no-cache");
    }
}
