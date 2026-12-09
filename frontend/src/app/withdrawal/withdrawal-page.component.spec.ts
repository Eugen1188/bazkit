import { ComponentFixture, TestBed } from '@angular/core/testing';
import { of } from 'rxjs';

import { appTestProviders } from '../test-providers';
import { BillingService } from '../services/billing.service';
import { WithdrawalPageComponent } from './withdrawal-page.component';


describe('WithdrawalPageComponent', () => {
  let fixture: ComponentFixture<WithdrawalPageComponent>;
  let billing: jasmine.SpyObj<BillingService>;

  beforeEach(async () => {
    localStorage.clear();
    billing = jasmine.createSpyObj<BillingService>('BillingService', ['withdraw']);
    billing.withdraw.and.returnValue(of({
      message: 'Dein Widerruf ist eingegangen.',
      received_at: '2026-12-09T10:15:00Z',
    }));

    await TestBed.configureTestingModule({
      imports: [WithdrawalPageComponent],
      providers: [...appTestProviders(), { provide: BillingService, useValue: billing }],
    }).compileComponents();

    fixture = TestBed.createComponent(WithdrawalPageComponent);
    fixture.detectChanges();
  });

  it('uses the labels required by § 356a BGB and asks for no reason', () => {
    const element: HTMLElement = fixture.nativeElement;
    expect(element.querySelector('h1')?.textContent).toContain('Vertrag widerrufen');
    expect(element.querySelector('button[type="submit"]')?.textContent).toContain('Widerruf bestätigen');
    expect(element.querySelector('textarea')).toBeNull();
  });

  it('submits name, contract and e-mail and shows the receipt', () => {
    const component = fixture.componentInstance;
    component.form = { name: 'Eva', email: 'eva@example.com', contract: 'premium_yearly' };
    component.submit();
    fixture.detectChanges();

    expect(billing.withdraw).toHaveBeenCalledWith({
      name: 'Eva', email: 'eva@example.com', contract: 'premium_yearly',
    });
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Widerruf eingegangen');
  });
});
