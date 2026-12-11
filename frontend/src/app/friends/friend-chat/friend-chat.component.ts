import { CommonModule } from '@angular/common';
import { AfterViewChecked, Component, ElementRef, OnDestroy, OnInit, ViewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { Subscription, timer } from 'rxjs';

import { UiIconComponent } from '../../components/ui-icon/ui-icon.component';
import { UiStateComponent } from '../../components/ui-state/ui-state.component';
import { FriendNotificationsService } from '../../services/friend-notifications.service';
import { DirectMessage, FriendPerson, FriendsService } from '../../services/friends.service';

const POLL_MS = 8_000;
export const MAX_MESSAGE_LENGTH = 2000;


/**
 * Privater Chat mit einem Freund.
 *
 * Neue Nachrichten werden alle 8 Sekunden nachgeladen, solange die Seite offen
 * und sichtbar ist. Es wird nur geholt, was nach der letzten bekannten
 * Nachricht kam (?after=<id>), damit die Anfragen klein bleiben.
 */
@Component({
  selector: 'app-friend-chat',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, UiIconComponent, UiStateComponent],
  templateUrl: './friend-chat.component.html',
  styleUrl: './friend-chat.component.scss',
})
export class FriendChatComponent implements OnInit, OnDestroy, AfterViewChecked {
  @ViewChild('scroller') private scroller?: ElementRef<HTMLElement>;

  readonly maxLength = MAX_MESSAGE_LENGTH;
  friend: FriendPerson | null = null;
  messages: DirectMessage[] = [];
  draft = '';
  loading = true;
  sending = false;
  error = '';

  private userId = 0;
  private pollSubscription?: Subscription;
  private shouldScroll = false;

  constructor(
    private readonly route: ActivatedRoute,
    private readonly friendsService: FriendsService,
    private readonly notifications: FriendNotificationsService,
  ) {}

  ngOnInit(): void {
    this.userId = Number(this.route.snapshot.paramMap.get('id'));
    this.friendsService.thread(this.userId).subscribe({
      next: thread => {
        this.friend = thread.user;
        this.messages = thread.messages;
        this.loading = false;
        this.shouldScroll = true;
        this.notifications.refresh();
        this.startPolling();
      },
      error: error => {
        this.loading = false;
        this.error = error?.status === 403
          ? 'Nachrichten gibt es nur zwischen Freunden.'
          : 'Der Chat konnte nicht geladen werden.';
      },
    });
  }

  ngAfterViewChecked(): void {
    if (!this.shouldScroll || !this.scroller) return;
    const element = this.scroller.nativeElement;
    element.scrollTop = element.scrollHeight;
    this.shouldScroll = false;
  }

  ngOnDestroy(): void {
    this.pollSubscription?.unsubscribe();
  }

  private get lastId(): number | undefined {
    return this.messages.length ? this.messages[this.messages.length - 1].id : undefined;
  }

  private startPolling(): void {
    this.pollSubscription = timer(POLL_MS, POLL_MS).subscribe(() => {
      if (document.visibilityState !== 'visible') return;
      this.friendsService.thread(this.userId, this.lastId).subscribe({
        next: thread => this.append(thread.messages),
        error: () => undefined,
      });
    });
  }

  private append(incoming: DirectMessage[]): void {
    const known = new Set(this.messages.map(message => message.id));
    const fresh = incoming.filter(message => !known.has(message.id));
    if (!fresh.length) return;
    this.messages = [...this.messages, ...fresh];
    this.shouldScroll = true;
    if (fresh.some(message => !message.mine)) this.notifications.refresh();
  }

  onKeydown(event: KeyboardEvent): void {
    // Enter sendet, Shift+Enter macht eine neue Zeile.
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      this.send();
    }
  }

  send(): void {
    const body = this.draft.trim();
    if (!body || this.sending || body.length > this.maxLength) return;
    this.sending = true;
    this.error = '';
    this.friendsService.sendMessage(this.userId, body).subscribe({
      next: message => {
        this.sending = false;
        this.draft = '';
        this.append([message]);
      },
      error: error => {
        this.sending = false;
        this.error = error?.status === 429
          ? 'Du schreibst gerade sehr schnell. Bitte warte einen Moment.'
          : error?.error?.body?.[0] || error?.error?.detail || 'Die Nachricht konnte nicht gesendet werden.';
      },
    });
  }

  /** Datum nur anzeigen, wenn ein neuer Tag beginnt. */
  showDay(index: number): boolean {
    if (index === 0) return true;
    const current = new Date(this.messages[index].created_at).toDateString();
    const previous = new Date(this.messages[index - 1].created_at).toDateString();
    return current !== previous;
  }
}
