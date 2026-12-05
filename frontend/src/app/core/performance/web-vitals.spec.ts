import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideHttpClient } from '@angular/common/http';
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';

import { ClsWindow, deviceClass, report } from './web-vitals';
import { VITALS_URL, WebVitalsService } from './web-vitals.service';

@Component({ template: '' })
class Blank {}

describe('web vitals', () => {
  it('reduces the width to a device class', () => {
    expect(deviceClass(390)).toBe('phone');
    expect(deviceClass(600)).toBe('tablet');
    expect(deviceClass(1199)).toBe('tablet');
    expect(deviceClass(1440)).toBe('desktop');
  });

  it('takes the largest window of layout shifts and ignores shifts after input', () => {
    const cls = new ClsWindow();
    cls.add(0, 0.05, false);
    cls.add(500, 0.05, false);
    cls.add(800, 0.5, true);
    // mehr als 1 s Abstand: neues Fenster
    cls.add(3000, 0.02, false);
    expect(cls.value).toBeCloseTo(0.1);
    cls.reset();
    expect(cls.value).toBe(0);
  });

  it('rounds the values and reports nothing without values', () => {
    expect(report('/plans', 'phone', { lcp: 1234.56, inp: 0, cls: 0.12345 })).toEqual({
      route: '/plans',
      device: 'phone',
      lcp: 1235,
      cls: 0.123,
    });
    expect(report('/plans', 'phone', {})).toBeUndefined();
  });

  describe('WebVitalsService', () => {
    let backend: HttpTestingController;
    let router: Router;

    beforeEach(() => {
      TestBed.configureTestingModule({
        providers: [
          provideHttpClient(),
          provideHttpClientTesting(),
          provideRouter([
            { path: 'gyms/:id', component: Blank },
            { path: 'plans', component: Blank },
          ]),
        ],
      });
      backend = TestBed.inject(HttpTestingController);
      router = TestBed.inject(Router);
    });

    afterEach(() => backend.verify());

    it('reports the route template of the previous page on navigation, never the address', async () => {
      const vitals = TestBed.inject(WebVitalsService);
      vitals.start();
      await router.navigateByUrl('/gyms/3f2a9c4e-0000-4000-8000-000000000001');
      await router.navigateByUrl('/plans');

      const request = backend.expectOne(VITALS_URL);
      expect(request.request.method).toBe('POST');
      expect(request.request.keepalive).toBe(true);
      expect(request.request.body.route).toBe('/gyms/:id');
      expect(JSON.stringify(request.request.body)).not.toContain('3f2a9c4e');
      expect(request.request.body.cls).toBe(0);
      request.flush(null, { status: 204, statusText: 'No Content' });
    });
  });
});
