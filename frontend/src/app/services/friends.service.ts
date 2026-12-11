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
}
