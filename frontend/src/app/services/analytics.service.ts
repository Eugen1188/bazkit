import { DOCUMENT } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { Inject, Injectable } from '@angular/core';

import { apiEndpoint } from '../config/api.config';


export interface PublicConfig {
  analytics: {
    script_url: string;
    website_id: string;
  } | null;
}


/**
 * Lädt das Statistik-Skript von Umami (selbst gehostet, ohne Cookies).
 *
 * Ob und wohin gezählt wird, steht in der .env des Servers und kommt über
 * /public-config/. Ist dort nichts eingetragen, passiert hier nichts.
 * Seitenwechsel innerhalb der App erkennt Umami selbst.
 */
@Injectable({ providedIn: 'root' })
export class AnalyticsService {
  private started = false;

  constructor(
    private readonly http: HttpClient,
    @Inject(DOCUMENT) private readonly document: Document,
  ) {}

  init(): void {
    if (this.started) return;
    this.started = true;

    this.http.get<PublicConfig>(apiEndpoint('public-config/')).subscribe({
      next: config => this.injectScript(config.analytics),
      // Statistik ist nie so wichtig, dass ein Fehler die App stören darf.
      error: () => undefined,
    });
  }

  private injectScript(analytics: PublicConfig['analytics']): void {
    if (!analytics?.script_url || !analytics.website_id) return;
    if (!analytics.script_url.startsWith('https://')) return;
    if (this.document.querySelector('script[data-bazkit-analytics]')) return;

    const script = this.document.createElement('script');
    script.defer = true;
    script.src = analytics.script_url;
    script.setAttribute('data-website-id', analytics.website_id);
    // Wer im Browser „Do Not Track“ eingestellt hat, wird nicht gezählt.
    script.setAttribute('data-do-not-track', 'true');
    script.setAttribute('data-bazkit-analytics', '');
    this.document.head.appendChild(script);
  }
}
