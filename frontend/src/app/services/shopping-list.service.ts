import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { finalize, Observable, of, shareReplay, tap, timeout } from 'rxjs';
import { PriceSnapshot } from './product.service';
import { apiEndpoint } from '../config/api.config';


export interface ShoppingListItem extends PriceSnapshot {
  id: number;
  product?: number | null;
  product_name?: string;
  name: string;
  quantity: number | null;
  unit: string;
  note: string;
  is_checked: boolean;
  created_at?: string;
  shopping_category?: string;
  shopping_category_label?: string;
  shopping_category_order?: number;
  is_common_pantry?: boolean;
  /** Wer den Eintrag hinzugefügt bzw. abgehakt hat (bei geteilten Listen). */
  created_by_name?: string;
  checked_by_name?: string;
}


export interface ShoppingList {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
  item_count: number;
  completed_count: number;
  estimated_total?: number | null;
  /** Wie viele Personen die Liste nutzen (inkl. Eigentümer). */
  member_count?: number;
  is_owner?: boolean;
  can_edit?: boolean;
  owner_name?: string;
  access_role?: 'owner' | 'editor' | 'viewer';
  /** Ist diese Liste die Einkaufsliste des Kontos (Menüpunkt "Einkauf")? */
  is_primary?: boolean;
  items: ShoppingListItem[];
}


export interface CreateShoppingListItemPayload extends PriceSnapshot {
  product?: number | null;
  name: string;
  quantity: number;
  unit: string;
  note?: string;
}


@Injectable({ providedIn: 'root' })
export class ShoppingListService {
  private static readonly cacheLifetimeMs = 60_000;

  private readonly apiUrl = apiEndpoint('lists/shopping-list/');
  private cachedList: ShoppingList | null = null;
  private cacheExpiresAt = 0;
  private cacheSession = '';
  private inFlightRequest: Observable<ShoppingList> | null = null;


  constructor(private readonly http: HttpClient) {}


  /**
   * Ohne listId: die Einkaufsliste des Kontos (mit Zwischenspeicher).
   * Mit listId: dieselbe Ansicht für jede andere Liste.
   */
  private base(listId?: number | null): string {
    return listId ? `${apiEndpoint('lists/saved-lists/')}${listId}/shopping/` : this.apiUrl;
  }


  private currentSession(): string {
    return localStorage.getItem('access_token') ?? '';
  }


  private ensureSession(): string {
    const session = this.currentSession();

    if (session !== this.cacheSession) {
      this.cacheSession = session;
      this.cachedList = null;
      this.cacheExpiresAt = 0;
      this.inFlightRequest = null;
    }

    return session;
  }


  private remember(list: ShoppingList, session = this.currentSession()): void {
    if (session !== this.currentSession()) return;

    this.cacheSession = session;
    this.cachedList = list;
    this.cacheExpiresAt = Date.now() + ShoppingListService.cacheLifetimeMs;
  }


  private updateCachedItems(
    update: (items: ShoppingListItem[]) => ShoppingListItem[],
    session: string
  ): void {
    this.ensureSession();
    if (session !== this.currentSession() || !this.cachedList) return;

    const items = update(this.cachedList.items ?? []);
    this.remember({
      ...this.cachedList,
      items,
      item_count: items.length,
      completed_count: items.filter(item => item.is_checked).length
    });
  }


  syncFromServer(list: ShoppingList): void {
    const session = this.ensureSession();
    this.remember(list, session);
  }


  getShoppingList(forceRefresh = false, listId?: number | null): Observable<ShoppingList> {
    if (listId) {
      return this.http.get<ShoppingList>(this.base(listId)).pipe(timeout({ first: 15_000 }));
    }
    const session = this.ensureSession();

    if (
      !forceRefresh &&
      this.cachedList &&
      Date.now() < this.cacheExpiresAt
    ) {
      return of(this.cachedList);
    }

    if (!forceRefresh && this.inFlightRequest) {
      return this.inFlightRequest;
    }

    const request = this.http.get<ShoppingList>(this.apiUrl).pipe(
      timeout({ first: 15_000 }),
      tap(list => this.remember(list, session)),
      finalize(() => {
        if (this.inFlightRequest === request) {
          this.inFlightRequest = null;
        }
      }),
      shareReplay({ bufferSize: 1, refCount: false })
    );

    this.inFlightRequest = request;
    return request;
  }


