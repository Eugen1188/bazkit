import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';

import { UiCardDirective } from '../components/ui-primitives/ui-primitives.directive';
import { UiIconComponent } from '../components/ui-icon/ui-icon.component';
import { UiStateComponent } from '../components/ui-state/ui-state.component';
import { FriendNotificationsService } from '../services/friend-notifications.service';
import { Conversation, FriendEntry, FriendsService } from '../services/friends.service';


/** Freunde verwalten: Anfragen senden und annehmen, Freunde entfernen. */
@Component({
  selector: 'app-friends-page',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, UiCardDirective, UiIconComponent, UiStateComponent],
  templateUrl: './friends-page.component.html',
  styleUrl: './friends-page.component.scss',
})
export class FriendsPageComponent implements OnInit {
  friends: FriendEntry[] = [];
  incoming: FriendEntry[] = [];
  outgoing: FriendEntry[] = [];
  /** Letzte Nachricht und ungelesene Nachrichten je Freund (nach user.id). */
  conversations = new Map<number, Conversation>();
  loading = true;
  email = '';
  sending = false;
  notice = '';
  error = '';

  constructor(
    private readonly friendsService: FriendsService,
    private readonly notifications: FriendNotificationsService,
  ) {}

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.friendsService.overview().subscribe({
      next: overview => {
        this.friends = overview.friends;
        this.incoming = overview.incoming;
        this.outgoing = overview.outgoing;
        this.loading = false;
        this.sortFriends();
      },
      error: () => {
        this.loading = false;
        this.error = 'Deine Freunde konnten nicht geladen werden.';
      },
    });
    this.friendsService.conversations().subscribe({
      next: conversations => {
        this.conversations = new Map(conversations.map(item => [item.user.id, item]));
        this.sortFriends();
      },
      error: () => undefined,
    });
    this.notifications.refresh();
  }

  conversation(entry: FriendEntry): Conversation | undefined {
    return this.conversations.get(entry.user.id);
  }

  /** Freunde mit neuen Nachrichten zuerst, danach zuletzt geschrieben, dann alphabetisch. */
  private sortFriends(): void {
    const time = (entry: FriendEntry) => {
      const last = this.conversation(entry)?.last_message;
      return last ? new Date(last.created_at).getTime() : 0;
    };
    this.friends = [...this.friends].sort((a, b) =>
      (this.conversation(b)?.unread ?? 0) - (this.conversation(a)?.unread ?? 0)
      || time(b) - time(a)
      || a.user.name.localeCompare(b.user.name, 'de'));
  }

  sendRequest(): void {
    const email = this.email.trim();
    if (!email || this.sending) return;
    this.sending = true;
    this.error = '';
    this.notice = '';
    this.friendsService.requestByEmail(email).subscribe({
      next: response => {
        this.sending = false;
        this.email = '';
        this.notice = response.detail || 'Anfrage gesendet.';
        this.load();
      },
      error: error => {
        this.sending = false;
        this.error = error?.error?.email?.[0] || error?.error?.detail || 'Die Anfrage konnte nicht gesendet werden.';
      },
    });
  }

  respond(entry: FriendEntry, action: 'accept' | 'decline'): void {
    this.friendsService.respond(entry.request_id, action).subscribe({
      next: () => {
        this.notice = action === 'accept'
          ? `${entry.user.name} ist jetzt dein Freund bzw. deine Freundin.`
          : 'Anfrage abgelehnt.';
        this.load();
      },
      error: () => { this.error = 'Das hat nicht geklappt. Bitte versuche es erneut.'; },
    });
  }

  remove(entry: FriendEntry, withdraw = false): void {
    const question = withdraw
      ? `Anfrage an ${entry.user.name} zurückziehen?`
      : `${entry.user.name} aus deinen Freunden entfernen? Gemeinsame Listen bleiben bestehen.`;
    if (!window.confirm(question)) return;
    this.friendsService.remove(entry.user.id).subscribe({
      next: () => this.load(),
      error: () => { this.error = 'Das hat nicht geklappt. Bitte versuche es erneut.'; },
    });
  }
}
