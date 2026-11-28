import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import { ConnectivityService } from '../offline/connectivity.service';
import { SettingsService } from '../settings/settings.service';
import {
  type InterpretationDto,
  VOICE_INTERPRET_TIMEOUT,
  VoiceInterpreterService,
  toInterpretation,
} from './voice-interpreter.service';

function dto(overrides: Partial<InterpretationDto>): InterpretationDto {
  return {
    intent: 'none',
    values: [],
    seconds: null,
    reason: null,
    question: null,
    side: null,
    name: null,
    setting: null,
    planned: false,
    confidence: 0.9,
    ...overrides,
  };
}

function setup(options: { online?: boolean; ai?: boolean; timeout?: number } = {}) {
  const online = signal(options.online ?? true);
  const aiEnabled = signal(options.ai ?? true);
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: ConnectivityService, useValue: { online } },
      { provide: SettingsService, useValue: { aiEnabled } },
      { provide: VOICE_INTERPRET_TIMEOUT, useValue: options.timeout ?? 1_500 },
    ],
  });
  return {
    service: TestBed.inject(VoiceInterpreterService),
    http: TestBed.inject(HttpTestingController),
    online,
    aiEnabled,
  };
}

describe('VoiceInterpreterService (#113)', () => {
  it('sends only the text and the context that is set', async () => {
    const { service, http } = setup();
    const result = service.interpret({
      text: 'das waren nur sieben',
      language: 'de',
      exerciseId: 'e-1',
      shown: { reps: 8 },
      target: {},
      equipmentNames: [],
      resting: undefined,
    });
    const request = http.expectOne('/api/voice/interpret');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({
      text: 'das waren nur sieben',
      language: 'de',
      exerciseId: 'e-1',
      shown: { reps: 8 },
    });
    request.flush(dto({ intent: 'correct', values: [{ value: 7, kind: 'reps', unit: null }] }));
    expect(await result).toEqual({
      kind: 'intent',
      intent: { type: 'correct', values: [{ value: 7, kind: 'reps' }] },
      confident: true,
    });
    expect(service.basicOnly()).toBe(false);
  });

  it('sends nothing offline or with the coach switched off', async () => {
    const { service, http, online, aiEnabled } = setup({ online: false });
    expect(await service.interpret({ text: 'weiter', language: 'de' })).toBeNull();
    expect(service.basicOnly()).toBe(true);
    online.set(true);
    aiEnabled.set(false);
    expect(await service.interpret({ text: 'weiter', language: 'de' })).toBeNull();
    http.expectNone('/api/voice/interpret');
  });

  it('falls back after the time budget and drops the late answer', async () => {
    const { service, http } = setup({ timeout: 20 });
    const result = service.interpret({ text: 'weiter', language: 'de' });
    const request = http.expectOne('/api/voice/interpret');
    expect(await result).toBeNull();
    expect(request.cancelled).toBe(true);
    expect(service.basicOnly()).toBe(true);
  });

  it('stops asking for a while when the server says the coach is off', async () => {
    const { service, http } = setup();
    const first = service.interpret({ text: 'weiter', language: 'de' });
    http
      .expectOne('/api/voice/interpret')
      .flush({ reason: 'globally_disabled' }, { status: 503, statusText: 'Unavailable' });
    expect(await first).toBeNull();
    expect(service.available()).toBe(false);
    expect(await service.interpret({ text: 'weiter', language: 'de' })).toBeNull();
    http.expectNone('/api/voice/interpret');
  });

  it('keeps asking after a failing provider or the rate limit', async () => {
    const { service, http } = setup();
    const first = service.interpret({ text: 'weiter', language: 'de' });
    http
      .expectOne('/api/voice/interpret')
      .flush({ reason: 'provider_failing' }, { status: 503, statusText: 'Unavailable' });
    expect(await first).toBeNull();
    expect(service.basicOnly()).toBe(true);
    const second = service.interpret({ text: 'weiter', language: 'de' });
    http.expectOne('/api/voice/interpret').flush(null, { status: 429, statusText: 'Too Many' });
    expect(await second).toBeNull();
    expect(service.available()).toBe(true);
  });
});

describe('toInterpretation (#113)', () => {
  it('maps every intent of the server to the basic commands', () => {
    expect(toInterpretation(dto({ intent: 'complete', planned: true }))).toEqual({
      kind: 'intent',
      intent: { type: 'complete', values: [], planned: true },
      confident: true,
    });
    expect(toInterpretation(dto({ intent: 'extendRest', seconds: 30 }))).toMatchObject({
      intent: { type: 'extendRest', seconds: 30 },
    });
    expect(toInterpretation(dto({ intent: 'skip', reason: 'weird' }))).toMatchObject({
      intent: { type: 'skip', reason: 'other' },
    });
    expect(toInterpretation(dto({ intent: 'ask', question: 'next' }))).toMatchObject({
      intent: { type: 'ask', question: 'next' },
    });
    expect(
      toInterpretation(
        dto({ intent: 'side', side: 'left', values: [{ value: 12, kind: null, unit: null }] }),
      ),
    ).toMatchObject({ intent: { type: 'side', side: 'left', values: [{ value: 12 }] } });
    expect(
      toInterpretation(dto({ intent: 'equipment', name: 'Sitz', setting: '5' })),
    ).toMatchObject({ intent: { type: 'equipment', name: 'Sitz', value: '5' } });
    for (const type of ['next', 'undo', 'end', 'yes', 'no', 'addSet', 'round'])
      expect(toInterpretation(dto({ intent: type }))).toMatchObject({ intent: { type } });
    expect(toInterpretation(dto({ intent: 'coach', confidence: 0.3 }))).toEqual({
      kind: 'coach',
      confident: false,
    });
  });

  it('treats incomplete or unknown answers as no command and low confidence as unsure', () => {
    expect(toInterpretation(dto({ intent: 'set' }))).toEqual({ kind: 'none' });
    expect(toInterpretation(dto({ intent: 'ask', question: 'weather' }))).toEqual({ kind: 'none' });
    expect(toInterpretation(dto({ intent: 'dance' }))).toEqual({ kind: 'none' });
    expect(
      toInterpretation(
        dto({
          intent: 'set',
          values: [{ value: 80, kind: 'weight', unit: 'kg' }],
          confidence: 0.4,
        }),
      ),
    ).toMatchObject({ confident: false });
  });
});