  addItem(item: CreateShoppingListItemPayload, listId?: number | null): Observable<ShoppingListItem> {
    const session = listId ? '' : this.ensureSession();
    return this.http.post<ShoppingListItem>(`${this.base(listId)}items/`, {
      product: item.product ?? null,
      name: item.name,
      quantity: item.quantity,
      unit: item.unit,
      note: item.note ?? '',
      is_checked: false,
      estimated_price: item.estimated_price ?? null,
      price_source: item.price_source ?? '',
      price_currency: item.price_currency ?? 'EUR',
      price_date: item.price_date ?? null,
      price_store: item.price_store ?? '',
      price_sample_count: item.price_sample_count ?? 0,
      price_min: item.price_min ?? null,
      price_max: item.price_max ?? null,
      package_price: item.package_price ?? null,
      package_quantity: item.package_quantity ?? null,
      package_unit: item.package_unit ?? ''
    }).pipe(
      tap(createdItem => this.updateCachedItems(
        items => (
          items.some(existing => existing.id === createdItem.id)
            ? items
            : [...items, createdItem]
        ),
        session
      ))
    );
  }


  /** Eine andere Liste (z. B. die geteilte Haushaltsliste) als Einkaufsliste verwenden. */
  setPrimaryList(listId: number): Observable<{ list_id: number; title: string }> {
    return this.http.put<{ list_id: number; title: string }>(`${this.apiUrl}primary/`, { list_id: listId }).pipe(
      tap(() => this.invalidate())
    );
  }


  invalidate(): void {
    this.cachedList = null;
    this.cacheExpiresAt = 0;
    this.inFlightRequest = null;
  }


  addSavedList(savedListId: number, listId?: number | null): Observable<ShoppingList> {
    const session = listId ? '' : this.ensureSession();
    return this.http.post<ShoppingList>(
      `${this.base(listId)}add-saved-list/${savedListId}/`,
      {}
    ).pipe(tap(list => { if (!listId) this.remember(list, session); }));
  }


  addRecipe(
    recipeId: number,
    includedPantryProductIds?: number[],
    listId?: number | null
  ): Observable<ShoppingList> {
    const session = listId ? '' : this.ensureSession();
    return this.http.post<ShoppingList>(
      `${this.base(listId)}add-recipe/${recipeId}/`,
      includedPantryProductIds === undefined
        ? {}
        : { included_pantry_product_ids: includedPantryProductIds }
    ).pipe(tap(list => { if (!listId) this.remember(list, session); }));
  }


  updateItem(
    itemId: number,
    data: Partial<ShoppingListItem>,
    listId?: number | null
  ): Observable<ShoppingListItem> {
    const session = listId ? '' : this.ensureSession();
    return this.http.patch<ShoppingListItem>(
      `${this.base(listId)}items/${itemId}/`,
      data
    ).pipe(
      tap(updatedItem => this.updateCachedItems(
        items => items.map(item => (
          item.id === updatedItem.id ? updatedItem : item
        )),
        session
      ))
    );
  }


  deleteItem(itemId: number, listId?: number | null): Observable<void> {
    const session = listId ? '' : this.ensureSession();
    return this.http.delete<void>(`${this.base(listId)}items/${itemId}/`).pipe(
      tap(() => this.updateCachedItems(
        items => items.filter(item => item.id !== itemId),
        session
      ))
    );
  }


  clearShoppingList(listId?: number | null): Observable<ShoppingList> {
    const session = listId ? '' : this.ensureSession();
    return this.http.delete<ShoppingList>(this.base(listId)).pipe(
      tap(list => { if (!listId) this.remember(list, session); })
    );
  }
}
