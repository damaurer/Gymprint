import { Location } from '@angular/common';
import { Component, ElementRef, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';

import { keepPageScroll } from './page-scroll';

@Component({ template: '' })
class Page {}

@Component({ template: '' })
class Frame {
  readonly element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  constructor() {
    keepPageScroll(() => this.element);
  }
}

describe('keepPageScroll', () => {
  let router: Router;
  let element: HTMLElement;

  beforeEach(async () => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: 'a', component: Page },
          { path: 'b', component: Page },
        ]),
      ],
    });
    router = TestBed.inject(Router);
    router.initialNavigation();
    element = TestBed.createComponent(Frame).componentInstance.element;
    await router.navigateByUrl('/a');
  });

  it('starts a new page at the top and restores the position on back', async () => {
    element.scrollTop = 240;
    await router.navigateByUrl('/b');
    expect(element.scrollTop).toBe(0);

    TestBed.inject(Location).back();
    await vi.waitFor(() => expect(router.url).toBe('/a'));
    await vi.waitFor(() => expect(element.scrollTop).toBe(240));
  });

  it('keeps the position when only parameters change', async () => {
    element.scrollTop = 240;
    await router.navigateByUrl('/a?tab=2');
    expect(element.scrollTop).toBe(240);
  });
});
