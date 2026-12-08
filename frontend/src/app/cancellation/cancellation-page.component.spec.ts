import { ComponentFixture, TestBed } from '@angular/core/testing';
import { of } from 'rxjs';

import { appTestProviders } from '../test-providers';
import { BillingService } from '../services/billing.service';
import { CancellationPageComponent } from './cancellation-page.component';


describe('CancellationPageComponent', () => {
  let fixture: ComponentFixture<CancellationPageComponent>;
  let billing: jasmine.SpyObj<BillingService>;

  beforeEach(async () => {
    localStorage.clear();
    billing = jasmine.createSpyObj<BillingService>('BillingService', ['cancel']);
    billing.cancel.and.returnValue(of({ message: 'Deine Kündigung ist eingegangen.' }));

    await TestBed.configureTestingModule({
      imports: [CancellationPageComponent],
      providers: [...appTestProviders(), { provide: BillingService, useValue: billing }],
    }).compileComponents();

    fixture = TestBed.createComponent(CancellationPageComponent);
    fixture.detectChanges();
  });

  it('is labelled as required by § 312k BGB', () => {
    const element: HTMLElement = fixture.nativeElement;
    expect(element.querySelector('h1')?.textContent).toContain('Verträge hier kündigen');
    expect(element.querySelector('button[type="submit"]')?.textContent).toContain('Jetzt kündigen');
  });

  it('submits the cancellation and shows the confirmation with time', () => {
    const component = fixture.componentInstance;
    component.form.name = 'Eva Muster';
    component.form.email = 'eva@example.com';
    component.submit();
    fixture.detectChanges();

    expect(billing.cancel).toHaveBeenCalledWith(jasmine.objectContaining({
      name: 'Eva Muster',
      email: 'eva@example.com',
      cancellation_type: 'ordinary',
    }));
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Kündigung eingegangen');
    expect(text).toContain('Uhr');
  });
});
