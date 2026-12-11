import { DOCUMENT } from '@angular/common';
import { Inject, Injectable } from '@angular/core';
import { Meta, Title } from '@angular/platform-browser';
import { NavigationEnd, Router } from '@angular/router';
import { filter } from 'rxjs';

const ORIGIN = 'https://bazkit.de';

interface PublicPage {
  title?: string;
  description: string;
}

/**
 * Öffentliche Seiten, die in Suchmaschinen erscheinen sollen. Alles andere
 * (der eingeloggte Bereich, Einladungs- und Passwortlinks) bekommt "noindex".
 * Titel setzen hier nur Seiten, die das nicht schon selbst tun.
 */
const PUBLIC_PAGES: Record<string, PublicPage> = {
  '/': {
    title: 'bazkit – Essenswoche planen, Einkaufsliste automatisch',
    description: 'Mit bazkit planst du eure Essenswoche aus Rezepten und bekommst die passende Einkaufsliste automatisch – allein oder gemeinsam mit Partner, Familie oder WG. Kostenlos starten.',
  },
  '/register': {
    title: 'Kostenlos registrieren | bazkit',
    description: 'Erstelle dein kostenloses bazkit-Konto und plane Rezepte, Essenswoche und Einkaufslisten gemeinsam.',
  },
  '/impressum': { description: 'Impressum von bazkit.' },
  '/datenschutz': { description: 'Datenschutzerklärung von bazkit: welche Daten wir verarbeiten und warum.' },
  '/agb': { description: 'Nutzungsbedingungen von bazkit, inklusive Premium-Abo.' },
};


@Injectable({ providedIn: 'root' })
export class SeoService {
  constructor(
    private readonly router: Router,
    private readonly meta: Meta,
    private readonly title: Title,
    @Inject(DOCUMENT) private readonly document: Document,
  ) {}

  start(): void {
    this.router.events
      .pipe(filter((event): event is NavigationEnd => event instanceof NavigationEnd))
      .subscribe(event => this.apply(event.urlAfterRedirects));
  }

  private apply(url: string): void {
    const path = (url.split(/[?#]/)[0] || '/').replace(/\/+$/, '') || '/';
    const page = PUBLIC_PAGES[path];

    if (!page) {
      this.meta.updateTag({ name: 'robots', content: 'noindex, nofollow' });
      this.document.head.querySelector('link[rel="canonical"]')?.remove();
      return;
    }

    this.meta.updateTag({ name: 'robots', content: 'index, follow' });
    this.meta.updateTag({ name: 'description', content: page.description });
    this.meta.updateTag({ property: 'og:url', content: ORIGIN + (path === '/' ? '/' : path) });
    if (page.title) this.title.setTitle(page.title);
    this.setCanonical(ORIGIN + (path === '/' ? '/' : path));
  }

  private setCanonical(href: string): void {
    let link = this.document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]');
    if (!link) {
      link = this.document.createElement('link');
      link.rel = 'canonical';
      this.document.head.appendChild(link);
    }
    link.href = href;
  }
}
