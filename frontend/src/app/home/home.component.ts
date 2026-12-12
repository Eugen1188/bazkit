import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { catchError, forkJoin, of } from 'rxjs';

import { UiIconComponent } from '../components/ui-icon/ui-icon.component';
import { AuthService } from '../services/auth.service';
import { RecipeService } from '../services/recipe.service';
import { ShoppingList, ShoppingListService } from '../services/shopping-list.service';
import { UserSettingsService } from '../services/user-settings.service';
import { PlannerMealType, WeeklyPlanEntry, WeeklyPlannerService } from '../services/weekly-planner.service';

interface DayCard {
  iso: string;
  label: string;
  dayNumber: string;
  isToday: boolean;
  meals: WeeklyPlanEntry[];
}

interface NextStep {
  icon: string;
  title: string;
  text: string;
  link: string;
  queryParams?: Record<string, string | number>;
  action: string;
}

const MEAL_ORDER: Record<PlannerMealType, number> = { breakfast: 0, lunch: 1, dinner: 2 };
const WEEKDAYS = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'];


function isoDate(date: Date): string {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
}


/**
 * Startseite nach dem Login: "Diese Woche" auf einen Blick.
 *
 * Zeigt die geplanten Gerichte von Montag bis Sonntag, den Stand der
 * Einkaufsliste und genau einen sinnvollen nächsten Schritt. Neue Konten
 * werden einmalig zum geführten Start (/main/start) geschickt.
 */
@Component({
  selector: 'app-home',
  standalone: true,
  imports: [CommonModule, RouterLink, UiIconComponent],
  templateUrl: './home.component.html',
  styleUrl: './home.component.scss',
})
export class HomeComponent implements OnInit {
  loading = true;
  firstName = '';
  days: DayCard[] = [];
  list: ShoppingList | null = null;
  recipeCount = 0;
  plannedCount = 0;

  constructor(
    private readonly router: Router,
    private readonly auth: AuthService,
    private readonly settings: UserSettingsService,
    private readonly planner: WeeklyPlannerService,
    private readonly shoppingList: ShoppingListService,
    private readonly recipes: RecipeService,
  ) {}

  ngOnInit(): void {
    this.firstName = this.auth.getCurrentUser()?.first_name?.trim() ?? '';

    this.settings.load().subscribe({
      next: settings => {
        // Nur umleiten, wenn man noch auf der Startseite ist – nicht, wenn
        // man inzwischen schon woanders hin geklickt hat.
        if (settings.onboarding_completed === false && this.router.url.startsWith('/main/home')) {
          this.router.navigate(['/main/start'], { replaceUrl: true });
        }
      },
      error: () => undefined,
    });

    const days = this.buildWeek();
    forkJoin({
      entries: this.planner.getEntries(days[0].iso, days[6].iso).pipe(catchError(() => of([] as WeeklyPlanEntry[]))),
      list: this.shoppingList.getShoppingList().pipe(catchError(() => of(null))),
      recipes: this.recipes.getRecipeSummaries().pipe(catchError(() => of([]))),
    }).subscribe(({ entries, list, recipes }) => {
      for (const entry of entries) {
        days.find(day => day.iso === entry.date)?.meals.push(entry);
      }
      days.forEach(day => day.meals.sort((a, b) => MEAL_ORDER[a.meal_type] - MEAL_ORDER[b.meal_type]));
      this.days = days;
      this.plannedCount = entries.length;
      this.list = list;
      this.recipeCount = recipes.length;
      this.loading = false;
    });
  }

  get greeting(): string {
    const hour = new Date().getHours();
    const base = hour < 11 ? 'Guten Morgen' : hour < 18 ? 'Hallo' : 'Guten Abend';
    return this.firstName ? `${base}, ${this.firstName}` : base;
  }

  get openItems(): number {
    return this.list ? this.list.items.filter(item => !item.is_checked).length : 0;
  }

  get memberCount(): number {
    return this.list?.member_count ?? 1;
  }

  get today(): DayCard | undefined {
    return this.days.find(day => day.isToday);
  }

  /** Genau ein Vorschlag – das, was als Nächstes am meisten bringt. */
  get nextStep(): NextStep {
    if (!this.plannedCount) {
      return {
        icon: 'calendar', title: 'Plane deine Woche',
        text: 'Lege ein paar Gerichte in die Woche – die Zutaten kommen mit einem Klick auf die Einkaufsliste.',
        link: '/main/weekly-planner', action: 'Woche planen',
      };
    }
    if (this.openItems === 0) {
      return {
        icon: 'shopping-cart', title: 'Einkaufsliste aus dem Plan',
        text: 'Deine Gerichte stehen. Übernimm jetzt die Zutaten auf die Einkaufsliste.',
        link: '/main/weekly-planner', action: 'Zutaten übernehmen',
      };
    }
    if (this.memberCount < 2) {
      return {
        icon: 'user-plus', title: 'Gemeinsam einkaufen',
        text: 'Lade Partner, Familie oder WG ein – ihr seht beide sofort, was schon im Wagen ist.',
        link: this.list ? `/main/saved-list/${this.list.id}` : '/main/shopping-list',
        queryParams: { collaborate: 1 }, action: 'Jemanden einladen',
      };
    }
    if (!this.recipeCount) {
      return {
        icon: 'chef-hat', title: 'Dein erstes eigenes Rezept',
        text: 'Speichere ein Lieblingsgericht – Name und Zutaten genügen.',
        link: '/main/recipe-list/create', action: 'Rezept anlegen',
      };
    }
    return {
      icon: 'sparkles', title: 'Neue Ideen gesucht?',
      text: 'Stöbere in den Rezepten der Community und übernimm, was dir schmeckt.',
      link: '/main/community', action: 'Community öffnen',
    };
  }

  private buildWeek(): DayCard[] {
    const now = new Date();
    const monday = new Date(now);
    monday.setHours(12, 0, 0, 0);
    monday.setDate(now.getDate() - ((now.getDay() + 6) % 7));
    const todayIso = isoDate(now);
    return WEEKDAYS.map((label, index) => {
      const date = new Date(monday);
      date.setDate(monday.getDate() + index);
      const iso = isoDate(date);
      return { iso, label, dayNumber: String(date.getDate()), isToday: iso === todayIso, meals: [] };
    });
  }
}
