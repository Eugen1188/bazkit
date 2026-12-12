import { QuantityPipe } from '../pipes/quantity.pipe';
import {
  Component,
  HostListener,
  OnDestroy,
  OnInit
} from '@angular/core';
import { Router } from '@angular/router';
import { Subscription, debounceTime, filter } from 'rxjs';
import { AuthService } from '../services/auth.service';
import { SavedListRealtimeService } from '../services/saved-list-realtime.service';

import {
  CommonModule
} from '@angular/common';

import {
  FormsModule
} from '@angular/forms';

import {
  SavedList
} from '../services/saved-list.service';

import {
  ShoppingList,
  ShoppingListItem,
  ShoppingListService
} from '../services/shopping-list.service';

import {
  ListShareService
} from '../services/list-share.service';

import {
  AddToShoppingListModalComponent
} from '../components/add-to-shopping-list-modal/add-to-shopping-list-modal.component';

import {
  AddProductModalComponent
} from '../components/add-product-modal/add-product-modal.component';

import {
  AddSavedListModalComponent
} from '../components/add-saved-list-modal/add-saved-list-modal.component';

import {
  AddRecipeIngredientsModalComponent
} from '../components/add-recipe-ingredients-modal/add-recipe-ingredients-modal.component';
import {
  ShoppingSorting,
  UserSettingsService
} from '../services/user-settings.service';
import { UiIconComponent } from '../components/ui-icon/ui-icon.component';


type ShoppingFilter = 'all' | 'open' | 'completed';

interface ShoppingCategoryGroup {
  key: string;
  label: string;
  order: number;
  items: ShoppingListItem[];
}


