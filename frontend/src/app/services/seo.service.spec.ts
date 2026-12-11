import { TestBed } from '@angular/core/testing';
import { Meta } from '@angular/platform-browser';
import { Router, provideRouter } from '@angular/router';
import { Component } from '@angular/core';

import { SeoService } from './seo.service';

@Component({ standalone: true, template: '' })
class BlankComponent {}

describe('SeoService', () => {
  let router: Router;
  let meta: Meta;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideRouter([
        { path: '', component: BlankComponent },
        { path: 'main/home', component: BlankComponent },
      ])],
    });
    router = TestBed.inject(Router);
    meta = TestBed.inject(Meta);
    TestBed.inject(SeoService).start();
  });

  it('lässt die Startseite indexieren und setzt die Canonical-URL', async () => {
    await router.navigateByUrl('/');
    expect(meta.getTag('name="robots"')?.content).toBe('index, follow');
    expect(document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]')?.href).toBe('https://bazkit.de/');
  });

  it('schließt den eingeloggten Bereich aus', async () => {
    await router.navigateByUrl('/main/home');
    expect(meta.getTag('name="robots"')?.content).toBe('noindex, nofollow');
  });
});
