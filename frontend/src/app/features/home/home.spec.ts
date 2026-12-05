import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideTranslateService } from '@ngx-translate/core';

import { Home } from './home';

describe('Home', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [Home],
      providers: [provideHttpClient(), provideHttpClientTesting(), provideTranslateService()],
    });
  });

  it('shows the sign-in button when nobody is signed in', async () => {
    const fixture = TestBed.createComponent(Home);
    fixture.detectChanges();
    TestBed.inject(HttpTestingController)
      .expectOne('/api/account')
      .flush(null, { status: 401, statusText: 'Unauthorized' });
    await fixture.whenStable();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.querySelector('button')).not.toBeNull();
    expect(element.querySelector('[data-testid="signed-in"]')).toBeNull();
  });

  it('shows the signed-in person', async () => {
    const fixture = TestBed.createComponent(Home);
    fixture.detectChanges();
    TestBed.inject(HttpTestingController)
      .expectOne('/api/account')
      .flush({ login: 'anna', name: 'Anna', email: null, authorities: [], appVersion: '0.0.1' });
    await fixture.whenStable();
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.querySelector('[data-testid="signed-in"]')).not.toBeNull();
    expect(element.querySelector('button')).toBeNull();
  });
});
