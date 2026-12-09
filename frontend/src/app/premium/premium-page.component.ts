import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Title } from '@angular/platform-browser';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { UiIconComponent } from '../components/ui-icon/ui-icon.component';
import {
  UiButtonDirective,
  UiCardDirective,
} from '../components/ui-primitives/ui-primitives.directive';
import { UiStateComponent } from '../components/ui-state/ui-state.component';
import {
  BillingPlan,
  BillingService,
  BillingStatus,
  PlanOffer,
} from '../services/billing.service';


interface Feature {
  label: string;
  free: string;
  premium: string;
}


@Component({
  selector: 'app-premium-page',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    RouterLink,
    UiButtonDirective,
    UiCardDirective,
    UiIconComponent,
    UiStateComponent,
  ],
  templateUrl: './premium-page.component.html',
  styleUrl: './premium-page.component.scss',
})
export class PremiumPageComponent implements OnInit {
  readonly features: Feature[] = [
    { label: 'Kalorien pro Portion', free: 'Ja', premium: 'Ja' },
    { label: 'Eiweiß, Kohlenhydrate, Fett, Ballaststoffe', free: '–', premium: 'Ja' },
    { label: 'Wochenplaner', free: 'Aktuelle Woche', premium: 'Alle Wochen' },
    { label: 'Automatischer Wochenplan', free: '–', premium: 'Ja' },
    { label: 'Einkaufsliste aus dem Wochenplan', free: '–', premium: 'Ja' },
    { label: 'KI-Rezepte pro Monat', free: '3', premium: '50' },
    { label: 'Einkaufslisten und eigene Rezepte', free: 'Unbegrenzt', premium: 'Unbegrenzt' },
  ];

  status: BillingStatus | null = null;
  offers: PlanOffer[] = [];
  selectedPlan: BillingPlan = 'yearly';
  loading = true;
  loadError = '';
  offersError = '';
  purchasing = false;
  purchaseError = '';
  purchaseSuccess = false;
  consentEarlyStart = false;
  managing = false;
  promoCode = '';
  redeeming = false;
  promoError = '';
  promoSuccess = '';

  checkoutCancelled = false;

  constructor(
    private readonly billingService: BillingService,
    private readonly route: ActivatedRoute,
    private readonly router: Router,
    title: Title,
  ) {
    title.setTitle('Premium | bazkit');
  }

  ngOnInit(): void {
    const params = this.route.snapshot.queryParamMap;
    const checkout = params.get('checkout');
    const sessionId = params.get('session_id');
    if (checkout) {
      // Parameter aus der Adresse entfernen, damit ein Neuladen nichts wiederholt.
      this.router.navigate([], { queryParams: {}, replaceUrl: true });
    }
    if (checkout === 'success' && sessionId) {
      this.confirmCheckout(sessionId);
      return;
    }
    this.checkoutCancelled = checkout === 'cancelled';
    this.load();
  }

  private confirmCheckout(sessionId: string): void {
    this.loading = true;
    this.billingService.sync(sessionId).subscribe({
      next: status => {
        this.purchaseSuccess = status.subscription.active;
        this.load();
      },
      error: () => {
        // Der Webhook schaltet Premium trotzdem frei, nur etwas später.
        this.purchaseSuccess = true;
        this.load();
      },
    });
  }

  get webPurchaseAllowed(): boolean {
    return this.billingService.webPurchaseAllowed;
  }

  get selectedOffer(): PlanOffer | undefined {
    return this.offers.find(offer => offer.plan === this.selectedPlan);
  }

  get canPurchase(): boolean {
    return Boolean(
      this.selectedOffer?.available
      && this.consentEarlyStart
      && !this.purchasing
    );
  }

  planLabel(plan: BillingPlan): string {
    return plan === 'yearly' ? 'Jährlich' : 'Monatlich';
  }

  planTerm(plan: BillingPlan): string {
    return plan === 'yearly'
      ? 'Erstlaufzeit 12 Monate, bis zum Ende der Erstlaufzeit jederzeit kündbar. '
        + 'Danach läuft das Abo unbefristet weiter, ist jederzeit mit einem Monat Frist kündbar '
        + 'und wird jährlich im Voraus berechnet; zu viel Bezahltes erstatten wir anteilig.'
      : 'Läuft monatlich und ist jederzeit zum Ende des laufenden Monats kündbar.';
  }

  load(): void {
    this.loading = true;
    this.loadError = '';
    this.billingService.getStatus().subscribe({
      next: status => {
        this.status = status;
        this.offers = [
          { plan: 'monthly', priceLabel: status.prices.monthly, available: false },
          { plan: 'yearly', priceLabel: status.prices.yearly, available: false },
        ];
        this.loading = false;
        this.loadOffers(status);
      },
      error: () => {
        this.loading = false;
        this.loadError = 'Der Abo-Status konnte nicht geladen werden.';
      },
    });
  }

  async purchase(): Promise<void> {
    if (!this.canPurchase) return;
    this.purchasing = true;
    this.purchaseError = '';
    try {
      if (this.status?.checkout === 'stripe') {
        const { url } = await firstValueFrom(
          this.billingService.startStripeCheckout(this.selectedPlan),
        );
        this.billingService.redirectTo(url);
        return;
      }
      const outcome = await this.billingService.purchase(this.selectedPlan);
      if (outcome === 'purchased') {
        this.purchaseSuccess = true;
        this.load();
      }
    } catch {
      this.purchaseError =
        'Der Kauf konnte nicht abgeschlossen werden. Es wurde nichts abgebucht. '
        + 'Bitte versuche es erneut.';
    } finally {
      this.purchasing = false;
    }
  }

  redeem(): void {
    const code = this.promoCode.trim();
    if (!code || this.redeeming) return;
    this.redeeming = true;
    this.promoError = '';
    this.promoSuccess = '';
    this.billingService.redeemCode(code).subscribe({
      next: status => {
        this.redeeming = false;
        this.status = status;
        this.promoCode = '';
        this.promoSuccess = 'Code eingelöst – Premium ist freigeschaltet.';
      },
      error: error => {
        this.redeeming = false;
        this.promoError = error?.error?.code?.[0]
          || (error?.status === 429
            ? 'Zu viele Versuche. Bitte versuche es später erneut.'
            : 'Der Code konnte gerade nicht eingelöst werden.');
      },
    });
  }

  openManagement(): void {
    if (this.managing) return;
    this.managing = true;
    this.billingService.managementUrl().subscribe({
      next: ({ url }) => {
        this.managing = false;
        window.location.assign(url);
      },
      error: () => {
        this.managing = false;
        this.purchaseError = 'Die Abo-Verwaltung ist gerade nicht erreichbar.';
      },
    });
  }

  private async loadOffers(status: BillingStatus): Promise<void> {
    this.offersError = '';
    try {
      this.offers = await this.billingService.loadOffers(status);
    } catch {
      this.offersError = 'Die Preise konnten gerade nicht geladen werden.';
    }
  }
}