@Component({
  selector: 'app-shopping-list',

  standalone: true,

  imports: [
    UiIconComponent,
    QuantityPipe,
    CommonModule,
    FormsModule,
    AddToShoppingListModalComponent,
    AddProductModalComponent,
    AddSavedListModalComponent,
    AddRecipeIngredientsModalComponent
  ],

  templateUrl:
    './shopping-list.component.html',

  styleUrl:
    './shopping-list.component.scss'
})
export class ShoppingListComponent
  implements OnInit, OnDestroy {

  /** Die Einkaufsliste selbst (Titel, Mitglieder) – die Einträge stehen in items. */
  list: ShoppingList | null = null;

  private realtimeSubscription?: Subscription;
  private realtimeListId: number | null = null;

  items:
    ShoppingListItem[] = [];

  completedCount = 0;

  progress = 0;

  categoryGroups:
    ShoppingCategoryGroup[] = [];


  isLoading = true;

  isSaving = false;

  errorMessage = '';

  shareMessage = '';

  activeFilter: ShoppingFilter = 'all';

  editingNoteItemId: number | null = null;

  noteDraft = '';

  isSavingNote = false;

  noteError = '';


  isAddOptionsOpen =
    false;

  isAddProductOpen =
    false;

  isAddSavedListOpen =
    false;

  isAddRecipeOpen =
    false;

  isListMenuOpen =
    false;


  constructor(
    private shoppingListService:
      ShoppingListService,

    private listShareService:
      ListShareService,

    private userSettings:
      UserSettingsService,

    private readonly router: Router,

    private readonly authService: AuthService,

    private readonly realtime: SavedListRealtimeService
  ) { }


  ngOnDestroy(): void {
    this.realtimeSubscription?.unsubscribe();
  }


  get memberCount(): number {
    return this.list?.member_count ?? 1;
  }


  /** Öffnet die Liste mit dem Dialog "Gemeinsam nutzen". */
  openSharing(): void {
    if (!this.list) return;
    this.isListMenuOpen = false;
    this.router.navigate(['/main/saved-list', this.list.id], { queryParams: { collaborate: 1 } });
  }


  /**
   * Live-Abgleich: Hakt jemand anderes etwas ab oder fügt etwas hinzu, wird die
   * Liste neu geladen. Eigene Änderungen werden ignoriert, die sind schon da.
   */
  private watchList(listId: number): void {
    if (this.realtimeListId === listId) return;
    this.realtimeSubscription?.unsubscribe();
    this.realtimeListId = listId;
    const myId = this.authService.getCurrentUser()?.id;
    this.realtimeSubscription = this.realtime.events(listId).pipe(
      filter(event => event.type === 'saved-list.changed' && event.actor_id !== myId),
      debounceTime(400),
    ).subscribe(() => this.reloadQuietly());
  }


  private reloadQuietly(): void {
    this.shoppingListService.getShoppingList(true).subscribe({
      next: shoppingList => {
        this.list = shoppingList;
        this.replaceItems(shoppingList.items ?? []);
      },
      error: () => undefined,
    });
  }


  ngOnInit(): void {

    this.loadShoppingList();
  }


  loadShoppingList(): void {

    this.isLoading =
      true;

    this.errorMessage =
      '';


    this.shoppingListService
      .getShoppingList()
      .subscribe({

        next: (
          shoppingList
        ) => {

          this.list = shoppingList;
          this.watchList(shoppingList.id);

          this.replaceItems(
            shoppingList.items ?? []
          );

          this.isLoading =
            false;
        },


        error: (
          error
        ) => {

          console.error(
            'Einkaufsliste konnte nicht geladen werden:',
            error
          );

          this.errorMessage =
            'Die Einkaufsliste konnte nicht geladen werden.';

          this.isLoading =
            false;
        }

      });
  }


  openAddOptions(): void {

    this.isListMenuOpen =
      false;

    this.isAddOptionsOpen =
      true;
  }


  closeAllModals(): void {

    this.isAddOptionsOpen =
      false;

    this.isAddProductOpen =
      false;

    this.isAddSavedListOpen =
      false;

    this.isAddRecipeOpen =
      false;
  }


  openProductModal(): void {

    this.closeAllModals();

    this.isAddProductOpen =
      true;
  }


  openSavedListModal(): void {

    this.closeAllModals();

    this.isAddSavedListOpen =
      true;
  }


  openRecipeModal(): void {

    this.closeAllModals();

    this.isAddRecipeOpen =
      true;
  }


  toggleListMenu(
    event: MouseEvent
  ): void {

    event.stopPropagation();

    this.isListMenuOpen =
      !this.isListMenuOpen;
  }


  @HostListener(
    'document:click'
  )
  closeListMenu(): void {

    this.isListMenuOpen =
      false;
  }


  addSingleItem(
    item: ShoppingListItem
  ): void {

    this.replaceItems(
      [
        ...this.items,
        item
      ]
    );

    this.closeAllModals();
  }


  addSavedListToShoppingList(
    list: SavedList
  ): void {

    this.isSaving =
      true;

    this.errorMessage =
      '';


    this.shoppingListService
      .addSavedList(
        list.id
      )
      .subscribe({

        next: (
          shoppingList
        ) => {

          this.replaceItems(
            shoppingList.items ?? []
          );

          this.isSaving =
            false;

          this.closeAllModals();
        },


        error: (
          error
        ) => {

          console.error(
            'Gespeicherte Liste konnte nicht übernommen werden:',
            error
          );

          this.isSaving =
            false;

          this.errorMessage =
            'Die Liste konnte nicht zur Einkaufsliste hinzugefügt werden.';
        }

      });
  }


  recipeAdded(
    shoppingList: ShoppingList
  ): void {

    this.replaceItems(
      shoppingList.items ?? []
    );

    this.closeAllModals();
  }


  async shareShoppingList(): Promise<void> {

    this.isListMenuOpen =
      false;

    this.shareMessage =
      '';


    try {

      const result =
        await this.listShareService
          .shareList(
            'Einkaufsliste',
            this.items.map(
              item => ({
                name:
                  item.name,

                quantity:
                  item.quantity,

                unit:
                  item.unit,

                note:
                  item.note,

                isChecked:
                  item.is_checked
              })
            )
          );


      if (
        result === 'copied'
      ) {

        this.showShareMessage(
          'Liste wurde in die Zwischenablage kopiert.'
        );
      }

    } catch (
    error
    ) {

      console.error(
        'Liste konnte nicht geteilt werden:',
        error
      );

      this.showShareMessage(
        'Die Liste konnte nicht geteilt werden.'
      );
    }
  }


  private showShareMessage(
    message: string
  ): void {

    this.shareMessage =
      message;


    window.setTimeout(
      () => {

        if (
          this.shareMessage ===
          message
        ) {

          this.shareMessage =
            '';
        }

      },
      3000
    );
  }


  toggleItem(
    item: ShoppingListItem
  ): void {

    const newValue =
      !item.is_checked;


    this.shoppingListService
      .updateItem(
        item.id,
        {
          is_checked:
            newValue
        }
      )
      .subscribe({

        next: (
          updatedItem
        ) => {

          const index =
            this.items.findIndex(
              current =>
                current.id ===
                updatedItem.id
            );


          if (
            index !== -1
          ) {

            this.replaceItems(
              this.items.map(
                current =>
                  current.id === updatedItem.id
                    ? updatedItem
                    : current
              )
            );
          }
        },


        error: (
          error
        ) => {

          console.error(
            'Produktstatus konnte nicht gespeichert werden:',
            error
          );
        }

      });
  }


  startNoteEdit(
    item: ShoppingListItem
  ): void {

    if (this.isSavingNote) {
      return;
    }

    this.editingNoteItemId =
      item.id;

    this.noteDraft =
      item.note ?? '';

    this.noteError =
      '';

    window.setTimeout(() => {
      document
        .getElementById(`shopping-note-${item.id}`)
        ?.focus();
    });
  }


  cancelNoteEdit(): void {

    if (this.isSavingNote) {
      return;
    }

    this.editingNoteItemId =
      null;

    this.noteDraft =
      '';

    this.noteError =
      '';
  }


  saveNote(
    item: ShoppingListItem
  ): void {

    if (
      this.editingNoteItemId !== item.id ||
      this.isSavingNote
    ) {
      return;
    }

    const note =
      this.noteDraft.trim();

    this.isSavingNote =
      true;

    this.noteError =
      '';

    this.shoppingListService
      .updateItem(
        item.id,
        { note }
      )
      .subscribe({

        next: (
          updatedItem
        ) => {

          this.replaceItems(
            this.items.map(current =>
              current.id === updatedItem.id
                ? updatedItem
                : current
            )
          );

          this.isSavingNote =
            false;

          this.editingNoteItemId =
            null;

          this.noteDraft =
            '';
        },

        error: (
          error
        ) => {

          console.error(
            'Notiz konnte nicht gespeichert werden:',
            error
          );

          this.isSavingNote =
            false;

          this.noteError =
            'Die Notiz konnte nicht gespeichert werden.';
        }

      });
  }


  removeItem(
    item: ShoppingListItem
  ): void {

    if (this.editingNoteItemId === item.id) {
      this.cancelNoteEdit();
    }

    this.shoppingListService
      .deleteItem(
        item.id
      )
      .subscribe({

        next: () => {
          this.replaceItems(
            this.items.filter(
              current =>
                current.id !== item.id
            )
          );
        },


        error: (
          error
        ) => {

          console.error(
            'Produkt konnte nicht entfernt werden:',
            error
          );
        }

      });
  }


  clearShoppingList(): void {

    this.isListMenuOpen =
      false;


    if (
      this.items.length === 0
    ) {
      return;
    }


    const shouldClear =
      confirm(
        this.memberCount > 1
          ? `Alle Produkte entfernen? Die Liste bleibt mit ${this.memberCount - 1} ${this.memberCount === 2 ? 'Person' : 'Personen'} geteilt – auch bei ihnen wird sie leer.`
          : 'Möchtest du wirklich alle Produkte aus der Einkaufsliste entfernen?'
      );


    if (
      !shouldClear
    ) {
      return;
    }


    this.shoppingListService
      .clearShoppingList()
      .subscribe({

        next: () => {

          this.replaceItems([]);
        },


        error: (
          error
        ) => {

          console.error(
            'Einkaufsliste konnte nicht geleert werden:',
            error
          );
        }

      });
  }


  setFilter(filter: ShoppingFilter): void {
    this.activeFilter = filter;
    this.refreshDerivedState();
  }

  trackCategoryGroup(
    _index: number,
    group: ShoppingCategoryGroup
  ): string {
    return group.key;
  }


  trackShoppingItem(
    _index: number,
    item: ShoppingListItem
  ): number {
    return item.id;
  }


  private replaceItems(
    items: ShoppingListItem[]
  ): void {
    this.items = items;
    this.refreshDerivedState();
  }


  private refreshDerivedState(): void {
    this.completedCount = this.items.reduce(
      (count, item) =>
        count + Number(item.is_checked),
      0
    );

    this.progress = this.items.length === 0
      ? 0
      : Math.round(
        (
          this.completedCount /
          this.items.length
        ) * 100
      );

    const filteredItems = this.items.filter(item => {
      if (this.activeFilter === 'open') return !item.is_checked;
      if (this.activeFilter === 'completed') return item.is_checked;
      return true;
    });
    const sorting =
      this.userSettings.current.shopping_default_sorting;

    const useCategoryGroups =
      sorting === 'category';

    const groups = new Map<string, ShoppingCategoryGroup>();
    for (const item of filteredItems) {
      const key = useCategoryGroups
        ? item.shopping_category || 'other'
        : 'all';

      const group = groups.get(key) ?? {
        key,
        label: useCategoryGroups
          ? item.shopping_category_label || 'Sonstiges'
          : this.sortingLabel(sorting),
        order: useCategoryGroups
          ? item.shopping_category_order ?? 90
          : 0,
        items: []
      };
      group.items.push(item);
      groups.set(key, group);
    }
    this.categoryGroups = [...groups.values()]
      .sort((left, right) => left.order - right.order || left.label.localeCompare(right.label, 'de-DE'))
      .map(group => ({
        ...group,
        items: this.sortItems(group.items, sorting)
      }));
  }


  private sortItems(
    items: ShoppingListItem[],
    sorting: ShoppingSorting
  ): ShoppingListItem[] {
    const moveCompleted =
      this.userSettings.current.shopping_move_completed_to_bottom;

    return [...items].sort((left, right) => {
      const completionOrder = moveCompleted
        ? Number(left.is_checked) - Number(right.is_checked)
        : 0;

      if (completionOrder !== 0) return completionOrder;
      if (sorting === 'created') return right.id - left.id;
      return left.name.localeCompare(right.name, 'de-DE');
    });
  }


  private sortingLabel(sorting: ShoppingSorting): string {
    if (sorting === 'created') return 'Zuletzt hinzugefügt';
    return 'Alle Produkte';
  }
}
