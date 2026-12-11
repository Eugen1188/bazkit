import { QuantityPipe } from '../../pipes/quantity.pipe';
import { CommonModule } from '@angular/common';
import { Component, HostListener, OnDestroy, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { Subscription } from 'rxjs';

import {
  SavedList,
  SavedListCollaboration,
  SavedListInvitation,
  SavedListItem,
  SavedListMember,
  SavedListRole,
  SavedListService
} from '../../services/saved-list.service';
import { ListShareService } from '../../services/list-share.service';
import { UiStateComponent } from '../../components/ui-state/ui-state.component';
import { SavedListRealtimeService } from '../../services/saved-list-realtime.service';
import { UiDialogDirective, UiNumberInputDirective } from '../../components/ui-primitives/ui-primitives.directive';
import { RecipeService, RecipeSummary } from '../../services/recipe.service';
import { ShoppingListService } from '../../services/shopping-list.service';
import { UiIconComponent } from '../../components/ui-icon/ui-icon.component';


@Component({
  selector: 'app-saved-list-detail',
  standalone: true,
  imports: [
    UiIconComponent,
    QuantityPipe, CommonModule, FormsModule, RouterLink, UiStateComponent, UiDialogDirective, UiNumberInputDirective],
  templateUrl: './saved-list-detail.component.html',
  styleUrl: './saved-list-detail.component.scss'
})
export class SavedListDetailComponent implements OnInit, OnDestroy {
  savedList: SavedList | null = null;
  collaboration: SavedListCollaboration | null = null;

  isLoading = true;
  isRefreshing = false;
  isOffline = !navigator.onLine;
  isSyncingOfflineChanges = false;
  isRealtimeConnected = false;
  isMenuOpen = false;
  isCollaborationOpen = false;
  isCollaborationLoading = false;
  isInviting = false;
  addingFriendId: number | null = null;

  // Zutaten aus Rezept
  isRecipeDialogOpen = false;
  recipes: RecipeSummary[] = [];
  recipesLoaded = false;
  selectedRecipeId: number | null = null;
  recipeServings = 2;
  skipPantry = true;
  recipeAdding = false;
  recipeError = '';
  errorMessage = '';
  collaborationError = '';
  shareMessage = '';
  inviteEmail = '';
  inviteRole: Exclude<SavedListRole, 'owner'> = 'editor';
  lastInviteUrl = '';
  updatingItemIds = new Set<number>();
  pendingToggleItemIds = new Set<number>();
  hasPendingListUpdate = false;

  private listId = 0;
  private realtimeSubscription?: Subscription;

  constructor(
    private readonly route: ActivatedRoute,
    private readonly router: Router,
    private readonly savedListService: SavedListService,
    private readonly listShareService: ListShareService,
    private readonly savedListRealtime: SavedListRealtimeService,
    private readonly recipeService: RecipeService,
    private readonly shoppingListService: ShoppingListService
  ) {}

  ngOnInit(): void {
    this.listId = Number(this.route.snapshot.paramMap.get('id'));
    if (!this.listId) {
      this.errorMessage = 'Die Liste konnte nicht gefunden werden.';
      this.isLoading = false;
      return;
    }

    this.loadSavedList();
    this.realtimeSubscription = this.savedListRealtime.events(this.listId).subscribe(event => {
      if (event.type === 'connected') {
        this.isRealtimeConnected = true;
        if (this.hasPendingListUpdate || this.pendingToggleItemIds.size) this.syncPendingChanges();
        else this.refreshSavedList();
        return;
      }
      if (event.type === 'disconnected') {
        this.isRealtimeConnected = false;
        return;
      }
      if (event.action === 'list.deleted') {
        this.showMessage('Diese Liste wurde gelöscht.');
        void this.router.navigate(['/main/saved-list']);
        return;
      }
      if (!document.hidden && !this.isRefreshing && !this.isInviting) {
        this.refreshSavedList();
      }
    });
  }

  ngOnDestroy(): void {
    this.realtimeSubscription?.unsubscribe();
  }

  loadSavedList(): void {
    const cached = this.savedListService.getCachedSavedList(this.listId);
    if (cached) this.savedList = this.savedListService.applyPendingChanges(cached);
    this.refreshPendingToggleIds();
    this.isLoading = !cached;
    this.errorMessage = '';
    this.savedListService.getSavedList(this.listId).subscribe({
      next: list => {
        this.savedList = this.savedListService.applyPendingChanges(list);
        this.isOffline = false;
        this.isLoading = false;
        if (this.hasPendingListUpdate || this.pendingToggleItemIds.size) this.syncPendingChanges();
        if (this.route.snapshot.queryParamMap.get('collaborate') === '1') {
          this.openCollaboration();
        }
      },
      error: error => {
        console.error('Liste konnte nicht geladen werden:', error);
        this.isOffline = true;
        if (!this.savedList) this.errorMessage = 'Die Liste konnte nicht geladen werden.';
        this.isLoading = false;
      }
    });
  }

  private refreshSavedList(): void {
    this.isRefreshing = true;
    this.savedListService.getSavedList(this.listId).subscribe({
      next: list => {
        this.savedList = this.savedListService.applyPendingChanges(list);
        this.refreshPendingToggleIds();
        this.isOffline = false;
        this.isRefreshing = false;
      },
      error: error => {
        this.isRefreshing = false;
        if (error?.status === 403 || error?.status === 404) {
          this.showMessage('Du hast keinen Zugriff mehr auf diese Liste.');
          void this.router.navigate(['/main/saved-list']);
        } else {
          this.isOffline = true;
        }
      }
    });
  }

  toggleMenu(event: MouseEvent): void {
    event.stopPropagation();
    this.isMenuOpen = !this.isMenuOpen;
  }

  @HostListener('document:click')
  closeMenu(): void {
    this.isMenuOpen = false;
  }

  @HostListener('document:keydown.escape')
  closeDialog(): void {
    if (this.isCollaborationOpen) this.isCollaborationOpen = false;
    if (this.isRecipeDialogOpen) this.isRecipeDialogOpen = false;
  }

  editList(): void {
    if (!this.savedList?.can_edit) return;
    this.isMenuOpen = false;
    void this.router.navigate(['/main/saved-list', this.savedList.id, 'edit']);
  }

  editItem(_item: SavedListItem): void {
    this.editList();
  }

  toggleItem(item: SavedListItem): void {
    if (!this.savedList?.can_edit || !item.id || this.updatingItemIds.has(item.id)) return;
    const previous = Boolean(item.is_checked);
    item.is_checked = !previous;

    if (this.isOffline || !navigator.onLine) {
      this.savedListService.queueSavedListToggle(
        this.savedList.id,
        item.id,
        item.is_checked
      );
      this.pendingToggleItemIds.add(item.id);
      this.isOffline = true;
      this.showMessage('Offline gespeichert. Die Änderung wird später synchronisiert.');
      return;
    }

    this.updatingItemIds.add(item.id);
    this.savedListService.toggleSavedListItem(this.savedList.id, item.id, !previous).subscribe({
      next: updated => {
        Object.assign(item, updated);
        this.updatingItemIds.delete(item.id!);
        this.refreshSavedList();
      },
      error: error => {
        this.updatingItemIds.delete(item.id!);
        if (!navigator.onLine || error?.status === 0 || error?.name === 'TimeoutError') {
          this.savedListService.queueSavedListToggle(
            this.savedList!.id,
            item.id!,
            Boolean(item.is_checked)
          );
          this.pendingToggleItemIds.add(item.id!);
          this.isOffline = true;
          this.showMessage('Verbindung unterbrochen. Die Änderung wird später synchronisiert.');
          return;
        }
        item.is_checked = previous;
        this.showMessage(this.apiError(error, 'Das Produkt konnte nicht aktualisiert werden.'));
      }
    });
  }

  @HostListener('window:online')
  handleOnline(): void {
    this.isOffline = false;
    if (!this.listId) return;
    this.refreshPendingToggleIds();
    if (this.hasPendingListUpdate || this.pendingToggleItemIds.size) {
      this.syncPendingChanges();
    } else {
      this.refreshSavedList();
    }
  }

  @HostListener('window:offline')
  handleOffline(): void {
    this.isOffline = true;
  }

  private refreshPendingToggleIds(): void {
    this.pendingToggleItemIds = new Set(
      this.savedListService.getPendingToggles(this.listId).map(item => item.itemId)
    );
    this.hasPendingListUpdate = Boolean(this.savedListService.getPendingUpdate(this.listId));
  }

  private syncPendingChanges(): void {
    if (this.isSyncingOfflineChanges || !navigator.onLine || !this.savedList?.can_edit) return;
    const pendingUpdate = this.savedListService.getPendingUpdate(this.listId);
    if (!pendingUpdate) {
      this.syncPendingToggles();
      return;
    }

    this.isSyncingOfflineChanges = true;
    this.savedListService.updateSavedList(this.listId, pendingUpdate.payload).subscribe({
      next: list => {
        this.savedListService.removePendingUpdate(this.listId);
        this.hasPendingListUpdate = false;
        this.savedList = this.savedListService.applyPendingToggles(list);
        this.isSyncingOfflineChanges = false;
        this.syncPendingToggles();
      },
      error: error => {
        this.isSyncingOfflineChanges = false;
        if (error?.status === 403 || error?.status === 404) {
          this.savedListService.removePendingUpdate(this.listId);
          this.hasPendingListUpdate = false;
          this.showMessage('Die vorgemerkten Änderungen konnten nicht mehr übernommen werden.');
          this.refreshSavedList();
          return;
        }
        this.isOffline = true;
        this.showMessage('Die Offline-Änderungen werden bei der nächsten Verbindung erneut übertragen.');
      }
    });
  }

  private syncPendingToggles(): void {
    if (this.isSyncingOfflineChanges || !navigator.onLine || !this.savedList?.can_edit) return;
    const pending = this.savedListService.getPendingToggles(this.listId);
    if (!pending.length) return;

    this.isSyncingOfflineChanges = true;
    const syncNext = (index: number): void => {
      if (index >= pending.length) {
        this.isSyncingOfflineChanges = false;
        this.refreshPendingToggleIds();
        this.showMessage('Offline-Änderungen wurden synchronisiert.');
        this.refreshSavedList();
        return;
      }

      const change = pending[index];
      this.savedListService.toggleSavedListItem(
        change.listId,
        change.itemId,
        change.isChecked
      ).subscribe({
        next: updated => {
          const item = this.savedList?.items?.find(entry => entry.id === change.itemId);
          if (item) Object.assign(item, updated);
          this.savedListService.removePendingToggle(change.listId, change.itemId);
          this.pendingToggleItemIds.delete(change.itemId);
          syncNext(index + 1);
        },
        error: error => {
          if (error?.status === 403 || error?.status === 404) {
            this.savedListService.removePendingToggle(change.listId, change.itemId);
            this.pendingToggleItemIds.delete(change.itemId);
            syncNext(index + 1);
            return;
          }
          this.isSyncingOfflineChanges = false;
          this.isOffline = true;
          this.showMessage('Die Offline-Änderungen werden bei der nächsten Verbindung erneut übertragen.');
        }
      });
    };

    syncNext(0);
  }

  async shareList(): Promise<void> {
    if (!this.savedList) return;
    this.isMenuOpen = false;
    try {
      const result = await this.listShareService.shareList(
        this.savedList.title,
        (this.savedList.items ?? []).map(item => ({
          name: item.name || item.product_name || '',
          quantity: item.quantity,
          unit: item.unit,
          note: item.note,
          isChecked: Boolean(item.is_checked)
        }))
      );
      if (result === 'copied') this.showMessage('Eine Kopie der Liste wurde kopiert.');
    } catch (error) {
      console.error('Liste konnte nicht geteilt werden:', error);
      this.showMessage('Die Liste konnte nicht geteilt werden.');
    }
  }

  deleteList(): void {
    if (!this.savedList?.is_owner) return;
    this.isMenuOpen = false;
    if (!confirm(`Möchtest du „${this.savedList.title}“ wirklich löschen?`)) return;
    this.savedListService.deleteSavedList(this.savedList.id).subscribe({
      next: () => void this.router.navigate(['/main/saved-list']),
      error: error => {
        console.error('Liste konnte nicht gelöscht werden:', error);
        this.errorMessage = 'Die Liste konnte nicht gelöscht werden.';
      }
    });
  }

  leaveList(): void {
    if (!this.savedList || this.savedList.is_owner) return;
    this.isMenuOpen = false;
    if (!confirm(`Möchtest du die gemeinsame Liste „${this.savedList.title}“ verlassen?`)) return;
    this.savedListService.leaveList(this.savedList.id).subscribe({
      next: () => void this.router.navigate(['/main/saved-list']),
      error: error => this.showMessage(this.apiError(error, 'Die Liste konnte nicht verlassen werden.'))
    });
  }

  deleteItem(item: SavedListItem): void {
    if (!this.savedList?.can_edit || !item.id) return;
    if (!confirm(`Möchtest du „${this.getItemName(item)}“ aus der Liste entfernen?`)) return;
    this.savedListService.deleteSavedListItem(this.savedList.id, item.id).subscribe({
      next: () => this.refreshSavedList(),
      error: error => this.showMessage(this.apiError(error, 'Das Produkt konnte nicht entfernt werden.'))
    });
  }

  openCollaboration(): void {
    if (!this.savedList) return;
    this.isMenuOpen = false;
    this.isCollaborationOpen = true;
    this.loadCollaboration();
  }

  /** Diese Liste wird zur Einkaufsliste ("Einkauf") des eigenen Kontos. */
  useAsShoppingList(): void {
    if (!this.savedList) return;
    this.isMenuOpen = false;
    const listId = this.savedList.id;
    this.shoppingListService.setPrimaryList(listId).subscribe({
      next: () => {
        if (this.savedList?.id === listId) this.savedList = { ...this.savedList, is_primary: true };
        this.showMessage('Das ist jetzt deine Einkaufsliste.');
      },
      error: error => this.showMessage(error?.error?.detail || 'Das hat leider nicht geklappt.'),
    });
  }


  openRecipeDialog(): void {
    this.isMenuOpen = false;
    this.isRecipeDialogOpen = true;
    this.recipeError = '';
    if (this.recipesLoaded) return;
    this.recipeService.getRecipeSummaries().subscribe({
      next: recipes => { this.recipes = recipes; this.recipesLoaded = true; },
      error: () => { this.recipesLoaded = true; this.recipeError = 'Deine Rezepte konnten nicht geladen werden.'; },
    });
  }


  addRecipeIngredients(): void {
    if (!this.savedList || !this.selectedRecipeId || this.recipeAdding) return;
    this.recipeAdding = true;
    this.recipeError = '';
    const servings = Math.max(1, Math.min(50, Number(this.recipeServings) || 1));
    this.savedListService.addRecipeToList(this.savedList.id, this.selectedRecipeId, servings, this.skipPantry).subscribe({
      next: result => {
        this.recipeAdding = false;
        this.isRecipeDialogOpen = false;
        this.selectedRecipeId = null;
        this.showMessage(`${result.added + result.merged} Zutaten zur Liste hinzugefügt.`);
        this.refreshSavedList();
      },
      error: error => {
        this.recipeAdding = false;
        this.recipeError = error?.error?.detail || 'Die Zutaten konnten nicht hinzugefügt werden.';
      },
    });
  }


  addFriend(userId: number): void {
    if (!this.savedList || this.addingFriendId !== null) return;
    this.addingFriendId = userId;
    this.collaborationError = '';
    this.savedListService.addFriendToList(this.savedList.id, userId, this.inviteRole).subscribe({
      next: member => {
        this.addingFriendId = null;
        this.showMessage(`${member.display_name} kann die Liste jetzt mitbenutzen.`);
        this.loadCollaboration();
      },
      error: error => {
        this.addingFriendId = null;
        this.collaborationError = error?.error?.detail || 'Die Person konnte nicht hinzugefügt werden.';
      },
    });
  }


  loadCollaboration(): void {
    this.isCollaborationLoading = true;
    this.collaborationError = '';
    this.savedListService.getCollaboration(this.listId).subscribe({
      next: collaboration => {
        this.collaboration = collaboration;
        this.isCollaborationLoading = false;
      },
      error: error => {
        this.collaborationError = this.apiError(error, 'Die Freigaben konnten nicht geladen werden.');
        this.isCollaborationLoading = false;
      }
    });
  }

  createInvitation(asLink = false): void {
    if (!this.savedList?.is_owner || this.isInviting) return;
    const email = asLink ? '' : this.inviteEmail.trim();
    if (!asLink && !email) {
      this.collaborationError = 'Bitte gib eine E-Mail-Adresse ein.';
      return;
    }
    this.isInviting = true;
    this.collaborationError = '';
    this.savedListService.inviteToList(this.savedList.id, email, this.inviteRole).subscribe({
      next: invitation => {
        this.isInviting = false;
        this.inviteEmail = '';
        this.lastInviteUrl = invitation.invite_url;
        this.loadCollaboration();
        const message = email && invitation.email_sent
          ? 'Die Einladung wurde per E-Mail versendet.'
          : email
            ? 'Der Link wurde erstellt. Die E-Mail konnte nicht versendet werden – kopiere den Link manuell.'
            : 'Der Einladungslink wurde erstellt.';
        this.showMessage(message);
      },
      error: error => {
        this.isInviting = false;
        this.collaborationError = this.apiError(error, 'Die Einladung konnte nicht erstellt werden.');
      }
    });
  }

  async copyInviteLink(url = this.lastInviteUrl): Promise<void> {
    if (!url) return;
    if (navigator.clipboard?.writeText) {
      try {
        await navigator.clipboard.writeText(url);
        this.showMessage('Einladungslink wurde kopiert.');
        return;
      } catch {
        // Auf HTTP-Seiten ist die moderne Zwischenablage häufig gesperrt.
      }
    }
    const input = document.createElement('textarea');
    input.value = url;
    input.setAttribute('readonly', '');
    input.style.position = 'fixed';
    input.style.left = '-9999px';
    document.body.appendChild(input);
    input.select();
    let copied = false;
    try {
      copied = document.execCommand('copy');
    } catch {
      copied = false;
    } finally {
      document.body.removeChild(input);
    }
    this.showMessage(copied ? 'Einladungslink wurde kopiert.' : 'Der Link konnte nicht kopiert werden.');
  }

  updateMemberRole(member: SavedListMember, role: Exclude<SavedListRole, 'owner'>): void {
    if (!this.savedList?.is_owner || member.id === null) return;
    this.savedListService.updateMemberRole(this.savedList.id, member.id, role).subscribe({
      next: () => this.loadCollaboration(),
      error: error => this.collaborationError = this.apiError(error, 'Die Berechtigung konnte nicht geändert werden.')
    });
  }

  removeMember(member: SavedListMember): void {
    if (!this.savedList?.is_owner || member.id === null) return;
    if (!confirm(`${member.display_name} wirklich aus der Liste entfernen?`)) return;
    this.savedListService.removeMember(this.savedList.id, member.id).subscribe({
      next: () => {
        this.loadCollaboration();
        this.refreshSavedList();
      },
      error: error => this.collaborationError = this.apiError(error, 'Die Person konnte nicht entfernt werden.')
    });
  }

  updateInvitationRole(invitation: SavedListInvitation, role: Exclude<SavedListRole, 'owner'>): void {
    if (!this.savedList?.is_owner) return;
    this.savedListService.updateInvitationRole(this.savedList.id, invitation.id, role).subscribe({
      next: () => this.loadCollaboration(),
      error: error => this.collaborationError = this.apiError(error, 'Die Berechtigung konnte nicht geändert werden.')
    });
  }

  revokeInvitation(invitation: SavedListInvitation): void {
    if (!this.savedList?.is_owner) return;
    this.savedListService.revokeInvitation(this.savedList.id, invitation.id).subscribe({
      next: () => this.loadCollaboration(),
      error: error => this.collaborationError = this.apiError(error, 'Die Einladung konnte nicht zurückgezogen werden.')
    });
  }

  getItemName(item: SavedListItem): string {
    return item.name || item.product_name || 'Produkt';
  }

  memberInitial(member: SavedListMember): string {
    return member.display_name.charAt(0).toUpperCase() || '?';
  }

  roleLabel(role: SavedListRole): string {
    if (role === 'owner') return 'Eigentümer';
    return role === 'editor' ? 'Kann bearbeiten' : 'Kann ansehen';
  }

  get itemCount(): number {
    return this.savedList?.items?.length ?? 0;
  }

  get checkedCount(): number {
    return (this.savedList?.items ?? []).filter(item => item.is_checked).length;
  }

  formatDate(date: string): string {
    return new Intl.DateTimeFormat('de-DE', {
      day: '2-digit', month: '2-digit', year: 'numeric'
    }).format(new Date(date));
  }

  private showMessage(message: string): void {
    this.shareMessage = message;
    window.setTimeout(() => {
      if (this.shareMessage === message) this.shareMessage = '';
    }, 3500);
  }

  private apiError(error: unknown, fallback: string): string {
    const response = error as {
      error?: { detail?: string; email?: string[]; role?: string[] } | string
    };
    if (typeof response.error === 'string') {
      const message = response.error.trim();
      if (message && !/^<!doctype html|^<html/i.test(message)) return message;
    }
    const details = typeof response.error === 'object' ? response.error : undefined;
    return details?.detail
      || details?.email?.[0]
      || details?.role?.[0]
      || fallback;
  }
}
