import { CommonModule } from '@angular/common';
import { Component } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { catchError, forkJoin, of } from 'rxjs';

import { RecipeService, RecipeSummary } from '../../services/recipe.service';
import { FriendEntry, FriendsService } from '../../services/friends.service';
import { UiNumberInputDirective } from '../../components/ui-primitives/ui-primitives.directive';

import {
  CreateSavedListPayload,
  SavedListService
} from '../../services/saved-list.service';

import { UiIconComponent } from '../../components/ui-icon/ui-icon.component';
import { UserSettingsService } from '../../services/user-settings.service';
import { UiQuantityInputComponent } from '../../components/ui-quantity-input/ui-quantity-input.component';


interface Product {
  id?: number;
  product?: number | null;
  name: string;
  quantity: number;
  unit: string;
  note?: string;
}


@Component({
  selector: 'app-create-list',

  standalone: true,

  imports: [
    CommonModule,
    FormsModule,
    UiIconComponent,
    UiNumberInputDirective,
    UiQuantityInputComponent
  ],

  templateUrl:
    './create-list.component.html',

  styleUrl:
    './create-list.component.scss'
})
export class CreateListComponent {

  listName = '';

  productName = '';

  productQuantity:
    number | null = 1;

  productUnit =
    'Stück';

  productNote = '';

  products:
    Product[] = [];


  isSaving =
    false;

  // Rezept übernehmen
  recipes: RecipeSummary[] = [];
  recipesLoaded = false;
  selectedRecipeId: number | null = null;
  recipeServings = 2;
  recipeImporting = false;
  recipeNotice = '';

  // Gemeinsam nutzen
  friends: FriendEntry[] = [];
  selectedFriendIds = new Set<number>();
  inviteEmails = '';

  errorMessage =
    '';


  units = [
    'Stück',
    'Stange',
    'Kopf',
    'Blatt',
    'Kugel',
    'Würfel',
    'g',
    'kg',
    'ml',
    'Liter',
    'EL',
    'TL',
    'Packung',
    'Dose',
    'Glas',
    'Becher',
    'Bund',
    'Prise',
    'Zehe',
    'Scheibe',
    'Tasse'
  ];

  constructor(
    private router:
      Router,

    private savedListService:
      SavedListService,

    private userSettings:
      UserSettingsService,

    private recipeService:
      RecipeService,

    private friendsService:
      FriendsService
  ) {

    this.productUnit =
      this.userSettings.current.shopping_default_unit;

    this.recipeService.getRecipeSummaries().subscribe({
      next: recipes => {
        this.recipes = recipes;
        this.recipesLoaded = true;
      },
      error: () => { this.recipesLoaded = true; },
    });
    this.friendsService.overview().subscribe({
      next: overview => { this.friends = overview.friends; },
      error: () => { this.friends = []; },
    });
  }


  toggleFriend(userId: number): void {
    if (this.selectedFriendIds.has(userId)) this.selectedFriendIds.delete(userId);
    else this.selectedFriendIds.add(userId);
  }


  /** Zutaten eines Rezepts (umgerechnet auf die Portionen) zur Liste hinzufügen. */
  importRecipe(): void {
    const recipeId = this.selectedRecipeId;
    if (!recipeId || this.recipeImporting) return;
    this.recipeImporting = true;
    this.recipeNotice = '';
    this.recipeService.getRecipe(recipeId).subscribe({
      next: recipe => {
        const servings = Math.max(1, Math.min(50, Number(this.recipeServings) || recipe.servings || 1));
        const factor = servings / Math.max(1, recipe.servings || 1);
        let added = 0;
        for (const ingredient of recipe.ingredients ?? []) {
          const quantity = ingredient.quantity ? Math.round(ingredient.quantity * factor * 100) / 100 : 1;
          const existing = this.products.find(item =>
            item.name.toLocaleLowerCase('de') === ingredient.name.toLocaleLowerCase('de')
            && item.unit === ingredient.unit
          );
          if (existing) {
            existing.quantity = Math.round((existing.quantity + quantity) * 100) / 100;
          } else {
            this.products.push({
              product: ingredient.product ?? null,
              name: ingredient.name,
              quantity,
              unit: ingredient.unit || 'Stück',
              note: ingredient.note || `für ${recipe.name}`,
            });
          }
          added++;
        }
        this.recipeImporting = false;
        this.selectedRecipeId = null;
        this.recipeNotice = `${added} Zutaten aus „${recipe.name}“ übernommen.`;
      },
      error: () => {
        this.recipeImporting = false;
        this.recipeNotice = 'Das Rezept konnte nicht geladen werden.';
      },
    });
  }


  addProduct(): void {

    const name =
      this.productName
        .trim();

    if (
      !name ||
      this.productQuantity === null ||
      this.productQuantity <= 0 ||
      !this.productUnit
    ) {
      return;
    }


    this.products.push({
      product: null,

      name,

      quantity:
        this.productQuantity,

      unit:
        this.productUnit,

      note:
        this.productNote.trim()
    });


    this.resetProductForm();
  }


  removeProduct(
    index: number
  ): void {

    this.products.splice(
      index,
      1
    );
  }


  createList(): void {

    const trimmedListName =
      this.listName
        .trim();


    if (
      !trimmedListName
    ) {

      this.errorMessage =
        'Bitte geben Sie einen Listennamen ein.';

      return;
    }


    const payload:
      CreateSavedListPayload = {

      title:
        trimmedListName,

      items:
        this.products.map(
          product => ({

            ...product,

            product:
              product.product ?? null,

            name:
              product.name,

            quantity:
              product.quantity,

            unit:
              product.unit,

            note: product.note ?? ''
          })
        )
    };


    this.isSaving =
      true;

    this.errorMessage =
      '';


    this.savedListService
      .createSavedList(
        payload
      )
      .subscribe({

        next: (created) => {
          this.shareAfterCreate(created.id);
        },


        error: (
          error
        ) => {

          console.error(
            'Fehler beim Erstellen der Liste:',
            error
          );

          this.isSaving =
            false;


          if (
            error.status === 401
          ) {

            this.errorMessage =
              'Ihre Sitzung ist abgelaufen. Bitte melden Sie sich erneut an.';

            return;
          }


          if (
            error.error?.title
          ) {

            this.errorMessage =
              error.error.title[0];

            return;
          }


          this.errorMessage =
            'Die Liste konnte nicht erstellt werden.';
        }

      });
  }


  cancel(): void {

    this.router.navigate([
      '/main/saved-list'
    ]);
  }


  private resetProductForm(): void {

    this.productName =
      '';

    this.productQuantity =
      1;

    this.productUnit =
      this.userSettings.current.shopping_default_unit;

    this.productNote =
      '';

  }



  /** Nach dem Erstellen: Freunde hinzufügen und E-Mail-Einladungen senden, dann zur Liste. */
  private shareAfterCreate(listId: number): void {
    const emails = this.inviteEmails
      .split(/[\s,;]+/)
      .map(email => email.trim().toLowerCase())
      .filter(email => email.includes('@'))
      .slice(0, 10);
    const requests = [
      ...[...this.selectedFriendIds].map(userId =>
        this.savedListService.addFriendToList(listId, userId).pipe(catchError(() => of(null)))
      ),
      ...emails.map(email =>
        this.savedListService.inviteToList(listId, email, 'editor').pipe(catchError(() => of(null)))
      ),
    ];
    const done = () => {
      this.isSaving = false;
      this.router.navigate(['/main/saved-list', listId]);
    };
    if (!requests.length) {
      done();
      return;
    }
    forkJoin(requests).subscribe({ next: done, error: done });
  }
}
