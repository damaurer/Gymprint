import { HttpErrorResponse, HttpHeaders } from '@angular/common/http';

import {
  countdown,
  groupCode,
  isDisplayEnded,
  localDeadlines,
  serverClockOffset,
  normalizeCode,
  pairingErrorKind,
  pairingLink,
  retryAfterSeconds,
  toNotice,
  tokenFromFragment,
  tokenFromScan,
} from './rival-pairing';

const ORIGIN = 'https://gymprint.example';
const TOKEN = 'q7Vf3kL0xYw2bN8sRt5uZA';

function problem(status: number, slug: string, headers?: Record<string, string>) {
  return new HttpErrorResponse({
    status,
    error: { type: `/problems/${slug}` },
    headers: new HttpHeaders(headers),
  });
}

describe('rival pairing rules', () => {
  it('maps the server problems to the texts of the error sheet', () => {
    expect(pairingErrorKind(problem(410, 'rival-pairing-expired'))).toBe('expired');
    expect(pairingErrorKind(problem(410, 'rival-pairing-deadline'))).toBe('deadline');
    expect(pairingErrorKind(problem(409, 'rival-limit-reached'))).toBe('limit');
    expect(pairingErrorKind(problem(409, 'rival-pairing-unavailable'))).toBe('unavailable');
    expect(pairingErrorKind(problem(409, 'rival-already-connected'))).toBe('already');
    expect(pairingErrorKind(problem(409, 'rival-paused'))).toBe('unavailable');
    expect(pairingErrorKind(problem(429, 'rate-limited'))).toBe('rateLimited');
    expect(pairingErrorKind(new HttpErrorResponse({ status: 0 }))).toBe('offline');
    expect(pairingErrorKind(new HttpErrorResponse({ status: 500 }))).toBe('failed');
    expect(pairingErrorKind(new Error('x'))).toBe('failed');
  });

  it('recognises the end of a display and the wait after too many displays', () => {
    expect(isDisplayEnded(problem(409, 'rival-pairing-display-ended'))).toBe(true);
    expect(isDisplayEnded(problem(409, 'rival-pairing-unavailable'))).toBe(false);
    expect(retryAfterSeconds(problem(429, 'rate-limited', { 'Retry-After': '1260' }))).toBe(1260);
    expect(retryAfterSeconds(problem(429, 'rate-limited'))).toBeNull();
  });

  it('turns server times into device times without comparing the clocks', () => {
    // Server ist 10 Minuten voraus; der Token gilt dort 15 s ab jetzt
    const serverNow = Date.parse('2026-11-28T12:10:00Z');
    const first = {
      displayId: 'd1',
      token: TOKEN,
      tokenExpiresAt: new Date(serverNow + 15_000).toISOString(),
      code: '482913',
      codeExpiresAt: new Date(serverNow + 42_000).toISOString(),
      displayEndsAt: new Date(serverNow + 300_000).toISOString(),
    };
    const offset = serverClockOffset(first, 1_000);
    const deadlines = localDeadlines(first, offset);
    expect(deadlines).toEqual({ codeEndsAt: 43_000, displayEndsAt: 301_000 });
    // Kurz vor dem Ende kürzt der Server den Token; die Restzeit folgt weiter dem ersten Abstand
    const late = {
      ...first,
      tokenExpiresAt: first.displayEndsAt,
      codeExpiresAt: first.displayEndsAt,
    };
    expect(localDeadlines(late, offset).codeEndsAt).toBe(301_000);
  });

  it('formats the number code and the remaining time', () => {
    expect(groupCode('482913')).toBe('482 913');
    expect(countdown(42_000)).toBe('0:42');
    expect(countdown(108_200)).toBe('1:49');
    expect(countdown(-5)).toBe('0:00');
    expect(normalizeCode('48 29-13 7')).toBe('482913');
  });

  it('puts the token only into the fragment and reads it back from there', () => {
    const link = pairingLink(ORIGIN, TOKEN);
    expect(link).toBe(`${ORIGIN}/rivals/connect#${TOKEN}`);
    expect(tokenFromFragment(`#${TOKEN}`)).toBe(TOKEN);
    expect(tokenFromFragment('#a b')).toBeNull();
    expect(tokenFromFragment('')).toBeNull();
  });

  it('accepts only Gymprint links of this host from the scanner', () => {
    expect(tokenFromScan(pairingLink(ORIGIN, TOKEN), ORIGIN)).toBe(TOKEN);
    expect(tokenFromScan(pairingLink('https://other.example', TOKEN), ORIGIN)).toBeNull();
    expect(tokenFromScan(`${ORIGIN}/plans#${TOKEN}`, ORIGIN)).toBeNull();
    expect(tokenFromScan('WIFI:S:Gym;T:WPA;P:secret;;', ORIGIN)).toBeNull();
    expect(tokenFromScan(TOKEN, ORIGIN)).toBeNull();
  });

  it('reads stream events and ignores unknown ones', () => {
    expect(toNotice('scanned', { pairingId: 'p1', name: 'Sam', confirmDeadline: 'x' })).toEqual({
      type: 'scanned',
      pairingId: 'p1',
      name: 'Sam',
      confirmDeadline: 'x',
    });
    expect(toNotice('connected', { pairingId: 'p1' })?.type).toBe('connected');
    expect(toNotice('heartbeat', { pairingId: 'p1' })).toBeNull();
    expect(toNotice('scanned', {})).toBeNull();
  });
});
