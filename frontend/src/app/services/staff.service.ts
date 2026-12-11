import { HttpClient } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { apiEndpoint } from '../config/api.config';


export interface StaffStats {
  users: {
    total: number;
    verified: number;
    blocked: number;
    new_7_days: number;
    new_30_days: number;
    active_30_days: number;
    signups_last_14_days: { date: string; count: number }[];
  };
  premium: { subscriptions: number; promo_codes: number; manual: number; renewing: number };
  content: {
    recipes: number;
    recipes_with_image: number;
    avatars: number;
    community_posts: number;
    community_comments: number;
    open_reports: number;
  };
  ai: { generations_this_month: number };
}

export interface StaffUser {
  id: number;
  username: string;
  email: string;
  name: string;
  date_joined: string;
  last_login: string | null;
  is_active: boolean;
  is_staff: boolean;
  email_verified: boolean;
  premium: boolean;
  recipes: number;
  recipes_with_image: number;
  community_posts: number;
}

export interface StaffPost {
  id: number;
  title: string;
  post_type: string;
  content: string;
  author: { id: number; name: string; email: string };
  created_at: string;
  open_reports: number;
}

export interface StaffComment {
  id: number;
  content: string;
  post: { id: number; title: string };
  author: { id: number; name: string; email: string };
  created_at: string;
}

export interface StaffReport {
  id: number;
  status: string;
  reason: string;
  details: string;
  post: { id: number; title: string };
  reporter: string;
  created_at: string;
}

export interface Page<T> {
  count: number;
  results: T[];
}


/** Verwaltung (nur für Konten mit is_staff, das Backend prüft das selbst). */
@Injectable({ providedIn: 'root' })
export class StaffService {
  constructor(private readonly http: HttpClient) {}

  stats(): Observable<StaffStats> {
    return this.http.get<StaffStats>(apiEndpoint('staff/stats/'));
  }

  users(query = ''): Observable<Page<StaffUser>> {
    return this.http.get<Page<StaffUser>>(apiEndpoint('staff/users/'), { params: { q: query } });
  }

  setUserActive(userId: number, isActive: boolean): Observable<{ id: number; is_active: boolean }> {
    return this.http.post<{ id: number; is_active: boolean }>(
      apiEndpoint(`staff/users/${userId}/active/`),
      { is_active: isActive },
    );
  }

  deleteUserCommunityContent(userId: number): Observable<{ posts_deleted: number; comments_deleted: number }> {
    return this.http.delete<{ posts_deleted: number; comments_deleted: number }>(
      apiEndpoint(`staff/users/${userId}/community/`),
    );
  }

  posts(query = '', reportedOnly = false): Observable<Page<StaffPost>> {
    const params: Record<string, string> = { q: query };
    if (reportedOnly) params['reported'] = '1';
    return this.http.get<Page<StaffPost>>(apiEndpoint('staff/community/posts/'), { params });
  }

  deletePost(postId: number): Observable<void> {
    return this.http.delete<void>(apiEndpoint(`staff/community/posts/${postId}/`));
  }

  comments(query = ''): Observable<Page<StaffComment>> {
    return this.http.get<Page<StaffComment>>(apiEndpoint('staff/community/comments/'), { params: { q: query } });
  }

  deleteComment(commentId: number): Observable<void> {
    return this.http.delete<void>(apiEndpoint(`staff/community/comments/${commentId}/`));
  }

  reports(status = 'open'): Observable<Page<StaffReport>> {
    return this.http.get<Page<StaffReport>>(apiEndpoint('staff/community/reports/'), { params: { status } });
  }

  setReportStatus(reportId: number, status: string): Observable<{ id: number; status: string }> {
    return this.http.post<{ id: number; status: string }>(
      apiEndpoint(`staff/community/reports/${reportId}/`),
      { status },
    );
  }
}
