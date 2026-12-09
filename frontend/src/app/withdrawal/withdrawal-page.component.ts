import { CommonModule } from '@angular/common';
import { Component } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Title } from '@angular/platform-browser';
import { RouterLink } from '@angular/router';

import { BrandLogoComponent } from '../components/brand-logo/brand-logo.component';
import { AuthService } from '../services/auth.service';
import { BillingService, WithdrawalPayload } from '../services/billing.service';


/**
 * Widerrufsfunktion nach § 356a BGB.
 *
 * Stufe 1 ist der überall verlinkte Button „Vertrag widerrufen“, Stufe 2 die
 * Schaltfläche „Widerruf bestätigen“ auf dieser Seite. Abgefragt werden nur
 * Name, Vertrag und E-Mail für die Eingangsbestätigung – kein Grund.
 */
@Component({
  selector: 'app-withdrawal-page',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, BrandLogoComponent],
  templateUrl: './withdrawal-page.component.html',
  styleUrl: '../cancellation/cancellation-page.component.scss',
})
export class WithdrawalPageComponent {
  readonly loggedIn: boolean;
  readonly backTarget: string;

  form: WithdrawalPayload = { name: '', email: '', contract: 'premium' };
  sending = false;
  confirmation = '';
  submittedAt: Date | null = null;
  error = '';

  constructor(
    private readonly billingService: BillingService,
    authService: AuthService,
    title: Title,
  ) {
    title.setTitle('Vertrag widerrufen | bazkit');
    this.loggedIn = authService.isLoggedIn();
    this.backTarget = this.loggedIn ? '/main/settings' : '/';
  }

  submit(): void {
    if (this.sending) return;
    this.sending = true;
    this.error = '';
    this.billingService.withdraw({ ...this.form }).subscribe({
      next: response => {
        this.sending = false;
        this.submittedAt = response.received_at ? new Date(response.received_at) : new Date();
        this.confirmation = response.message;
      },
      error: () => {
        this.sending = false;
        this.error =
          'Der Widerruf konnte gerade nicht übermittelt werden. Bitte versuche es erneut '
          + 'oder schreib an kontakt@ferchow-eugen.de.';
      },
    });
  }
}
