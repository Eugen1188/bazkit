import { Injectable } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable, of, shareReplay, tap } from 'rxjs';

import {
  CommunityComment,
  CommunityBlockedUser,
  CommunityCopyResponse,
  CommunityLikeResponse,
  CommunityPost,
  CommunityPostType,
  CommunityRatingResponse,
  CommunityShareOptions,
  CommunityUserProfile,
  CreateCommunityPostPayload,
  UpdateCommunityPostPayload
} from '../models/community.model';
import { apiEndpoint } from '../config/api.config';


@Injectable({ providedIn: 'root' })
export class CommunityService {
  private static readonly cacheLifetimeMs = 60_000;

  private readonly apiUrl = apiEndpoint('community/');
  private cacheSession = '';
  private readonly postCache = new Map<
    string,
    { expiresAt: number; posts: CommunityPost[] }
  >();
  private readonly postRequests = new Map<string, Observable<CommunityPost[]>>();


  constructor(private readonly http: HttpClient) {}


  private ensureSession(): void {
    const session = localStorage.getItem('access_token') ?? '';
    if (session === this.cacheSession) return;

    this.cacheSession = session;
    this.invalidatePostCache();
  }


  private invalidatePostCache(): void {
    this.postCache.clear();
    this.postRequests.clear();
  }


  getPosts(
    type: 'all' | CommunityPostType = 'all',
    search = '',
    offset = 0,
    limit = 21
  ): Observable<CommunityPost[]> {
    this.ensureSession();
    const requestSession = this.cacheSession;

    const normalizedSearch = search.trim();
    const cacheKey = `${type}:${normalizedSearch.toLocaleLowerCase('de')}:${offset}:${limit}`;
    const cached = this.postCache.get(cacheKey);

    if (cached && Date.now() < cached.expiresAt) {
      return of(cached.posts);
    }

    const pending = this.postRequests.get(cacheKey);
    if (pending) return pending;

    let params = new HttpParams();
    if (type !== 'all') params = params.set('type', type);
    if (normalizedSearch) params = params.set('search', normalizedSearch);
    params = params.set('offset', offset).set('limit', limit);

    let request!: Observable<CommunityPost[]>;
    request = this.http.get<CommunityPost[]>(
      `${this.apiUrl}posts/`,
      { params }
    ).pipe(
      tap({
        next: posts => {
          if (
            this.cacheSession !== requestSession ||
            this.postRequests.get(cacheKey) !== request
          ) return;

          this.postCache.set(cacheKey, {
            posts,
            expiresAt: Date.now() + CommunityService.cacheLifetimeMs
          });
          this.postRequests.delete(cacheKey);
        },
        error: () => {
          if (this.postRequests.get(cacheKey) === request) {
            this.postRequests.delete(cacheKey);
          }
        }
      }),
      shareReplay({ bufferSize: 1, refCount: false })
    );

    this.postRequests.set(cacheKey, request);
    return request;
  }


  getPost(id: number): Observable<CommunityPost> {
    return this.http.get<CommunityPost>(`${this.apiUrl}posts/${id}/`);
  }


  createPost(payload: CreateCommunityPostPayload): Observable<CommunityPost> {
    return this.http.post<CommunityPost>(`${this.apiUrl}posts/`, payload).pipe(
      tap(() => this.invalidatePostCache())
    );
  }


  deletePost(id: number): Observable<void> {
    return this.http.delete<void>(`${this.apiUrl}posts/${id}/`).pipe(
      tap(() => this.invalidatePostCache())
    );
  }


  updatePost(
    id: number,
    payload: UpdateCommunityPostPayload
  ): Observable<CommunityPost> {
    return this.http.patch<CommunityPost>(
      `${this.apiUrl}posts/${id}/`,
      payload
    ).pipe(tap(() => this.invalidatePostCache()));
  }


  getShareOptions(): Observable<CommunityShareOptions> {
    return this.http.get<CommunityShareOptions>(`${this.apiUrl}share-options/`);
  }


  getComments(postId: number): Observable<CommunityComment[]> {
    return this.http.get<CommunityComment[]>(
      `${this.apiUrl}posts/${postId}/comments/`
    );
  }


  createComment(postId: number, content: string): Observable<CommunityComment> {
    return this.http.post<CommunityComment>(
      `${this.apiUrl}posts/${postId}/comments/`,
      { content }
    ).pipe(tap(() => this.invalidatePostCache()));
  }


  deleteComment(commentId: number): Observable<void> {
    return this.http.delete<void>(`${this.apiUrl}comments/${commentId}/`).pipe(
      tap(() => this.invalidatePostCache())
    );
  }


  toggleLike(postId: number): Observable<CommunityLikeResponse> {
    return this.http.post<CommunityLikeResponse>(
      `${this.apiUrl}posts/${postId}/like/`,
      {}
    ).pipe(tap(() => this.invalidatePostCache()));
  }


  ratePost(
    postId: number,
    value: number,
    comment: string
  ): Observable<CommunityRatingResponse> {
    return this.http.post<CommunityRatingResponse>(
      `${this.apiUrl}posts/${postId}/rating/`,
      { value, comment }
    ).pipe(tap(() => this.invalidatePostCache()));
  }


  reportPost(
    postId: number,
    reason: string,
    details: string
  ): Observable<{ detail: string; report_id: number }> {
    return this.http.post<{ detail: string; report_id: number }>(
      `${this.apiUrl}posts/${postId}/report/`,
      { reason, details }
    );
  }


  copyPost(postId: number): Observable<CommunityCopyResponse> {
    return this.http.post<CommunityCopyResponse>(
      `${this.apiUrl}posts/${postId}/copy/`,
      {}
    );
  }


  getBlockedUsers(): Observable<CommunityBlockedUser[]> {
    return this.http.get<CommunityBlockedUser[]>(`${this.apiUrl}blocks/`);
  }


  blockUser(userId: number): Observable<{ detail: string }> {
    return this.http.post<{ detail: string }>(
      `${this.apiUrl}users/${userId}/block/`,
      {}
    ).pipe(tap(() => this.invalidatePostCache()));
  }


  unblockUser(userId: number): Observable<void> {
    return this.http.delete<void>(`${this.apiUrl}users/${userId}/block/`).pipe(
      tap(() => this.invalidatePostCache())
    );
  }

  getUserProfile(userId: number): Observable<CommunityUserProfile> {
    return this.http.get<CommunityUserProfile>(`${this.apiUrl}users/${userId}/profile/`);
  }


  getPostsByAuthor(userId: number, limit = 50): Observable<CommunityPost[]> {
    const params = new HttpParams().set('author', userId).set('limit', limit);
    return this.http.get<CommunityPost[]>(`${this.apiUrl}posts/`, { params });
  }
}
