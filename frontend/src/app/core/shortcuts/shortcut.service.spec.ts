import { TestBed } from '@angular/core/testing';

import {
  CatalogArea,
  SHORTCUT_CATALOG,
  findConflicts,
  isSingleKey,
  sameKeys,
} from './shortcut-catalog';
import { ShortcutService, isEditable, parseKeys } from './shortcut.service';

describe('ShortcutService', () => {
  let service: ShortcutService;

  beforeEach(() => {
    localStorage.clear();
    service = TestBed.inject(ShortcutService);
  });

  function press(key: string, init: KeyboardEventInit = {}, target: EventTarget = document.body) {
    const event = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...init });
    target.dispatchEvent(event);
    return event;
  }

  it('runs a registered shortcut and stops after unregistering', () => {
    const help = vi.fn();
    const unregister = service.register('global', { help });
    expect(press('?', { shiftKey: true }).defaultPrevented).toBe(true);
    unregister();
    press('?', { shiftKey: true });
    expect(help).toHaveBeenCalledTimes(1);
  });

  it('registers only the actions a screen passes', () => {
    const search = vi.fn();
    service.register('global', { search });
    expect(press('?', { shiftKey: true }).defaultPrevented).toBe(false);
    press('/');
    expect(search).toHaveBeenCalledTimes(1);
  });

  it('ignores shortcuts while typing, unless allowed', () => {
    const search = vi.fn();
    const mic = vi.fn();
    service.register('global', { search });
    service.register('coach', { mic });
    const input = document.createElement('input');
    document.body.append(input);
    press('/', {}, input);
    press('m', {}, input);
    press('m', { ctrlKey: true }, input);
    expect(search).not.toHaveBeenCalled();
    expect(mic).toHaveBeenCalledTimes(1);
    input.remove();
  });

  it('prefers the area registered last and respects modifiers', () => {
    const coach = vi.fn();
    const onboarding = vi.fn();
    const undo = vi.fn();
    service.register('coach', { mic: coach });
    service.register('onboarding', { mic: onboarding });
    service.register('training', { undo });
    press('M', { shiftKey: true });
    press('z');
    press('z', { metaKey: true });
    expect(onboarding).toHaveBeenCalledTimes(1);
    expect(coach).not.toHaveBeenCalled();
    expect(undo).toHaveBeenCalledTimes(1);
  });

  it('keeps enter on buttons in training', () => {
    const complete = vi.fn();
    service.register('training', { complete });
    const button = document.createElement('button');
    document.body.append(button);
    press('Enter', {}, button);
    expect(complete).not.toHaveBeenCalled();
    press('Enter');
    expect(complete).toHaveBeenCalledTimes(1);
    button.remove();
  });

  it('stays quiet behind an open dialog', () => {
    const search = vi.fn();
    service.register('global', { search });
    const dialog = document.createElement('div');
    dialog.setAttribute('aria-modal', 'true');
    const button = document.createElement('button');
    dialog.append(button);
    document.body.append(dialog);
    press('/', {}, button);
    expect(search).not.toHaveBeenCalled();
    dialog.remove();
  });

  it('turns off single-key shortcuts but keeps ctrl and named keys (WCAG 2.1.4)', () => {
    const actions = { undo: vi.fn(), next: vi.fn(), complete: vi.fn(), weightUp: vi.fn() };
    service.register('training', actions);
    service.singleKeys.set(false);
    press('u');
    press('n');
    press(' ');
    expect(actions.undo).not.toHaveBeenCalled();
    expect(actions.next).not.toHaveBeenCalled();
    expect(actions.complete).not.toHaveBeenCalled();
    press('z', { ctrlKey: true });
    press('Enter');
    press('ArrowRight');
    expect(actions.undo).toHaveBeenCalledTimes(1);
    expect(actions.complete).toHaveBeenCalledTimes(1);
    expect(actions.weightUp).toHaveBeenCalledTimes(1);
  });

  it('refuses areas that only document keys of focused controls', () => {
    expect(() => service.register('numberInput', {})).toThrow(/numberInput/);
  });

  it('parses keys and recognises editable targets', () => {
    expect(parseKeys('Alt+ArrowUp')).toEqual({
      key: 'ArrowUp',
      ctrl: false,
      alt: true,
      shift: false,
    });
    expect(parseKeys('+').key).toBe('+');
    const checkbox = Object.assign(document.createElement('input'), { type: 'checkbox' });
    expect(isEditable(checkbox)).toBe(false);
    expect(isEditable(document.createElement('textarea'))).toBe(true);
  });
});

describe('Shortcut catalog', () => {
  it('has no duplicate keys per area and none that clash with global keys', () => {
    expect(findConflicts()).toEqual([]);
  });

  it('finds a duplicate and a clash with a global key', () => {
    const broken: CatalogArea[] = [
      {
        area: 'global',
        title: 'g',
        kind: 'service',
        shortcuts: [{ keys: '/', action: 'search', description: 'x' }],
      },
      {
        area: 'training',
        title: 't',
        kind: 'service',
        shortcuts: [
          { keys: 'n', action: 'next', description: 'x' },
          { keys: 'N', action: 'other', description: 'x' },
          { keys: '/', action: 'search2', description: 'x' },
        ],
      },
    ];
    expect(findConflicts(broken)).toEqual([
      'training: n doppelt (next, other)',
      'training: / ist global schon „search“',
    ]);
  });

  it('follows decision #23 point 8', () => {
    const keys = (area: string) =>
      SHORTCUT_CATALOG.find((entry) => entry.area === area)?.shortcuts.map((s) => s.keys);
    expect(keys('global')).toEqual(['/', '?']);
    expect(keys('training')).toEqual(
      expect.arrayContaining(['Enter', ' ', 'ArrowLeft', 'n', 'p', 'u', 'Ctrl+z']),
    );
    expect(keys('coach')).toEqual(['m', 'Ctrl+m']);
    expect(keys('planEditor')).toEqual(['Alt+ArrowUp', 'Alt+ArrowDown']);
  });

  it('knows which keys are single keys', () => {
    expect(['/', '?', 'n', ' '].every(isSingleKey)).toBe(true);
    expect(['Ctrl+z', 'Enter', 'ArrowUp', 'Alt+ArrowUp', 'Shift+Enter'].some(isSingleKey)).toBe(
      false,
    );
    expect(sameKeys('Ctrl+z', 'Ctrl+Z')).toBe(true);
    expect(sameKeys('Enter', 'Shift+Enter')).toBe(false);
  });
});
