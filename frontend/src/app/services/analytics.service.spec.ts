import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { AnalyticsService } from './analytics.service';


describe('AnalyticsService', () => {
  let service: AnalyticsService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(AnalyticsService);
    http = TestBed.inject(HttpTestingController);
    document.querySelectorAll('script[data-bazkit-analytics]').forEach(node => node.remove());
  });

  afterEach(() => {
    http.verify();
    document.querySelectorAll('script[data-bazkit-analytics]').forEach(node => node.remove());
  });

  it('loads nothing when analytics is not configured', () => {
    service.init();
    http.expectOne(request => request.url.endsWith('public-config/')).flush({ analytics: null });

    expect(document.querySelector('script[data-bazkit-analytics]')).toBeNull();
  });

  it('adds the Umami script with the configured website id', () => {
    service.init();
    http.expectOne(request => request.url.endsWith('public-config/')).flush({
      analytics: {
        script_url: 'https://stats.bazkit.de/script.js',
        website_id: 'abc-123',
      },
    });

    const script = document.querySelector('script[data-bazkit-analytics]') as HTMLScriptElement;
    expect(script.src).toBe('https://stats.bazkit.de/script.js');
    expect(script.getAttribute('data-website-id')).toBe('abc-123');
    expect(script.getAttribute('data-do-not-track')).toBe('true');
  });

  it('refuses non-https script addresses', () => {
    service.init();
    http.expectOne(request => request.url.endsWith('public-config/')).flush({
      analytics: { script_url: 'http://example.com/x.js', website_id: 'abc' },
    });

    expect(document.querySelector('script[data-bazkit-analytics]')).toBeNull();
  });
});
