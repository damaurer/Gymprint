package app.gymprint.mobile;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import app.gymprint.mobile.web.rest.WellKnownResource;
import app.gymprint.web.rest.errors.NotFoundException;
import java.util.List;
import org.junit.jupiter.api.Test;

/** Ohne veröffentlichte App bestätigt die Domain keine App (native Apps). */
class WellKnownResourceTest {

    @Test
    void withoutFingerprintsOrAppIdsBothFilesAreMissing() {
        var resource = new WellKnownResource(new MobileAppProperties(new MobileAppProperties.Android("app.gymprint", List.of(" ", "")), null));

        assertThatThrownBy(resource::assetLinks).isInstanceOf(NotFoundException.class);
        assertThatThrownBy(resource::appleAppSiteAssociation).isInstanceOf(NotFoundException.class);
    }

    @Test
    void withoutPackageNameThereAreNoAssetLinks() {
        var resource = new WellKnownResource(new MobileAppProperties(new MobileAppProperties.Android("", List.of("AA:BB")), new MobileAppProperties.Ios(List.of("T.app"))));

        assertThatThrownBy(resource::assetLinks).isInstanceOf(NotFoundException.class);
        assertThat(resource.appleAppSiteAssociation().getStatusCode().is2xxSuccessful()).isTrue();
    }
}
