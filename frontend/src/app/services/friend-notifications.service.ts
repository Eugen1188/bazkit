import { Injectable, OnDestroy } from '@angular/core';
import { BehaviorSubject, Subscription, timer } from 'rxjs';

import { FriendNotifications, FriendsService } from './friends.service';

const EMPTY: FriendNotifications = { friend_requests: 0, unread_messages: 0, total: 0 };
const POLL_MS = 45_000;


/**
 * Zählt offene Freundschaftsanfragen und ungelesene Nachrichten für das
 * Abzeichen am Profilbild. Fragt alle 45 Sekunden nach, aber nur solange
 * der Tab sichtbar ist, damit im Hintergrund keine Anfragen anfallen.
 */
@Injectable({ providedIn: 'root' })
export class FriendNotificationsService implements OnDestroy {
  private readonly countsSubject = new BehaviorSubject<FriendNotifications>(EMPTY);
  readonly counts$ = this.countsSubject.asObservable();
  private pollSubscription?: Subscription;
  private readonly onVisibility = () => {
    if (document.visibilityState === 'visible') this.refresh();
  };

  constructor(private readonly friendsService: FriendsService) {}

  get counts(): FriendNotifications {
    return this.countsSubject.value;
  }

  start(): void {
    if (this.pollSubscription) return;
    this.pollSubscription = timer(0, POLL_MS).subscribe(() => {
      if (document.visibilityState === 'visible') this.refresh();
    });
    document.addEventListener('visibilitychange', this.onVisibility);
  }

  stop(): void {
    this.pollSubscription?.unsubscribe();
    this.pollSubscription = undefined;
    document.removeEventListener('visibilitychange', this.onVisibility);
    this.countsSubject.next(EMPTY);
  }

  refresh(): void {
    this.friendsService.notifications().subscribe({
      next: counts => this.countsSubject.next(counts),
      error: () => undefined,
    });
  }

  ngOnDestroy(): void {
    this.stop();
  }
}
