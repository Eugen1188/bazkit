import { CommonModule } from '@angular/common';
import { Component } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { catchError, from, map, mergeMap, of, switchMap, toArray } from 'rxjs';

import { UiIconComponent } from '../../components/ui-icon/ui-icon.component';
import { UiNumberInputDirective } from '../../components/ui-primitives/ui-primitives.directive';
import { ProductService, ProductSuggestion } from '../../services/product.service';
import { RecipePayload, RecipeService } from '../../services/recipe.service';
import { UserSettingsService } from '../../services/user-settings.service';
import { serializePreparationSteps } from '../preparation-steps';
import { ParsedIngredient, parseIngredientText } from './ingredient-parser';

/** Eine Zutatenzeile nach dem Abgleich mit dem Produktkatalog. */
interface ResolvedRow {
  parsed: ParsedIngredient;
  options: ProductSuggestion[];
  product: ProductSuggestion | null;
  quantity: number;
  unit: string;
}

const UNITS = ['Stück', 'g', 'kg', 'ml', 'Liter', 'EL', 'TL', 'Prise', 'Zehe', 'Scheibe', 'Dose', 'Packung', 'Becher', 'Bund', 'Glas', 'Tasse', 'Stange', 'Kopf', 'Blatt', 'Würfel', 'Kugel'];
/** Diese Einheiten lassen sich für jedes Produkt umrechnen. */
const UNIVERSAL_UNITS = new Set(['g', 'kg', 'ml', 'Liter']);


/**
 * Rezept in einer Minute: Name, Portionen und Zutaten als Text.
 *
 * Jede Zeile wird zerlegt ("200 g Mehl") und automatisch einem Produkt aus
 * dem Katalog zugeordnet – das braucht bazkit für Nährwerte und Preise. Vor
 * dem Speichern zeigen wir die Zuordnung, damit man Fehler korrigieren kann.
 * Bild, Schritte und Details lassen sich später in Ruhe ergänzen.
 */
@Component({
  selector: 'app-quick-recipe',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, UiIconComponent, UiNumberInputDirective],
  templateUrl: './quick-recipe.component.html',
  styleUrl: './quick-recipe.component.scss',
})
export class QuickRecipeComponent {
  readonly units = UNITS;
  readonly categories = [
    { value: 'breakfast', label: 'Frühstück' }, { value: 'lunch', label: 'Mittagessen' },
    { value: 'dinner', label: 'Abendessen' }, { value: 'snack', label: 'Snack' },
    { value: 'dessert', label: 'Dessert' }, { value: 'other', label: 'Sonstiges' },
  ];
  readonly placeholder = '500 g Hackfleisch\n2 Zwiebeln\n1 Dose Tomaten\n2 EL Olivenöl\nSalz';

  name = '';
  servings: number;
  category = 'dinner';
  ingredientText = '';
  stepsText = '';

  rows: ResolvedRow[] = [];
  resolving = false;
  saving = false;
  error = '';

  constructor(
    private readonly router: Router,
    private readonly recipes: RecipeService,
    private readonly products: ProductService,
    settings: UserSettingsService,
  ) {
    this.servings = settings.current.recipe_default_portions || 2;
  }

  get reviewing(): boolean {
    return this.rows.length > 0;
  }

  get unmatched(): number {
    return this.rows.filter(row => !row.product).length;
  }

  /** Schritt 1 → 2: Zeilen zerlegen und Produkte zuordnen. */
  checkIngredients(): void {
    this.error = '';
    if (!this.name.trim()) {
      this.error = 'Gib deinem Rezept bitte einen Namen.';
      return;
    }
    const parsed = parseIngredientText(this.ingredientText);
    if (!parsed.length) {
      this.error = 'Schreib mindestens eine Zutat in das Feld – eine pro Zeile.';
      return;
    }

    this.resolving = true;
    from(parsed).pipe(
      // Höchstens 3 Suchen gleichzeitig, Reihenfolge danach wiederherstellen.
      mergeMap((entry, index) => this.products.searchProductResults(entry.name, true).pipe(
        map(result => ({ index, entry, options: result.products.slice(0, 5) })),
        catchError(() => of({ index, entry, options: [] as ProductSuggestion[] })),
      ), 3),
      toArray(),
    ).subscribe(results => {
      this.rows = results
        .sort((a, b) => a.index - b.index)
        .map(({ entry, options }) => this.toRow(entry, options));
      this.resolving = false;
    });
  }

