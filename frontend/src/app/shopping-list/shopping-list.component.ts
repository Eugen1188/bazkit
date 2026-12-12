import { QuantityPipe } from '../pipes/quantity.pipe';
import {
  Component,
  HostListener,
  OnDestroy,
  OnInit
} from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { Subscription, debounceTime, filter } from 'rxjs';
import { ListCollaborationDialogComponent } from '../components/list-collaboration-dialog/list-collaboration-dialog.component';
import { AuthService } from '../services/auth.service';
import { SavedListRealtimeService } from '../services/saved-list-realtime.service';

import {
  CommonModule
} from '@angular/common';

import {
  FormsModule
} from '@angular/forms';

import {
  SavedList,
  SavedListService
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
    AddRecipeIngredientsModalComponent,
    ListCollaborationDialogComponent,
    RouterLink
  ],

  templateUrl:
    './shopping-list.component.html',

  styleUrl:
    './shopping-list.component.scss'
})
export class ShoppingListComponent
  implements OnInit, OnDestroy {

  /** Die Liste selbst (Titel, Mitglieder, Rechte) – die Einträge stehen in items. */
  list: ShoppingList | null = null;

  /**
   * Welche Liste angezeigt wird: null = die Einkaufsliste des Kontos
   * (Menüpunkt "Einkauf"), sonst eine Liste aus "Meine Listen".
   * Beide nutzen dieselbe Ansicht.
   */
  listId: number | null = null;

  isCollaborationOpen = false;
  isOffline = !navigator.onLine;
  isRealtimeConnected = false;
  private isSyncingOffline = false;
  private routeSubscription?: Subscription;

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

    private readonly realtime: SavedListRealtimeService,

    private readonly route: ActivatedRoute,

    private readonly savedListService: SavedListService
  ) { }


  ngOnDestroy(): void {
    this.realtimeSubscription?.unsubscribe();
    this.routeSubscription?.unsubscribe();
  }


  get canEdit(): boolean {
    return this.list?.can_edit !== false;
  }


  get isOwner(): boolean {
    return this.list?.is_owner !== false;
  }


  /** Geteilte Liste eines anderen, die man noch nicht als Einkaufsliste nutzt. */
  get suggestAsShoppingList(): boolean {
    return Boolean(this.list && !this.list.is_primary && !this.list.is_owner && this.list.can_edit);
  }


  get memberCount(): number {
    return this.list?.member_count ?? 1;
  }


  /** Dialog "Gemeinsam nutzen" öffnen. */
  openSharing(): void {
    if (!this.list) return;
    this.isListMenuOpen = false;
    this.isCollaborationOpen = true;
  }


  /** Diese Liste wird zur Einkaufsliste ("Einkauf") des eigenen Kontos. */
  useAsShoppingList(): void {
    if (!this.list) return;
    this.isListMenuOpen = false;
    const listId = this.list.id;
    this.shoppingListService.setPrimaryList(listId).subscribe({
      next: () => {
        if (this.list?.id === listId) this.list = { ...this.list, is_primary: true };
        this.showShareMessage('Das ist jetzt deine Einkaufsliste unter „Einkauf“.');
      },
      error: error => this.showShareMessage(error?.error?.detail || 'Das hat leider nicht geklappt.'),
    });
  }


  editList(): void {
    if (!this.list) return;
    this.isListMenuOpen = false;
    this.router.navigate(['/main/saved-list', this.list.id, 'edit']);
  }


  deleteList(): void {
    if (!this.list?.is_owner || this.list.is_primary) return;
    this.isListMenuOpen = false;
    if (!confirm(`Möchtest du „${this.list.title}“ wirklich löschen?`)) return;
    this.savedListService.deleteSavedList(this.list.id).subscribe({
      next: () => this.router.navigate(['/main/saved-list']),
      error: () => this.showShareMessage('Die Liste konnte nicht gelöscht werden.'),
    });
  }


  leaveList(): void {
    if (!this.list || this.list.is_owner) return;
    this.isListMenuOpen = false;
    if (!confirm(`Möchtest du die gemeinsame Liste „${this.list.title}“ verlassen?`)) return;
    const wasPrimary = this.list.is_primary;
    this.savedListService.leaveList(this.list.id).subscribe({
      next: () => {
        if (wasPrimary) this.shoppingListService.invalidate();
        this.router.navigate(['/main/saved-list']);
      },
      error: error => this.showShareMessage(error?.error?.detail || 'Die Liste konnte nicht verlassen werden.'),
    });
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
    const events = this.realtime.events(listId);
    this.realtimeSubscription = events.subscribe(event => {
      if (event.type === 'connected') {
        this.isRealtimeConnected = true;
        this.syncOfflineToggles();
      } else if (event.type === 'disconnected') {
        this.isRealtimeConnected = false;
      } else if (event.action === 'list.deleted') {
        this.showShareMessage('Diese Liste wurde gelöscht.');
        this.router.navigate(['/main/saved-list']);
      }
    });
    this.realtimeSubscription.add(events.pipe(
      filter(event => event.type === 'saved-list.changed' && event.actor_id !== myId && event.action !== 'list.deleted'),
      debounceTime(400),
    ).subscribe(() => this.reloadQuietly()));
  }


  // --- Offline: Häkchen merken und später übertragen -------------------------

  @HostListener('window:online')
  handleOnline(): void {
    this.isOffline = false;
    this.syncOfflineToggles();
  }


  @HostListener('window:offline')
  handleOffline(): void {
    this.isOffline = true;
  }


  private queueOfflineToggle(item: ShoppingListItem, checked: boolean, message: string): void {
    if (!this.list) return;
    this.savedListService.queueSavedListToggle(this.list.id, item.id, checked);
    this.isOffline = true;
    this.replaceItems(this.items.map(current => current.id === item.id ? { ...current, is_checked: checked } : current));
    this.showShareMessage(message);
  }


  private syncOfflineToggles(): void {
    if (!this.list || this.isSyncingOffline || !navigator.onLine) return;
    const pending = this.savedListService.getPendingToggles(this.list.id);
    if (!pending.length) {
      this.reloadQuietly();
      return;
    }
    this.isSyncingOffline = true;
    const next = (index: number): void => {
      if (index >= pending.length) {
        this.isSyncingOffline = false;
        this.showShareMessage('Offline-Änderungen wurden synchronisiert.');
        this.reloadQuietly();
        return;
      }
      const change = pending[index];
      this.savedListService.toggleSavedListItem(change.listId, change.itemId, change.isChecked).subscribe({
        next: () => {
          this.savedListService.removePendingToggle(change.listId, change.itemId);
          next(index + 1);
        },
        error: error => {
          if (error?.status === 403 || error?.status === 404) {
            this.savedListService.removePendingToggle(change.listId, change.itemId);
            next(index + 1);
            return;
          }
          this.isSyncingOffline = false;
          this.isOffline = true;
        },
      });
    };
    next(0);
  }


  reloadQuietly(): void {
    this.shoppingListService.getShoppingList(true, this.listId).subscribe({
      next: shoppingList => {
        this.list = shoppingList;
        this.isOffline = false;
        this.replaceItems(this.withPendingToggles(shoppingList));
      },
      error: error => {
        if (error?.status === 403 || error?.status === 404) {
          this.showShareMessage('Du hast keinen Zugriff mehr auf diese Liste.');
          this.router.navigate(['/main/saved-list']);
        } else {
          this.isOffline = true;
        }
      },
    });
  }


  /** Noch nicht übertragene Häkchen über die Serverdaten legen. */
  private withPendingToggles(list: ShoppingList): ShoppingListItem[] {
    const pending = new Map(
      this.savedListService.getPendingToggles(list.id).map(change => [change.itemId, change.isChecked])
    );
    return (list.items ?? []).map(item => pending.has(item.id) ? { ...item, is_checked: pending.get(item.id)! } : item);
  }


  ngOnInit(): void {
    // Dieselbe Ansicht für /main/shopping-list (Einkaufsliste) und
    // /main/saved-list/:id (jede andere Liste). Beim Wechsel zwischen Listen
    // bleibt die Komponente bestehen, deshalb auf Parameteränderungen hören.
    this.routeSubscription = this.route.paramMap.subscribe(params => {
      const id = Number(params.get('id'));
      this.listId = Number.isFinite(id) && id > 0 ? id : null;
      this.list = null;
      this.realtimeListId = null;
      this.realtimeSubscription?.unsubscribe();
      this.isCollaborationOpen = this.route.snapshot.queryParamMap.get('collaborate') === '1';
      this.loadShoppingList();
    });
  }


  loadShoppingList(): void {

    this.isLoading =
      true;

    this.errorMessage =
      '';


    this.shoppingListService
      .getShoppingList(false, this.listId)
      .subscribe({

        next: (
          shoppingList
        ) => {

          this.list = shoppingList;
          this.watchList(shoppingList.id);

          this.replaceItems(
            this.withPendingToggles(shoppingList)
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
            error?.status === 404
              ? 'Diese Liste gibt es nicht mehr oder sie wurde nicht mit dir geteilt.'
              : 'Die Liste konnte nicht geladen werden.';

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
        list.id,
        this.listId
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
            this.list?.title || 'Einkaufsliste',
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


  showShareMessage(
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
    if (!this.canEdit) return;
    const newValue = !item.is_checked;

    // Ohne Netz: Häkchen sofort setzen und später übertragen.
    if (!navigator.onLine) {
      this.queueOfflineToggle(item, newValue, 'Offline gespeichert. Die Änderung wird später synchronisiert.');
      return;
    }

    this.replaceItems(this.items.map(current => current.id === item.id ? { ...current, is_checked: newValue } : current));
    this.shoppingListService
      .updateItem(item.id, { is_checked: newValue }, this.listId)
      .subscribe({
        next: updatedItem => {
          this.replaceItems(this.items.map(current => current.id === updatedItem.id ? updatedItem : current));
        },
        error: error => {
          if (!navigator.onLine || error?.status === 0 || error?.name === 'TimeoutError') {
            this.queueOfflineToggle(item, newValue, 'Verbindung unterbrochen. Die Änderung wird später synchronisiert.');
            return;
          }
          this.replaceItems(this.items.map(current => current.id === item.id ? { ...current, is_checked: !newValue } : current));
          this.showShareMessage(error?.error?.detail || 'Das Produkt konnte nicht aktualisiert werden.');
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
        { note },
        this.listId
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
        item.id,
        this.listId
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
          : `Möchtest du wirklich alle Produkte aus „${this.list?.title || 'Einkaufsliste'}“ entfernen?`
      );


    if (
      !shouldClear
    ) {
      return;
    }


    this.shoppingListService
      .clearShoppingList(this.listId)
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
