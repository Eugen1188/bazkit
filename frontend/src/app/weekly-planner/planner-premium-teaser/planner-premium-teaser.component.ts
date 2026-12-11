import { Component } from '@angular/core';
import { RouterLink } from '@angular/router';

import { UiCardDirective } from '../../components/ui-primitives/ui-primitives.directive';
import { UiIconComponent } from '../../components/ui-icon/ui-icon.component';


/** Premium-Vorschau, die Basis-Konten anstelle des Wochenplaners sehen. */
@Component({
  selector: 'app-planner-premium-teaser',
  standalone: true,
  imports: [RouterLink, UiCardDirective, UiIconComponent],
  templateUrl: './planner-premium-teaser.component.html',
  styleUrl: './planner-premium-teaser.component.scss',
})
export class PlannerPremiumTeaserComponent {
  readonly teaserDays = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'];
}
