import {
  Component,
  EventEmitter,
  HostListener,
  Input,
  OnInit,
  Output
} from '@angular/core';

import { CommonModule } from '@angular/common';
import { UiIconComponent } from '../ui-icon/ui-icon.component';
import { UiDialogDirective } from '../ui-primitives/ui-primitives.directive';

import {
  SavedList,
  SavedListService
} from '../../services/saved-list.service';


@Component({
  selector: 'app-add-saved-list-modal',
  standalone: true,

  imports: [
    CommonModule,
    UiIconComponent,
    UiDialogDirective
  ],

  templateUrl:
    './add-saved-list-modal.component.html',

  styleUrl:
    './add-saved-list-modal.component.scss'
})
export class AddSavedListModalComponent
implements OnInit {

  @HostListener('document:keydown.escape')
  onEscape(): void {
    this.closeModal();
  }

  /** Ziel-Liste; leer = die Einkaufsliste des Kontos. */
  @Input() listId: number | null = null;

  @Output()
  close = new EventEmitter<void>();

  @Output()
  selectList =
    new EventEmitter<SavedList>();


  savedLists: SavedList[] = [];

  isLoading = true;

  errorMessage = '';

  selectedListId: number | null = null;


  constructor(
    private savedListService:
      SavedListService
  ) {}


  ngOnInit(): void {
    this.loadSavedLists();
  }


  loadSavedLists(): void {

    this.isLoading = true;

    this.errorMessage = '';

    this.savedListService
      .getSavedLists()
      .subscribe({

        next: (lists) => {

          // Die Einkaufsliste selbst ergibt hier keinen Sinn.
          // Die Liste, in die übernommen wird, ergibt hier keinen Sinn.
          this.savedLists = lists.filter(list => this.listId ? list.id !== this.listId : !list.is_primary);

          this.isLoading = false;
        },

        error: (error) => {

          console.error(
            'Fehler beim Laden der gespeicherten Listen:',
            error
          );

          this.errorMessage =
            'Die Listen konnten nicht geladen werden.';

          this.isLoading = false;
        }
      });
  }


  chooseList(
    list: SavedList
  ): void {

    /*
     * WICHTIG:
     *
     * Wir laden die Liste NICHT noch einmal
     * mit getSavedList().
     *
     * getSavedLists() liefert über deinen
     * Django SavedListSerializer bereits:
     *
     * id
     * title
     * item_count
     * items
     *
     * Dadurch brauchen wir keinen zweiten
     * API Request.
     */

    this.selectedListId =
      list.id;

    this.selectList.emit(
      list
    );
  }


  getProductPreview(
    list: SavedList
  ): string {

    const items =
      list.items ?? [];

    if (items.length === 0) {
      return 'Keine Produkte';
    }

    const names =
      items
        .slice(0, 3)
        .map(
          item =>
            item.name ||
            item.product_name
        )
        .filter(Boolean);

    const preview =
      names.join(', ');

    if (items.length > 3) {
      return `${preview}, ...`;
    }

    return preview;
  }


  closeModal(): void {
    this.close.emit();
  }
}
