import { TestBed } from '@angular/core/testing';

import { ShortcutService, isEditable, parseKeys } from './shortcut.service';

describe('ShortcutService', () => {
  let service: ShortcutService;

  beforeEach(() => (service = TestBed.inject(ShortcutService)));

  function press(key: string, init: KeyboardEventInit = {}, target: EventTarget = document.body) {
    const event = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...init });
    target.dispatchEvent(event);
    return event;
  }

  it('runs a registered shortcut and stops after unregistering', () => {
    const run = vi.fn();
    const unregister = service.register({
      title: 'shortcuts.group.global',
      shortcuts: [{ keys: '?', description: 'shortcuts.global.help', run }],
    });
    expect(press('?', { shiftKey: true }).defaultPrevented).toBe(true);
    unregister();
    press('?', { shiftKey: true });
    expect(run).toHaveBeenCalledTimes(1);
  });

  it('ignores shortcuts while typing, unless allowed', () => {
    const search = vi.fn();
    const send = vi.fn();
    service.register({
      title: 'group',
      shortcuts: [
        { keys: '/', description: 'search', run: search },
        { keys: 'Enter', description: 'send', run: send, inInputs: true },
      ],
    });
    const input = document.createElement('input');
    document.body.append(input);
    press('/', {}, input);
    press('Enter', {}, input);
    expect(search).not.toHaveBeenCalled();
    expect(send).toHaveBeenCalledTimes(1);
    input.remove();
  });

  it('prefers the group registered last and respects modifiers', () => {
    const global = vi.fn();
    const local = vi.fn();
    const undo = vi.fn();
    service.register({ title: 'a', shortcuts: [{ keys: 'n', description: 'a', run: global }] });
    service.register({
      title: 'b',
      shortcuts: [
        { keys: 'n', description: 'b', run: local },
        { keys: 'Ctrl+z', description: 'undo', run: undo },
      ],
    });
    press('N', { shiftKey: true });
    press('z');
    press('z', { metaKey: true });
    expect(local).toHaveBeenCalledTimes(1);
    expect(global).not.toHaveBeenCalled();
    expect(undo).toHaveBeenCalledTimes(1);
  });

  it('stays quiet behind an open dialog', () => {
    const run = vi.fn();
    service.register({ title: 'a', shortcuts: [{ keys: '/', description: 'a', run }] });
    const dialog = document.createElement('div');
    dialog.setAttribute('aria-modal', 'true');
    const button = document.createElement('button');
    dialog.append(button);
    document.body.append(dialog);
    press('/', {}, button);
    expect(run).not.toHaveBeenCalled();
    dialog.remove();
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