  private toRow(parsed: ParsedIngredient, options: ProductSuggestion[]): ResolvedRow {
    const product = options[0] ?? null;
    const row: ResolvedRow = { parsed, options, product, quantity: parsed.quantity ?? 1, unit: 'Stück' };
    this.applyUnit(row);
    return row;
  }

  /** Passende Einheit: die geschriebene, wenn das Produkt sie kennt, sonst die des Produkts. */
  private applyUnit(row: ResolvedRow): void {
    const known = row.product?.available_units ?? [];
    const wanted = row.parsed.unit;
    if (wanted && (UNIVERSAL_UNITS.has(wanted) || known.includes(wanted) || !known.length)) {
      row.unit = wanted;
    } else if (!wanted && row.parsed.quantity === null && known.includes('Prise')) {
      row.unit = 'Prise';
    } else {
      row.unit = row.product?.default_unit || wanted || 'Stück';
    }
  }

  chooseProduct(row: ResolvedRow, index: number): void {
    row.product = index >= 0 ? row.options[index] : null;
    this.applyUnit(row);
  }

  productIndex(row: ResolvedRow): number {
    return row.product ? row.options.indexOf(row.product) : -1;
  }

  removeRow(index: number): void {
    this.rows.splice(index, 1);
  }

  backToText(): void {
    this.rows = [];
    this.error = '';
  }

  /** Schritt 2: externe Produkte übernehmen und Rezept speichern. */
  save(): void {
    this.error = '';
    const rows = this.rows.filter(row => row.product);
    if (!rows.length) {
      this.error = 'Mindestens eine Zutat muss einem Produkt zugeordnet sein.';
      return;
    }
    if (this.unmatched) {
      this.error = 'Ordne bitte alle Zutaten einem Produkt zu oder entferne sie.';
      return;
    }
    if (rows.some(row => !row.quantity || row.quantity <= 0)) {
      this.error = 'Bitte gib für jede Zutat eine Menge größer als null an.';
      return;
    }

    this.saving = true;
    from(rows).pipe(
      mergeMap(row => this.products.persistExternalProduct(row.product!).pipe(
        map(product => ({ row, product })),
      ), 3),
      toArray(),
      switchMap(saved => {
        const byRow = new Map(saved.map(entry => [entry.row, entry.product]));
        const steps = this.stepsText.split(/\r?\n/).map(line => line.trim()).filter(Boolean);
        const payload: RecipePayload = {
          name: this.name.trim(),
          description: '',
          servings: Math.max(1, Math.round(this.servings || 1)),
          preparation_time: null,
          category: this.category,
          instructions: steps.length ? serializePreparationSteps(steps) : '',
          notes: '',
          image_position_x: 50,
          image_position_y: 50,
          image_zoom: 100,
          ingredients: rows.map(row => {
            const product = byRow.get(row)!;
            return { product: product.id, name: product.name, quantity: row.quantity, unit: row.unit, note: '' };
          }),
        };
        return this.recipes.createRecipe(payload);
      }),
    ).subscribe({
      next: recipe => {
        this.saving = false;
        this.router.navigate(['/main/recipe-list', recipe.id], { queryParams: { neu: 1 } });
      },
      error: error => {
        this.saving = false;
        const detail = error?.error;
        this.error = detail?.detail || detail?.name?.[0] || detail?.instructions?.[0]
          || 'Das Rezept konnte nicht gespeichert werden. Prüfe die Zutaten und versuche es erneut.';
      },
    });
  }
}
