import { TestBed } from '@angular/core/testing';

import { Logo } from './logo';

describe('Logo', () => {
  it('is an image named Gymprint with four arcs', () => {
    const fixture = TestBed.createComponent(Logo);
    fixture.detectChanges();
    const host = fixture.nativeElement as HTMLElement;
    expect(host.getAttribute('role')).toBe('img');
    expect(host.getAttribute('aria-label')).toBe('Gymprint');
    expect(host.querySelectorAll('path').length).toBe(4);
  });

  it('uses three arcs when compact and can be decorative', () => {
    const fixture = TestBed.createComponent(Logo);
    fixture.componentRef.setInput('compact', true);
    fixture.componentRef.setInput('decorative', true);
    fixture.detectChanges();
    const host = fixture.nativeElement as HTMLElement;
    expect(host.querySelectorAll('path').length).toBe(3);
    expect(host.getAttribute('aria-hidden')).toBe('true');
    expect(host.getAttribute('role')).toBeNull();
  });
});
