import { HttpClient } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { apiEndpoint } from '../config/api.config';


export interface FriendPerson {
  id: number;
  name: string;
  avatar_url: string | null;
}

export interface FriendEntry {
  request_id: number;
  user: FriendPerson;
  since: string;
}

export interface FriendOverview {
  friends: FriendEntry[];
  incoming: FriendEntry[];
  outgoing: FriendEntry[];
}

export interface FriendNotifications {
  friend_requests: number;
  unread_messages: number;
  total: number;
}

export interface DirectMessage {
  id: number;
  body: string;
  created_at: string;
  mine: boolean;
  read: boolean;
}

export interface Conversation {
  user: FriendPerson;
  last_message: DirectMessage | null;
  unread: number;
}

export interface ConversationThread {
  user: FriendPerson;
  messages: DirectMessage[];
}

export type FriendState = 'none' | 'friends' | 'outgoing' | 'incoming' | 'sent';


@Injectable({ providedIn: 'root' })
export class FriendsService {
  private readonly apiUrl = apiEndpoint('friends/');

  constructor(private readonly http: HttpClient) {}

  overview(): Observable<FriendOverview> {
    return this.http.get<FriendOverview>(this.apiUrl);
  }

  requestByEmail(email: string): Observable<{ detail: string; state: FriendState }> {
    return this.http.post<{ detail: string; state: FriendState }>(
      `${this.apiUrl}requests/`,
      { email: email.trim().toLowerCase() },
    );
  }

  requestByUser(userId: number): Observable<{ state: FriendState }> {
    return this.http.post<{ state: FriendState }>(`${this.apiUrl}requests/`, { user_id: userId });
  }

  respond(requestId: number, action: 'accept' | 'decline'): Observable<{ state: string }> {
    return this.http.post<{ state: string }>(`${this.apiUrl}requests/${requestId}/${action}/`, {});
  }

  remove(userId: number): Observable<void> {
    return this.http.delete<void>(`${this.apiUrl}users/${userId}/`);
  }

  status(userId: number): Observable<{ state: FriendState; request_id: number | null }> {
    return this.http.get<{ state: FriendState; request_id: number | null }>(`${this.apiUrl}users/${userId}/status/`);
  }

  notifications(): Observable<FriendNotifications> {
    return this.http.get<FriendNotifications>(`${this.apiUrl}notifications/`);
  }

  conversations(): Observable<Conversation[]> {
    return this.http.get<Conversation[]>(`${this.apiUrl}messages/`);
  }

  thread(userId: number, afterId?: number): Observable<ConversationThread> {
    const query = afterId ? `?after=${afterId}` : '';
    return this.http.get<ConversationThread>(`${this.apiUrl}messages/${userId}/${query}`);
  }

  sendMessage(userId: number, body: string): Observable<DirectMessage> {
    return this.http.post<DirectMessage>(`${this.apiUrl}messages/${userId}/`, { body });
  }
}
