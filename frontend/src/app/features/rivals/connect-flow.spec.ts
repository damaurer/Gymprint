import { HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { Router } from '@angular/router';

import type { Pairing, PairingDisplay } from '../../core/rivals/rival-pairing';
import {
  PairingStreamError,
  type PairingStreamItem,
  RivalPairingService,
} from '../../core/rivals/rival-pairing.service';
import { qrPath } from '../../core/rivals/qr';
import { DeviceSettingsService } from '../../core/settings/device-settings.service';
import { WakeLockService } from '../../core/workout/wake-lock.service';
import { ConnectFlow, SUCCESS_DELAY_MS } from './connect-flow';

/** Ein Ereignisstrom, den der Test füllt. */
class FakeEvents {
  private queue: PairingStreamItem[] = [];
  private wake: (() => void) | null = null;
  private ended = false;
  opened = 0;

  /** Der Server schließt den Strom (Zeitablauf, Neustart). */
  end(): void {
    this.ended = true;
    this.wake?.();
  }

  push(item: PairingStreamItem): void {
    this.queue.push(item);
    this.wake?.();
  }

  async *stream(signal: AbortSignal): AsyncGenerator<PairingStreamItem> {
    this.opened++;
    this.ended = false;
    yield { type: 'open' };
    while (!signal.aborted && !this.ended) {
      const item = this.queue.shift();
      if (item) {
        yield item;
        continue;
      }
      await new Promise<void>((resolve) => {
        this.wake = resolve;
        signal.addEventListener('abort', () => resolve(), { once: true });
      });
    }
  }
}

let tokens = 0;
/** Ende der Anzeige steht beim Start fest (wie auf dem Server). */
let endsAt = 0;
function display(overrides: Partial<PairingDisplay> = {}): PairingDisplay {
  const now = Date.now();
  tokens++;
  return {
    displayId: 'd1',
    token: `token-${String(tokens).padStart(20, 'x')}`,
    tokenExpiresAt: new Date(now + 15_000).toISOString(),
    code: tokens === 1 ? '482913' : null,
    codeExpiresAt: new Date(now + 60_000).toISOString(),
    displayEndsAt: new Date(endsAt || now + 300_000).toISOString(),
    ...overrides,
  };
}

function pairing(overrides: Partial<Pairing> = {}): Pairing {
  return {
    pairingId: 'p1',
    role: 'scanner',
    name: 'Alex Hartmann',
    confirmDeadline: new Date(Date.now() + 120_000).toISOString(),
    confirmed: false,
    otherConfirmed: false,
    state: 'pending',
    ...overrides,
  };
}

function problem(status: number, slug: string, headers?: Record<string, string>) {
  return new HttpErrorResponse({
    status,
    error: { type: `/problems/${slug}` },
    headers: new HttpHeaders(headers),
  });
}

async function flush(): Promise<void> {
  for (let i = 0; i < 10; i++) await Promise.resolve();
}

describe('ConnectFlow', () => {
  function setup() {
    tokens = 0;
    endsAt = Date.now() + 300_000;
    const events = new FakeEvents();
    const api = {
      startDisplay: vi.fn(async () => display()),
      nextToken: vi.fn(async () => display()),
      stopDisplay: vi.fn(),
      redeem: vi.fn(async () => pairing()),
      get: vi.fn(async () => pairing()),
      confirm: vi.fn(async () => pairing({ confirmed: true })),
      decline: vi.fn(async () => undefined),
      events: vi.fn((signal: AbortSignal) => events.stream(signal)),
    };
    const navigate = vi.fn(async () => true);
    const device = { vibrate: vi.fn() };
    TestBed.configureTestingModule({
      providers: [
        ConnectFlow,
        WakeLockService,
        { provide: RivalPairingService, useValue: api },
        { provide: Router, useValue: { navigateByUrl: navigate } },
        { provide: DeviceSettingsService, useValue: device },
      ],
    });
    const flow = TestBed.inject(ConnectFlow);
    return { flow, api, events, navigate, device };
  }

  // uqr einmal vorab laden: der erste dynamische Import dauert länger als die vorgespielten Takte (sonst wackelt der Lauf)
  beforeAll(async () => {
    await qrPath('warm-up');
  });
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => {
    TestBed.inject(ConnectFlow).stop();
    vi.useRealTimers();
  });

  async function showing() {
    const context = setup();
    context.flow.start();
    context.flow.showCode();
    await vi.advanceTimersByTimeAsync(0);
    await flush();
    return context;
  }

  it('shows the code only once the event stream is open', async () => {
    const { flow, api } = setup();
    flow.showCode();
    expect(api.startDisplay).not.toHaveBeenCalled();
    flow.start();
    flow.showCode();
    await vi.advanceTimersByTimeAsync(0);
    await flush();
    expect(api.startDisplay).toHaveBeenCalledTimes(1);
    expect(flow.display()).toBe('visible');
    expect(flow.code()).toBe('482913');
    expect(flow.qr()?.path).toMatch(/^M/);
  });

  it('fetches the next token 2 seconds early and swaps it at 10 seconds without a gap', async () => {
    const { flow, api } = await showing();
    const first = flow.qr();
    await vi.advanceTimersByTimeAsync(7_900);
    expect(api.nextToken).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(200);
    await flush();
    expect(api.nextToken).toHaveBeenCalledWith('d1');
    expect(flow.qr()).toBe(first);
    await vi.advanceTimersByTimeAsync(1_900);
    await flush();
    expect(flow.qr()).not.toBe(first);
    expect(flow.qr()).not.toBeNull();
    // Ohne neuen Zahlencode bleibt der bisherige stehen
    expect(flow.code()).toBe('482913');
    expect(flow.cycle()).toBe(2);
  });

  it('hides the code, invalidates it on the server and fetches no more tokens', async () => {
    const { flow, api } = await showing();
    flow.hideCode();
    expect(flow.display()).toBe('hidden');
    expect(flow.qr()).toBeNull();
    expect(api.stopDisplay).toHaveBeenCalledWith('d1');
    await vi.advanceTimersByTimeAsync(30_000);
    expect(api.nextToken).not.toHaveBeenCalled();
    // Antippen zeigt eine neue Anzeige
    flow.showCode();
    await flush();
    expect(api.startDisplay).toHaveBeenCalledTimes(2);
  });

  it('pauses after the display has ended and explains too many displays', async () => {
    const { flow, api } = await showing();
    api.nextToken.mockRejectedValueOnce(problem(409, 'rival-pairing-display-ended'));
    await vi.advanceTimersByTimeAsync(8_000);
    await flush();
    expect(flow.display()).toBe('paused');

    api.startDisplay.mockRejectedValueOnce(problem(429, 'rate-limited', { 'Retry-After': '600' }));
    flow.showCode();
    await flush();
    expect(flow.display()).toBe('limited');
    expect(flow.retryAfter()).toBe(600);
  });

  it('pauses by itself after 5 minutes without a scan', async () => {
    const { flow, api } = await showing();
    api.startDisplay.mockClear();
    await vi.advanceTimersByTimeAsync(300_500);
    await flush();
    expect(flow.display()).toBe('paused');
  });

  it('opens the sheet for the showing person when someone scanned and connects after both confirmed', async () => {
    const { flow, api, events, navigate, device } = await showing();
    events.push({
      type: 'scanned',
      pairingId: 'p1',
      name: 'Sam Becker',
      confirmDeadline: new Date().toISOString(),
    });
    await flush();
    expect(flow.display()).toBe('scanned');
    expect(flow.qr()).toBeNull();
    expect(flow.pairing()).toMatchObject({ phase: 'confirm', name: 'Sam Becker', via: 'display' });

    api.confirm.mockResolvedValueOnce(
      pairing({ role: 'owner', name: 'Sam Becker', confirmed: true }),
    );
    await flow.confirm();
    expect(flow.pairing()?.phase).toBe('waiting');
    expect(flow.pairingRemaining()).toBeGreaterThan(110_000);

    events.push({ type: 'connected', pairingId: 'p1' });
    await flush();
    expect(flow.pairing()?.phase).toBe('success');
    expect(device.vibrate).toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(SUCCESS_DELAY_MS + 10);
    expect(navigate).toHaveBeenCalledWith('/settings/rivals');
  });

  it('shows “not connected” when the other side cancels and returns to the own code', async () => {
    const { flow, api, events } = await showing();
    events.push({ type: 'scanned', pairingId: 'p1', name: 'Sam Becker' });
    await flush();
    events.push({ type: 'not-connected', pairingId: 'p1' });
    await flush();
    expect(flow.pairing()).toMatchObject({ phase: 'error', error: 'notConnected' });
    flow.retry();
    await flush();
    expect(flow.pairing()).toBeNull();
    expect(api.startDisplay).toHaveBeenCalledTimes(2);
  });

  it('redeems a code, waits, and reads the state when an event is missing', async () => {
    const { flow, api } = setup();
    flow.start();
    flow.selectTab('scan');
    await flow.redeem({ code: '482913' }, 'code');
    expect(api.redeem).toHaveBeenCalledWith({ code: '482913' });
    expect(flow.pairing()).toMatchObject({ phase: 'confirm', name: 'Alex Hartmann' });
    await flow.confirm();
    expect(flow.pairing()?.phase).toBe('waiting');
    api.get.mockResolvedValueOnce(pairing({ state: 'connected', confirmed: true }));
    await vi.advanceTimersByTimeAsync(4_000);
    await flush();
    expect(flow.pairing()?.phase).toBe('success');
  });

  it('cancelling withdraws the own consent', async () => {
    const { flow, api } = setup();
    flow.start();
    flow.selectTab('scan');
    await flow.redeem({ token: 'q7Vf3kL0xYw2bN8sRt5uZA' }, 'qr');
    await flow.cancel();
    expect(api.decline).toHaveBeenCalledWith('p1');
    expect(flow.pairing()).toBeNull();
  });

  it('shows an expired code in the sheet and offers the matching way back', async () => {
    const { flow, api } = setup();
    flow.start();
    flow.selectTab('scan');
    api.redeem.mockRejectedValueOnce(problem(410, 'rival-pairing-expired'));
    await flow.redeem({ token: 'q7Vf3kL0xYw2bN8sRt5uZA' }, 'qr');
    expect(flow.pairing()).toMatchObject({ phase: 'error', error: 'expired', via: 'qr' });
    flow.retry();
    expect(flow.scanView()).toBe('camera');

    api.redeem.mockRejectedValueOnce(problem(410, 'rival-pairing-expired'));
    await flow.redeem({ code: '111111' }, 'code');
    flow.retry();
    expect(flow.scanView()).toBe('code');
    expect(flow.codeAttempt()).toBe(2);

    api.redeem.mockRejectedValueOnce(problem(409, 'rival-limit-reached'));
    await flow.redeem({ code: '222222' }, 'code');
    expect(flow.pairing()?.error).toBe('limit');
  });

  it('hides the code while the event stream is gone and opens it again', async () => {
    const { flow, api, events } = await showing();
    events.end();
    await flush();
    expect(flow.streamOpen()).toBe(false);
    expect(flow.display()).toBe('hidden');
    expect(api.stopDisplay).toHaveBeenCalledWith('d1');
    await vi.advanceTimersByTimeAsync(600);
    await flush();
    expect(events.opened).toBe(2);
    expect(flow.streamOpen()).toBe(true);
  });
  it('shows “time is up” when the server ends the pairing at the deadline', async () => {
    const { flow, events } = await showing();
    events.push({ type: 'scanned', pairingId: 'p1', name: 'Sam Becker' });
    await flush();
    await vi.advanceTimersByTimeAsync(120_500);
    events.push({ type: 'not-connected', pairingId: 'p1' });
    await flush();
    expect(flow.pairing()).toMatchObject({ phase: 'error', error: 'deadline' });
  });

  it('shows a new numeric code as soon as it arrives, the QR code only at the swap', async () => {
    const { flow, api } = await showing();
    const first = flow.qr();
    api.nextToken.mockResolvedValueOnce(display({ code: '135790' }));
    await vi.advanceTimersByTimeAsync(8_000);
    await flush();
    expect(flow.code()).toBe('135790');
    expect(flow.qr()).toBe(first);
  });

  it('withdraws an open pairing when the screen is left', async () => {
    const { flow, api } = setup();
    flow.start();
    flow.selectTab('scan');
    await flow.redeem({ code: '482913' }, 'code');
    flow.stop();
    expect(api.decline).toHaveBeenCalledWith('p1');
  });

  it('clears the code fields after cancelling a pairing started by code', async () => {
    const { flow } = setup();
    flow.start();
    flow.selectTab('scan');
    await flow.redeem({ code: '482913' }, 'code');
    await flow.cancel();
    expect(flow.codeAttempt()).toBe(1);
  });

  it('opens the event stream again after a refusal once the person taps', async () => {
    const { flow, api, events } = setup();
    api.events.mockImplementationOnce(() =>
      // eslint-disable-next-line require-yield
      (async function* () {
        throw new PairingStreamError(409);
      })(),
    );
    flow.start();
    flow.showCode();
    await flush();
    expect(flow.display()).toBe('failed');
    flow.showCode();
    await vi.advanceTimersByTimeAsync(0);
    await flush();
    expect(events.opened).toBe(1);
    expect(flow.display()).toBe('visible');
  });
});
