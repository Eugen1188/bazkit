import { Component, output } from '@angular/core';
import { RouterLink } from '@angular/router';

import { UiCardDirective } from '../../components/ui-primitives/ui-primitives.directive';
import { UiIconComponent } from '../../components/ui-icon/ui-icon.component';


/**
 * Premium-Vorschau für Basis-Konten, wenn sie eine andere als die aktuelle
 * Woche öffnen. Die aktuelle Woche bleibt kostenlos.
 */
@Component({
  selector: 'app-planner-premium-teaser',
  standalone: true,
  imports: [RouterLink, UiCardDirective, UiIconComponent],
  templateUrl: './planner-premium-teaser.component.html',
  styleUrl: './planner-premium-teaser.component.scss',
})
export class PlannerPremiumTeaserComponent {
  readonly teaserDays = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'];

  /** Wird ausgelöst, wenn der Nutzer zur kostenlosen aktuellen Woche zurück will. */
  readonly currentWeek = output<void>();
}
