import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import { Icon } from './icon';
import { ICON_NAMES, ICON_SPRITE_VERSION } from './icon-names';

@Component({
  imports: [Icon],
  template: `<gp-icon name="home" [label]="label()" />`,
})
class Host {
  readonly label = signal<string | undefined>(undefined);
}

describe('Icon', () => {
  function render(label?: string): HTMLElement {
    const fixture = TestBed.createComponent(Host);
    fixture.componentInstance.label.set(label);
    fixture.detectChanges();
    return (fixture.nativeElement as HTMLElement).querySelector('gp-icon')!;
  }

  it('hides decorative icons from screen readers', () => {
    const icon = render();
    expect(icon.getAttribute('aria-hidden')).toBe('true');
    expect(icon.getAttribute('role')).toBeNull();
    expect(icon.getAttribute('aria-label')).toBeNull();
  });

  it('names labelled icons as images', () => {
    const icon = render('Startseite');
    expect(icon.getAttribute('role')).toBe('img');
    expect(icon.getAttribute('aria-label')).toBe('Startseite');
    expect(icon.getAttribute('aria-hidden')).toBeNull();
  });

  it('references the local sprite with its version', () => {
    const use = render().querySelector('use');
    expect(use?.getAttribute('href')).toBe(`/icons/sprite.svg?v=${ICON_SPRITE_VERSION}#home`);
    expect(ICON_NAMES).toContain('home');
  });
});
