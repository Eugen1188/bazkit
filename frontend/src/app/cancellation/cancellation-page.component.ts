import { CommonModule } from '@angular/common';
import { Component } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Title } from '@angular/platform-browser';
import { RouterLink } from '@angular/router';

import { BrandLogoComponent } from '../components/brand-logo/brand-logo.component';
import { AuthService } from '../services/auth.service';
import { BillingService, CancellationPayload } from '../services/billing.service';


/**
 * Kündigungsbutton nach § 312k BGB.
 *
 * Die Seite ist ohne Anmeldung erreichbar. Zuerst gibt man an, wer kündigt
 * und welchen Vertrag, danach bestätigt man mit „Jetzt kündigen“.
 */
@Component({
  selector: 'app-cancellation-page',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, BrandLogoComponent],
  templateUrl: './cancellation-page.component.html',
  styleUrl: './cancellation-page.component.scss',
})
export class CancellationPageComponent {
  readonly loggedIn: boolean;
  readonly backTarget: string;

  form: CancellationPayload = {
    name: '',
    email: '',
    cancellation_type: 'ordinary',
    reason: '',
  };
  sending = false;
  confirmation = '';
  submittedAt: Date | null = null;
  error = '';

  constructor(
    private readonly billingService: BillingService,
    authService: AuthService,
    title: Title,
  ) {
    title.setTitle('Verträge hier kündigen | bazkit');
    this.loggedIn = authService.isLoggedIn();
    this.backTarget = this.loggedIn ? '/main/settings' : '/';
  }

  submit(): void {
    if (this.sending) return;
    this.sending = true;
    this.error = '';
    this.billingService.cancel({ ...this.form }).subscribe({
      next: response => {
        this.sending = false;
        this.submittedAt = new Date();
        this.confirmation = response.message;
      },
      error: () => {
        this.sending = false;
        this.error =
          'Die Kündigung konnte gerade nicht übermittelt werden. Bitte versuche es erneut '
          + 'oder schreib an kontakt@ferchow-eugen.de.';
      },
    });
  }
}
