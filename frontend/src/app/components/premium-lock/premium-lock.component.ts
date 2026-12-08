import { Component, Input } from '@angular/core';


/**
 * Kleines Schloss mit „Premium“, das anstelle eines gesperrten Werts steht
 * (z. B. Eiweiß oder Fett im Basis-Konto).
 */
@Component({
  selector: 'app-premium-lock',
  standalone: true,
  template: `
    <span class="premium-lock" [attr.title]="title" [attr.aria-label]="title">
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <rect x="5" y="11" width="14" height="10" rx="2"></rect>
        <path d="M8 11V8a4 4 0 0 1 8 0v3"></path>
      </svg>
      {{ label }}
    </span>
  `,
  styles: [`
    .premium-lock {
      display: inline-flex;
      align-items: center;
      gap: 0.25em;
      font-size: 0.85em;
      font-weight: 600;
      white-space: nowrap;
      color: var(--accent-color, #c77d2b);
    }

    svg {
      width: 1em;
      height: 1em;
      fill: none;
      stroke: currentColor;
      stroke-width: 2;
      stroke-linecap: round;
      stroke-linejoin: round;
    }
  `],
})
export class PremiumLockComponent {
  @Input() label = 'Premium';
  @Input() title = 'In Premium enthalten';
}
