import { HttpClient } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable, firstValueFrom, tap } from 'rxjs';

import { apiEndpoint, isNativeApp } from '../config/api.config';
import { AIUsageService } from './ai-usage.service';


export interface BillingStatus {
  billing_available: boolean;
  checkout: 'stripe' | 'revenuecat' | '';
  enforcement_enabled: boolean;
  premium: boolean;
  manual_premium: boolean;
  subscription: {
    active: boolean;
    premium_until: string | null;
    will_renew: boolean | null;
    store: string;
    product_id: string;
    managed_on_web: boolean;
  };
  revenuecat: {
    web_api_key: string;
    app_user_id: string;
    entitlement: string;
  };
  promo: {
    premium_until: string | null;
  };
  prices: {
    monthly: string;
    yearly: string;
  };
}

export type BillingPlan = 'monthly' | 'yearly';

export interface PlanOffer {
  plan: BillingPlan;
  priceLabel: string;
  available: boolean;
}

export interface CancellationPayload {
  name: string;
  email: string;
  cancellation_type: 'ordinary' | 'extraordinary';
  reason?: string;
}

export interface WithdrawalPayload {
  name: string;
  email: string;
  contract: 'premium_monthly' | 'premium_yearly' | 'premium';
}

export type PurchaseOutcome = 'purchased' | 'cancelled';

// Nur der Typ, damit das RevenueCat-SDK (rund 1 MB) erst auf der
// Premium-Seite geladen wird und nicht beim Start der App.
type PurchasesModule = typeof import('@revenuecat/purchases-js');
type PurchasesInstance = InstanceType<PurchasesModule['Purchases']>;
type RcPackage = NonNullable<
  Awaited<ReturnType<PurchasesInstance['getOfferings']>>['current']
>['availablePackages'][number];


@Injectable({ providedIn: 'root' })
export class BillingService {
  private readonly apiUrl = apiEndpoint('billing');
  private purchases: PurchasesInstance | null = null;
  private configuredFor = '';
  private packages = new Map<BillingPlan, RcPackage>();

  constructor(
    private readonly http: HttpClient,
    private readonly usageService: AIUsageService,
  ) {
    window.addEventListener('bazkit:logout', () => this.reset());
  }

  /** Käufe im Web sind in den Store-Apps nicht erlaubt (Apple/Google-Regeln). */
  get webPurchaseAllowed(): boolean {
    return !isNativeApp();
  }

  getStatus(): Observable<BillingStatus> {
    return this.http.get<BillingStatus>(`${this.apiUrl}/status/`);
  }

  sync(sessionId?: string): Observable<BillingStatus> {
    const body = sessionId ? { session_id: sessionId } : {};
    return this.http.post<BillingStatus>(`${this.apiUrl}/sync/`, body).pipe(
      tap(() => this.refreshUsage()),
    );
  }

  /** Öffnet den Stripe-Checkout (Karte, PayPal, Apple/Google Pay). */
  startStripeCheckout(plan: BillingPlan): Observable<{ url: string }> {
    return this.http.post<{ url: string }>(`${this.apiUrl}/checkout/`, { plan });
  }

  redirectTo(url: string): void {
    window.location.assign(url);
  }

  redeemCode(code: string): Observable<BillingStatus> {
    return this.http.post<BillingStatus>(`${this.apiUrl}/redeem/`, { code }).pipe(
      tap(() => this.refreshUsage()),
    );
  }

  managementUrl(): Observable<{ url: string }> {
    return this.http.post<{ url: string }>(`${this.apiUrl}/manage-url/`, {});
  }

  cancel(payload: CancellationPayload): Observable<{ message: string }> {
    return this.http.post<{ message: string }>(`${this.apiUrl}/cancellations/`, payload);
  }

  withdraw(payload: WithdrawalPayload): Observable<{ message: string; received_at: string }> {
    return this.http.post<{ message: string; received_at: string }>(
      `${this.apiUrl}/withdrawals/`, payload,
    );
  }

  /**
   * Lädt das SDK und die Preise aus RevenueCat. Fehlt ein Paket, bleibt der
   * Preis aus dem Backend stehen und der Kauf-Button ist deaktiviert.
   */
  async loadOffers(status: BillingStatus): Promise<PlanOffer[]> {
    const offers: PlanOffer[] = [
      { plan: 'monthly', priceLabel: status.prices.monthly, available: false },
      { plan: 'yearly', priceLabel: status.prices.yearly, available: false },
    ];
    if (!status.billing_available || !this.webPurchaseAllowed) return offers;
    if (status.checkout === 'stripe') {
      // Preise kommen aus dem Backend, bezahlt wird im Stripe-Checkout.
      return offers.map(offer => ({ ...offer, available: true }));
    }

    const purchases = await this.ensureConfigured(status);
    const offerings = await purchases.getOfferings({ currency: 'EUR' });
    const current = offerings.current;
    this.packages.clear();
    const monthly = current?.monthly ?? null;
    const yearly = current?.annual ?? null;
    if (monthly) this.packages.set('monthly', monthly);
    if (yearly) this.packages.set('yearly', yearly);

    return offers.map(offer => {
      const rcPackage = this.packages.get(offer.plan);
      if (!rcPackage) return offer;
      return {
        ...offer,
        priceLabel: rcPackage.webBillingProduct.currentPrice.formattedPrice,
        available: true,
      };
    });
  }

  /**
   * Öffnet den Bezahldialog von RevenueCat (Stripe). Danach wird der Stand
   * sofort vom Backend geholt, damit Premium ohne Warten aktiv ist.
   */
  async purchase(plan: BillingPlan, email?: string): Promise<PurchaseOutcome> {
    const rcPackage = this.packages.get(plan);
    if (!this.purchases || !rcPackage) {
      throw new Error('Dieses Abo ist gerade nicht verfügbar.');
    }
    const module = await this.loadModule();
    try {
      await this.purchases.purchase({
        rcPackage,
        customerEmail: email || undefined,
        selectedLocale: 'de',
        defaultLocale: 'de',
      });
    } catch (error) {
      if (
        error instanceof module.PurchasesError
        && error.errorCode === module.ErrorCode.UserCancelledError
      ) {
        return 'cancelled';
      }
      throw error;
    }
    await firstValueFrom(this.sync());
    return 'purchased';
  }

  private refreshUsage(): void {
    this.usageService.load(true).subscribe({ error: () => undefined });
  }

  private loadModule(): Promise<PurchasesModule> {
    return import('@revenuecat/purchases-js');
  }

  private async ensureConfigured(status: BillingStatus): Promise<PurchasesInstance> {
    const { web_api_key: apiKey, app_user_id: appUserId } = status.revenuecat;
    if (!apiKey || !appUserId) {
      throw new Error('Die Bezahlung ist noch nicht eingerichtet.');
    }
    const key = `${apiKey}:${appUserId}`;
    if (this.purchases && this.configuredFor === key) return this.purchases;

    const { Purchases } = await this.loadModule();
    if (this.purchases && this.configuredFor !== key) {
      await this.purchases.changeUser(appUserId);
    } else {
      this.purchases = Purchases.configure({ apiKey, appUserId });
    }
    this.configuredFor = key;
    return this.purchases;
  }

  private reset(): void {
    this.packages.clear();
    this.configuredFor = '';
    // Beim nächsten Login wird über changeUser auf das neue Konto gewechselt.
  }
}
