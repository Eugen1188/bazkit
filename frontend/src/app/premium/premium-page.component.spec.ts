import { ComponentFixture, TestBed } from '@angular/core/testing';
import { of } from 'rxjs';

import { appTestProviders } from '../test-providers';
import { BillingService, BillingStatus } from '../services/billing.service';
import { PremiumPageComponent } from './premium-page.component';


function status(overrides: Partial<BillingStatus> = {}): BillingStatus {
  return {
    billing_available: true,
    checkout: 'revenuecat',
    enforcement_enabled: true,
    premium: false,
    manual_premium: false,
    subscription: {
      active: false,
      premium_until: null,
      will_renew: null,
      store: '',
      product_id: '',
      managed_on_web: false,
    },
    revenuecat: { web_api_key: 'rcb_test', app_user_id: 'abc', entitlement: 'bazkit_premium' },
    promo: { premium_until: null },
    prices: { monthly: '2,99 €', yearly: '24,99 €' },
    ...overrides,
  };
}


describe('PremiumPageComponent', () => {
  let fixture: ComponentFixture<PremiumPageComponent>;
  let billing: jasmine.SpyObj<BillingService>;

  async function setup(billingStatus: BillingStatus): Promise<void> {
    billing = jasmine.createSpyObj<BillingService>(
      'BillingService',
      ['getStatus', 'loadOffers', 'purchase', 'managementUrl', 'redeemCode', 'startStripeCheckout', 'redirectTo', 'sync'],
      { webPurchaseAllowed: true },
    );
    billing.getStatus.and.returnValue(of(billingStatus));
    billing.loadOffers.and.resolveTo([
      { plan: 'monthly', priceLabel: '2,99 €', available: true },
      { plan: 'yearly', priceLabel: '24,99 €', available: true },
    ]);
    billing.purchase.and.resolveTo('purchased');

    await TestBed.configureTestingModule({
      imports: [PremiumPageComponent],
      providers: [...appTestProviders(), { provide: BillingService, useValue: billing }],
    }).compileComponents();

    fixture = TestBed.createComponent(PremiumPageComponent);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  }

  it('requires the explicit consent before buying', async () => {
    await setup(status());
    const component = fixture.componentInstance;
    const button: HTMLButtonElement = fixture.nativeElement.querySelector('.buy-button');

    expect(button.textContent).toContain('Zahlungspflichtig abonnieren');
    expect(button.disabled).toBeTrue();

    component.consentEarlyStart = true;
    fixture.detectChanges();
    expect(button.disabled).toBeFalse();

    await component.purchase();
    expect(billing.purchase).toHaveBeenCalledWith('yearly');
    expect(component.purchaseSuccess).toBeTrue();
  });

  it('shows the price with the small business note', async () => {
    await setup(status());
    const text = fixture.nativeElement.textContent as string;
    expect(text).toContain('24,99 €');
    expect(text).toContain('§ 19 UStG');
    expect(text).toContain('Verträge hier kündigen');
  });

  it('shows the running subscription instead of the checkout', async () => {
    await setup(status({
      premium: true,
      subscription: {
        active: true,
        premium_until: '2027-01-08T10:00:00Z',
        will_renew: true,
        store: 'rc_billing',
        product_id: 'monthly',
        managed_on_web: true,
      },
    }));
    const element: HTMLElement = fixture.nativeElement;
    expect(element.querySelector('.buy-button')).toBeNull();
    expect(element.textContent).toContain('verlängert sich automatisch');
  });

  it('does not offer a checkout while billing is not configured', async () => {
    await setup(status({ billing_available: false }));
    expect(fixture.nativeElement.querySelector('.buy-button')).toBeNull();
    expect(fixture.nativeElement.textContent).toContain('in Kürze');
  });

  it('redeems a promo code and shows the promo status', async () => {
    await setup(status());
    billing.redeemCode.and.returnValue(of(status({
      premium: true,
      promo: { premium_until: '2027-03-09T10:00:00Z' },
    })));
    const component = fixture.componentInstance;
    component.promoCode = ' bazkit-test ';
    component.redeem();
    fixture.detectChanges();

    expect(billing.redeemCode).toHaveBeenCalledWith('bazkit-test');
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Freischalt-Code aktiv bis');
    expect(text).toContain('09.03.2027');
  });

  it('opens the Stripe checkout when Stripe is configured', async () => {
    await setup(status({ checkout: 'stripe' }));
    billing.startStripeCheckout.and.returnValue(of({ url: 'https://checkout.stripe.com/c' }));
    const component = fixture.componentInstance;
    component.consentEarlyStart = true;
    await component.purchase();

    expect(billing.startStripeCheckout).toHaveBeenCalledWith('yearly');
    expect(billing.redirectTo).toHaveBeenCalledWith('https://checkout.stripe.com/c');
    expect(billing.purchase).not.toHaveBeenCalled();
  });
});
