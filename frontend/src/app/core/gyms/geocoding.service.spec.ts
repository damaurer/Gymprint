import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { firstValueFrom } from 'rxjs';

import { GeoAddress, GeocodingService, streetAddress } from './geocoding.service';

const ADDRESS: GeoAddress = {
  label: 'Schönhauser Allee 80, 10439 Berlin, Deutschland',
  name: null,
  street: 'Schönhauser Allee',
  houseNumber: '80',
  postalCode: '10439',
  city: 'Berlin',
  country: 'DE',
  latitude: 52.5412,
  longitude: 13.412,
  type: 'house',
};

describe('GeocodingService', () => {
  function setup() {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    return {
      service: TestBed.inject(GeocodingService),
      backend: TestBed.inject(HttpTestingController),
    };
  }

  it('sends the search text without a location in the body, never in the URL', async () => {
    const { service, backend } = setup();
    const result = firstValueFrom(service.suggest('Schönhauser'));
    const request = backend.expectOne('/api/geo/suggest');
    expect(request.request.urlWithParams).toBe('/api/geo/suggest');
    expect(request.request.body).toEqual({ query: 'Schönhauser' });
    request.flush({ suggestions: [ADDRESS] });
    expect(await result).toEqual([ADDRESS]);
  });

  it('turns a location into an address', async () => {
    const { service, backend } = setup();
    const result = service.reverse({ latitude: 52.54121, longitude: 13.41201 });
    const request = backend.expectOne('/api/geo/reverse');
    expect(request.request.body).toEqual({ latitude: 52.54121, longitude: 13.41201 });
    request.flush({ address: ADDRESS });
    expect(await result).toEqual(ADDRESS);
    expect(streetAddress(ADDRESS)).toBe('Schönhauser Allee 80');
    expect(streetAddress({ ...ADDRESS, houseNumber: null })).toBe('Schönhauser Allee');
    expect(streetAddress({ ...ADDRESS, street: null })).toBeNull();
  });
});
