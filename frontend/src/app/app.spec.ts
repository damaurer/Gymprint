import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideTranslateService } from '@ngx-translate/core';

import { App } from './app';

describe('App', () => {
  it('creates the shell', () => {
    TestBed.configureTestingModule({
      imports: [App],
      providers: [provideRouter([]), provideTranslateService()],
    });
    expect(TestBed.createComponent(App).componentInstance).toBeTruthy();
  });
});
