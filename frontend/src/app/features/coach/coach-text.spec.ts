import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { PreferencesService } from '../../core/preferences/preferences.service';
import { CoachText } from './coach-text';

function setup(source: string, reduceMotion = false) {
  // Auch der Scheduler von Angular nutzt Bilder: alle offenen Aufrufe merken
  let callbacks: FrameRequestCallback[] = [];
  let now = 0;
  vi.spyOn(performance, 'now').mockImplementation(() => now);
  vi.spyOn(window, 'requestAnimationFrame').mockImplementation((next) => {
    return callbacks.push(next);
  });
  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      { provide: PreferencesService, useValue: { reduceMotion: signal(reduceMotion) } },
    ],
  });
  const fixture = TestBed.createComponent(CoachText);
  const set = (text: string) => {
    fixture.componentRef.setInput('source', text);
    fixture.detectChanges();
  };
  set(source);
  return {
    set,
    text: () => (fixture.nativeElement as HTMLElement).textContent!.trim(),
    frame(millis: number) {
      now += millis;
      const due = callbacks;
      callbacks = [];
      due.forEach((callback) => callback(now));
      fixture.detectChanges();
    },
  };
}

describe('CoachText', () => {
  afterEach(() => vi.restoreAllMocks());

  it('reveals an answer that arrives in one piece word by word', () => {
    const view = setup('');
    view.set('Heute ist Rücken dran.');
    expect(view.text()).toBe('');
    view.frame(0);
    expect(view.text()).toBe('Heute');
    view.frame(50);
    expect(view.text()).toBe('Heute ist');
    view.frame(10);
    expect(view.text()).toBe('Heute ist');
    view.frame(40);
    view.frame(50);
    expect(view.text()).toBe('Heute ist Rücken dran.');
  });

  it('goes on when more text arrives and catches up after a pause in the background', () => {
    const view = setup('');
    view.set('Eins zwei');
    view.frame(0);
    view.set('Eins zwei drei vier fünf');
    view.frame(5_000);
    expect(view.text()).toBe('Eins zwei drei vier fünf');
  });

  it('shows existing answers at once and only types what is new', () => {
    const view = setup('Teil eins,');
    expect(view.text()).toBe('Teil eins,');
    view.set('Teil eins, Teil zwei.');
    view.frame(0);
    expect(view.text()).toBe('Teil eins, Teil');
  });

  it('shows everything at once with reduced motion', () => {
    const view = setup('', true);
    view.set('Heute ist Rücken dran.');
    expect(view.text()).toBe('Heute ist Rücken dran.');
  });
});
