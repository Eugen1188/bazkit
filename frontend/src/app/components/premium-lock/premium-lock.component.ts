import { Component, Input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { NgTemplateOutlet } from '@angular/common';


/**
 * Kleines Schloss mit „Premium“, das anstelle eines gesperrten Werts steht
 * (z. B. Eiweiß oder Fett im Basis-Konto).
 */
@Component({
  selector: 'app-premium-lock',
  standalone: true,
  imports: [RouterLink, NgTemplateOutlet],
  template: `
    @if (linked) {
      <a class="premium-lock" routerLink="/main/premium" [attr.title]="title" [attr.aria-label]="title + ' – mehr erfahren'" (click)="$event.stopPropagation()">
        <ng-container *ngTemplateOutlet="content"></ng-container>
      </a>
    } @else {
      <span class="premium-lock" [attr.title]="title" [attr.aria-label]="title">
        <ng-container *ngTemplateOutlet="content"></ng-container>
      </span>
    }
    <ng-template #content>
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <rect x="5" y="11" width="14" height="10" rx="2"></rect>
        <path d="M8 11V8a4 4 0 0 1 8 0v3"></path>
      </svg>
      {{ label }}
    </ng-template>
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
      text-decoration: none;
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
  /** In Buttons auf false setzen: Links in Buttons sind kein gültiges HTML. */
  @Input() linked = true;
}
