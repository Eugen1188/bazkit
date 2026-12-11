import { CommonModule } from '@angular/common';
import { Component, HostListener, inject } from '@angular/core';
import { Router, RouterLink } from '@angular/router';

import { BrandLogoComponent } from '../components/brand-logo/brand-logo.component';
import { UiDialogDirective } from '../components/ui-primitives/ui-primitives.directive';
import { AuthService } from '../services/auth.service';
import { UiIconComponent } from '../components/ui-icon/ui-icon.component';

interface LandingGate {
  title: string;
  description: string;
  returnUrl: string;
}

export type PreviewKind = 'shopping' | 'recipes' | 'planner' | 'community';

interface FeaturePreview {
  kind: PreviewKind;
  kicker: string;
  title: string;
  description: string;
  plan: string;
  returnUrl: string;
}

/** Inhalte der Vorschau-Fenster. Die Beispieldaten stehen im Template. */
const FEATURE_PREVIEWS: Record<PreviewKind, FeaturePreview> = {
  shopping: {
    kind: 'shopping',
    kicker: 'EINKAUFEN',
    title: 'Einkaufsliste',
    description: 'Produkte mit Mengen und Notizen, nach Bereichen sortiert und gemeinsam abhakbar.',
    plan: 'Kostenlos – auch gemeinsam mit anderen.',
    returnUrl: '/main/shopping-list',
  },
  recipes: {
    kind: 'recipes',
    kicker: 'SAMMELN',
    title: 'Rezepte',
    description: 'Eigene Rezepte anlegen, Portionen anpassen und Zutaten mit einem Klick auf die Liste setzen.',
    plan: 'Kostenlos inklusive Kalorien · Eiweiß, Kohlenhydrate, Fett und Ballaststoffe mit Premium.',
    returnUrl: '/main/recipe-list',
  },
  planner: {
    kind: 'planner',
    kicker: 'PLANEN',
    title: 'Wochenplaner',
    description: 'Gerichte auf die Tage verteilen und daraus die Einkaufsliste für die ganze Woche erstellen.',
    plan: 'Aktuelle Woche kostenlos · weitere Wochen und automatische Planung mit Premium.',
    returnUrl: '/main/weekly-planner',
  },
  community: {
    kind: 'community',
    kicker: 'ENTDECKEN',
    title: 'Community',
    description: 'Rezepte und Listen anderer entdecken, bewerten und in deine Sammlung übernehmen.',
    plan: 'Kostenlos lesen, bewerten und teilen.',
    returnUrl: '/main/community',
  },
};

@Component({
  selector: 'app-landing',
  standalone: true,
  imports: [
    UiIconComponent,
    CommonModule,
    RouterLink,
    BrandLogoComponent,
    UiDialogDirective,
  ],
  templateUrl: './landing.component.html',
  styleUrl: './landing.component.scss',
})
export class LandingComponent {
  private readonly authService = inject(AuthService);
  private readonly router = inject(Router);

  readonly isLoggedIn = this.authService.isLoggedIn();
  readonly currentYear = new Date().getFullYear();

  activeGate: LandingGate | null = null;
  activePreview: FeaturePreview | null = null;

  readonly previewWeek = [
    { day: 'Mo', meal: 'Linsen-Curry' },
    { day: 'Di', meal: 'Ofengemüse mit Feta' },
    { day: 'Mi', meal: 'Spaghetti Bolognese' },
    { day: 'Do', meal: 'Reste vom Mittwoch' },
    { day: 'Fr', meal: 'Gemüse-Wraps' },
    { day: 'Sa', meal: 'Chili con Carne' },
    { day: 'So', meal: 'Pfannkuchen' },
  ];

  readonly previewPosts = [
    { title: 'Schnelle Gemüse-Lasagne', meta: '4,8 ★ · 12 Bewertungen' },
    { title: 'Meal-Prep für 5 Tage', meta: 'Liste · 23 Produkte' },
    { title: 'Ofen-Hähnchen mit Kartoffeln', meta: '4,6 ★ · 8 Bewertungen' },
  ];

  /** Zeigt Nicht-Angemeldeten eine Vorschau statt sofort einer Login-Sperre. */
  openPreview(kind: PreviewKind): void {
    const preview = FEATURE_PREVIEWS[kind];
    if (this.isLoggedIn) {
      void this.router.navigateByUrl(preview.returnUrl);
      return;
    }
    this.activeGate = null;
    this.activePreview = preview;
  }

  openFeature(
    title: string,
    description: string,
    returnUrl: string,
  ): void {
    if (this.isLoggedIn) {
      void this.router.navigateByUrl(returnUrl);
      return;
    }

    this.activeGate = { title, description, returnUrl };
  }

  closeGate(): void {
    this.activeGate = null;
    this.activePreview = null;
  }

  scrollToFeatures(): void {
    document.getElementById('funktionen')?.scrollIntoView({
      behavior: 'smooth',
      block: 'start',
    });
  }

  @HostListener('document:keydown.escape')
  closeGateWithEscape(): void {
    this.closeGate();
  }
}
