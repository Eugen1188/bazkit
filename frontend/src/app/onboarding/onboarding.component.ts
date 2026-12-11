import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { catchError, concatMap, from, last, of, toArray } from 'rxjs';

import { UiIconComponent } from '../components/ui-icon/ui-icon.component';
import { CommunityPost } from '../models/community.model';
import { CommunityService } from '../services/community.service';
import { SavedListService } from '../services/saved-list.service';
import { ShoppingListService } from '../services/shopping-list.service';
import { UserSettingsService } from '../services/user-settings.service';

type Step = 'household' | 'recipes' | 'done';
const MAX_RECIPES = 5;


/**
 * Geführter Start für neue Konten.
 *
 * 1. Mit wem kaufst du ein? – lädt auf Wunsch direkt in die Einkaufsliste ein.
 * 2. Was gibt's diese Woche? – Gerichte aus der Community antippen.
 * 3. Fertig – die Einkaufsliste ist schon gefüllt.
 *
 * Jeder Schritt lässt sich überspringen. Am Ende (oder beim Überspringen)
 * merken wir uns im Konto, dass der Start erledigt ist.
 */
@Component({
  selector: 'app-onboarding',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, UiIconComponent],
  templateUrl: './onboarding.component.html',
  styleUrl: './onboarding.component.scss',
})
export class OnboardingComponent implements OnInit {
  readonly maxRecipes = MAX_RECIPES;
  step: Step = 'household';

  together: boolean | null = null;
  emails: string[] = [''];
  inviting = false;
  inviteError = '';
  invitedCount = 0;

  recipes: CommunityPost[] = [];
  recipesLoading = true;
  selected = new Set<number>();
  adding = false;
  addError = '';
  addedProducts = 0;

  private primaryListId: number | null = null;

  constructor(
    private readonly router: Router,
    private readonly shoppingList: ShoppingListService,
    private readonly savedLists: SavedListService,
    private readonly community: CommunityService,
    private readonly settings: UserSettingsService,
  ) {}

  ngOnInit(): void {
    this.shoppingList.getShoppingList(true).subscribe({
      next: list => this.primaryListId = list.id,
      error: () => undefined,
    });
    this.community.getPosts('recipe', '', 0, 12).subscribe({
      next: posts => {
        this.recipes = posts.filter(post => post.recipe);
        this.recipesLoading = false;
      },
      error: () => this.recipesLoading = false,
    });
  }

  get stepNumber(): number {
    return { household: 1, recipes: 2, done: 3 }[this.step];
  }

  // Schritt 1 ---------------------------------------------------------------

  addEmailField(): void {
    if (this.emails.length < 3) this.emails = [...this.emails, ''];
  }

  trackIndex(index: number): number {
    return index;
  }

  continueFromHousehold(): void {
    const emails = this.emails.map(email => email.trim()).filter(Boolean);
    if (!this.together || !emails.length) {
      this.step = 'recipes';
      return;
    }
    if (!this.primaryListId) {
      this.inviteError = 'Deine Einkaufsliste wird noch vorbereitet. Bitte versuche es gleich noch einmal.';
      return;
    }

    const listId = this.primaryListId;
    this.inviting = true;
    this.inviteError = '';
    from(emails).pipe(
      concatMap(email => this.savedLists.inviteToList(listId, email, 'editor').pipe(
        catchError(() => of(null)),
      )),
      toArray(),
    ).subscribe(results => {
      this.inviting = false;
      this.invitedCount = results.filter(Boolean).length;
      if (this.invitedCount < emails.length) {
        this.inviteError = 'Nicht alle Einladungen konnten verschickt werden. Prüfe die E-Mail-Adressen.';
        return;
      }
      this.step = 'recipes';
    });
  }

  // Schritt 2 ---------------------------------------------------------------

  toggle(recipeId: number): void {
    if (this.selected.has(recipeId)) {
      this.selected.delete(recipeId);
    } else if (this.selected.size < MAX_RECIPES) {
      this.selected.add(recipeId);
    }
    this.selected = new Set(this.selected);
  }

  addSelectedRecipes(): void {
    const ids = [...this.selected];
    if (!ids.length) {
      this.finish();
      return;
    }
    this.adding = true;
    this.addError = '';
    // Nacheinander, damit gleiche Zutaten sauber in einer Liste landen.
    // Vorräte wie Salz und Öl lassen wir weg ([] = keine Vorratszutaten).
    from(ids).pipe(
      concatMap(id => this.shoppingList.addRecipe(id, [])),
      last(),
    ).subscribe({
      next: list => {
        this.adding = false;
        this.addedProducts = list.items.filter(item => !item.is_checked).length;
        this.finish();
      },
      error: () => {
        this.adding = false;
        this.addError = 'Die Zutaten konnten nicht übernommen werden. Bitte versuche es erneut.';
      },
    });
  }

  // Schritt 3 ---------------------------------------------------------------

  finish(): void {
    this.step = 'done';
    this.settings.completeOnboarding().subscribe({ error: () => undefined });
  }

  skipAll(): void {
    this.settings.completeOnboarding().subscribe({ error: () => undefined });
    this.router.navigate(['/main/home']);
  }
}
