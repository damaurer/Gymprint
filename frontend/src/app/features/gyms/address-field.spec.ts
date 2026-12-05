import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen } from '@testing-library/angular';

import type { GeoAddress } from '../../core/gyms/geocoding.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { AddressField, SUGGEST_DEBOUNCE_MS, SUGGEST_PAUSE_MS } from './address-field';

const STUDIO: GeoAddress = {
  label: 'Kraftwerk Fitness, Hohenzollernring 2, 50672 Köln, Deutschland',
  name: 'Kraftwerk Fitness',
  street: 'Hohenzollernring',
  houseNumber: '2',
  postalCode: '50672',
  city: 'Köln',
  country: 'DE',
  latitude: 50.9381,
  longitude: 6.9395,
  type: 'house',
};

const STREET: GeoAddress = {
  ...STUDIO,
  label: 'Hohenzollernring, 50672 Köln, Deutschland',
  name: null,
  houseNumber: null,
  latitude: 50.94,
  longitude: 6.94,
  type: 'street',
};

describe('AddressField', () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  async function setup(near: { latitude: number; longitude: number } | null = null) {
    const picked: GeoAddress[] = [];
    const result = await render(AddressField, {
      inputs: { label: 'Adresse', near },
      providers: [provideHttpClient(), provideHttpClientTesting(), provideTestTranslations()],
    });
    result.fixture.componentInstance.picked.subscribe((address) => picked.push(address));
    const backend = TestBed.inject(HttpTestingController);
    const field = screen.getByRole('combobox', { name: 'Adresse' });
    return { ...result, picked, backend, field };
  }

  async function type(field: HTMLElement, text: string, wait = SUGGEST_DEBOUNCE_MS) {
    fireEvent.input(field, { target: { value: text } });
    await vi.advanceTimersByTimeAsync(wait);
  }

  it('asks the server from three characters, debounced, with the rounded location in the body', async () => {
    const { field, backend, fixture } = await setup({ latitude: 50.93812, longitude: 6.93954 });

    await type(field, 'Ho');
    backend.expectNone('/api/geo/suggest');

    await type(field, 'Hoh', 100);
    await type(field, 'Hohe', 100);
    backend.expectNone('/api/geo/suggest');
    await vi.advanceTimersByTimeAsync(SUGGEST_DEBOUNCE_MS);

    const request = backend.expectOne('/api/geo/suggest');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({ query: 'Hohe', latitude: 50.94, longitude: 6.94 });
    request.flush({ suggestions: [STUDIO, STREET] });
    fixture.detectChanges();

    const options = screen.getAllByRole('option');
    expect(options.map((option) => option.textContent?.replace(/\s+/g, ' ').trim())).toEqual([
      'Kraftwerk Fitness, Hohenzollernring 2, 50672 Köln',
      'Hohenzollernring, 50672 Köln',
    ]);
    expect(field.getAttribute('aria-expanded')).toBe('true');
    expect(screen.getByText('© OpenStreetMap-Mitwirkende')).toBeTruthy();
    expect(screen.getByText('2 Vorschläge verfügbar. Mit den Pfeiltasten auswählen.')).toBeTruthy();
    vi.useRealTimers();
    await expectNoA11yViolations(fixture.nativeElement);
  });

  it('cancels an outdated request when the input changes', async () => {
    const { field, backend } = await setup();
    await type(field, 'Hohenz');
    const first = backend.expectOne('/api/geo/suggest');
    await type(field, 'Hohenzollernring 2');
    expect(first.cancelled).toBe(true);
    backend.expectOne('/api/geo/suggest').flush({ suggestions: [STUDIO] });
  });

  it('shows no late answer once the text is shorter than three characters', async () => {
    const { field, backend, fixture } = await setup();

    await type(field, 'Hohenzollernring');
    const request = backend.expectOne('/api/geo/suggest');
    await type(field, 'Ho', 0);
    request.flush({ suggestions: [STUDIO] });
    fixture.detectChanges();
    expect(screen.queryByRole('listbox')).toBeNull();
    await vi.advanceTimersByTimeAsync(SUGGEST_DEBOUNCE_MS);
    backend.expectNone('/api/geo/suggest');
    expect(screen.queryByRole('listbox')).toBeNull();
  });

  it('chooses with the arrow keys, takes over with Enter and closes with Escape', async () => {
    const { field, backend, fixture, picked } = await setup();
    await type(field, 'Hohenzollern');
    backend.expectOne('/api/geo/suggest').flush({ suggestions: [STUDIO, STREET] });
    fixture.detectChanges();

    fireEvent.keyDown(field, { key: 'ArrowDown' });
    fireEvent.keyDown(field, { key: 'ArrowDown' });
    fireEvent.keyDown(field, { key: 'ArrowDown' });
    fixture.detectChanges();
    const first = screen.getAllByRole('option')[0];
    expect(first.getAttribute('aria-selected')).toBe('true');
    expect(field.getAttribute('aria-activedescendant')).toBe(first.id);
    fireEvent.keyDown(field, { key: 'ArrowUp' });
    fixture.detectChanges();
    expect(screen.getAllByRole('option')[1].getAttribute('aria-selected')).toBe('true');

    fireEvent.keyDown(field, { key: 'Escape' });
    fixture.detectChanges();
    expect(screen.queryByRole('listbox')).toBeNull();

    await type(field, 'Hohenzollernr');
    backend.expectOne('/api/geo/suggest').flush({ suggestions: [STUDIO] });
    fixture.detectChanges();
    fireEvent.keyDown(field, { key: 'ArrowDown' });
    fireEvent.keyDown(field, { key: 'Enter' });
    fixture.detectChanges();
    expect(picked).toEqual([STUDIO]);
    expect((field as HTMLInputElement).value).toBe('Hohenzollernring 2');
    expect(screen.queryByRole('listbox')).toBeNull();
  });

  it('takes over a suggestion by click', async () => {
    const { field, backend, fixture, picked } = await setup();
    await type(field, 'Hohenzollern');
    backend.expectOne('/api/geo/suggest').flush({ suggestions: [STREET] });
    fixture.detectChanges();
    fireEvent.click(screen.getByRole('option'));
    expect(picked).toEqual([STREET]);
    expect(fixture.componentInstance.value()).toBe('Hohenzollernring');
  });

  it('falls back to manual input when the geocoding is unavailable and pauses for a while', async () => {
    const { field, backend, fixture } = await setup();
    await type(field, 'Hohenzollern');
    backend
      .expectOne('/api/geo/suggest')
      .flush(
        { errorKey: 'error.geo.unavailable' },
        { status: 503, statusText: 'Service Unavailable' },
      );
    fixture.detectChanges();
    expect(screen.queryByRole('listbox')).toBeNull();
    expect(screen.queryByRole('alert')).toBeNull();

    await type(field, 'Hohenzollernring');
    backend.expectNone('/api/geo/suggest');
    expect(fixture.componentInstance.value()).toBe('Hohenzollernring');

    await vi.advanceTimersByTimeAsync(SUGGEST_PAUSE_MS);
    await type(field, 'Hohenzollernring 2');
    backend.expectOne('/api/geo/suggest').flush({ suggestions: [] });
  });

  it('offers only manual input with a hint while offline', async () => {
    const { field, backend, fixture } = await setup();
    TestBed.inject(ConnectivityService).markUnreachable();
    fixture.detectChanges();
    expect(
      screen.getByText(
        'Ohne Verbindung gibt es keine Vorschläge. Gib die Adresse von Hand ein; die Koordinaten ergänzt Gymprint später.',
      ),
    ).toBeTruthy();
    await type(field, 'Hohenzollernring');
    backend.expectNone('/api/geo/suggest');
    expect(fixture.componentInstance.value()).toBe('Hohenzollernring');
  });
});
