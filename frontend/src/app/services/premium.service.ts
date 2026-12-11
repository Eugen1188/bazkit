import { Injectable } from '@angular/core';
import { Observable, map } from 'rxjs';

import { AIUsageService } from './ai-usage.service';


/**
 * Zentrale Stelle im Frontend für die Frage „Hat der Nutzer Premium?“.
 *
 * Die Antwort kommt vom Backend (Endpoint recipes/ai-usage/). Solange sie
 * noch nicht geladen ist, gilt der Nutzer als Premium: Das Backend sperrt die
 * Daten ohnehin selbst, das Frontend blendet nur die passenden Hinweise ein.
 */
@Injectable({ providedIn: 'root' })
export class PremiumService {
  readonly hasPremium$: Observable<boolean>;

  constructor(private readonly usageService: AIUsageService) {
    this.hasPremium$ = this.usageService.usage$.pipe(
      map(usage => usage?.is_premium ?? true)
    );
  }

  get hasPremium(): boolean {
    return this.usageService.current?.is_premium ?? true;
  }

  /** Lädt den Tarif (falls nötig) und meldet, ob der Nutzer Premium hat. */
  check(): Observable<boolean> {
    return this.usageService.load().pipe(map(usage => usage.is_premium));
  }

  ensureLoaded(): void {
    if (this.usageService.current) return;
    this.usageService.load().subscribe({ error: () => undefined });
  }

  static isPremiumRequired(error: unknown): boolean {
    const response = error as { status?: number; error?: { code?: string } };
    return response?.status === 403 && response?.error?.code === 'premium_required';
  }
}
