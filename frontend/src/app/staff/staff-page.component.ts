import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';

import {
  UiButtonDirective,
  UiCardDirective,
} from '../components/ui-primitives/ui-primitives.directive';
import { UiStateComponent } from '../components/ui-state/ui-state.component';
import {
  StaffComment,
  StaffPost,
  StaffReport,
  StaffService,
  StaffStats,
  StaffUser,
} from '../services/staff.service';


type StaffTab = 'stats' | 'users' | 'posts' | 'reports' | 'comments';


/**
 * Verwaltung für den Betreiber: Statistik, Nutzer sperren und Community
 * moderieren. Das Backend erlaubt die Daten nur Konten mit is_staff.
 */
@Component({
  selector: 'app-staff-page',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, UiButtonDirective, UiCardDirective, UiStateComponent],
  templateUrl: './staff-page.component.html',
  styleUrl: './staff-page.component.scss',
})
export class StaffPageComponent implements OnInit {
  readonly tabs: { key: StaffTab; label: string }[] = [
    { key: 'stats', label: 'Statistik' },
    { key: 'users', label: 'Nutzer' },
    { key: 'reports', label: 'Meldungen' },
    { key: 'posts', label: 'Beiträge' },
    { key: 'comments', label: 'Kommentare' },
  ];

  tab: StaffTab = 'stats';
  loading = false;
  error = '';
  notice = '';
  forbidden = false;
  query = '';
  reportedOnly = false;
  reportStatus = 'open';

  stats: StaffStats | null = null;
  users: StaffUser[] = [];
  posts: StaffPost[] = [];
  comments: StaffComment[] = [];
  reports: StaffReport[] = [];
  resultCount = 0;

  constructor(private readonly staff: StaffService) {}

  ngOnInit(): void {
    this.load();
  }

  get maxSignups(): number {
    return Math.max(1, ...(this.stats?.users.signups_last_14_days ?? []).map(day => day.count));
  }

  selectTab(tab: StaffTab): void {
    if (this.tab === tab) return;
    this.tab = tab;
    this.query = '';
    this.notice = '';
    this.load();
  }

  load(): void {
    this.loading = true;
    this.error = '';
    const done = () => { this.loading = false; };
    const fail = (error: { status?: number }) => {
      this.loading = false;
      if (error?.status === 403) {
        this.forbidden = true;
        return;
      }
      this.error = 'Die Daten konnten nicht geladen werden.';
    };

    switch (this.tab) {
      case 'stats':
        this.staff.stats().subscribe({ next: stats => { this.stats = stats; done(); }, error: fail });
        break;
      case 'users':
        this.staff.users(this.query).subscribe({
          next: page => { this.users = page.results; this.resultCount = page.count; done(); },
          error: fail,
        });
        break;
      case 'posts':
        this.staff.posts(this.query, this.reportedOnly).subscribe({
          next: page => { this.posts = page.results; this.resultCount = page.count; done(); },
          error: fail,
        });
        break;
      case 'comments':
        this.staff.comments(this.query).subscribe({
          next: page => { this.comments = page.results; this.resultCount = page.count; done(); },
          error: fail,
        });
        break;
      case 'reports':
        this.staff.reports(this.reportStatus).subscribe({
          next: page => { this.reports = page.results; this.resultCount = page.count; done(); },
          error: fail,
        });
        break;
    }
  }

  toggleActive(user: StaffUser): void {
    const action = user.is_active ? 'sperren' : 'wieder freigeben';
    if (!window.confirm(`${user.email} wirklich ${action}?`)) return;
    this.staff.setUserActive(user.id, !user.is_active).subscribe({
      next: result => {
        user.is_active = result.is_active;
        this.notice = result.is_active ? 'Konto freigegeben.' : 'Konto gesperrt.';
      },
      error: () => { this.error = 'Das Konto konnte nicht geändert werden.'; },
    });
  }

  wipeCommunity(user: StaffUser): void {
    if (!window.confirm(`Alle Community-Beiträge und Kommentare von ${user.email} löschen? Das kann nicht rückgängig gemacht werden.`)) {
      return;
    }
    this.staff.deleteUserCommunityContent(user.id).subscribe({
      next: result => {
        user.community_posts = 0;
        this.notice = `${result.posts_deleted} Beiträge und ${result.comments_deleted} Kommentare gelöscht.`;
      },
      error: () => { this.error = 'Die Inhalte konnten nicht gelöscht werden.'; },
    });
  }

  deletePost(post: StaffPost): void {
    if (!window.confirm(`Beitrag „${post.title}“ endgültig löschen?`)) return;
    this.staff.deletePost(post.id).subscribe({
      next: () => {
        this.posts = this.posts.filter(item => item.id !== post.id);
        this.reports = this.reports.filter(report => report.post.id !== post.id);
        this.notice = 'Beitrag gelöscht.';
      },
      error: () => { this.error = 'Der Beitrag konnte nicht gelöscht werden.'; },
    });
  }

  deleteReportedPost(report: StaffReport): void {
    if (!window.confirm(`Beitrag „${report.post.title}“ endgültig löschen?`)) return;
    this.staff.deletePost(report.post.id).subscribe({
      next: () => {
        this.reports = this.reports.filter(item => item.post.id !== report.post.id);
        this.notice = 'Beitrag gelöscht.';
      },
      error: () => { this.error = 'Der Beitrag konnte nicht gelöscht werden.'; },
    });
  }

  deleteComment(comment: StaffComment): void {
    if (!window.confirm('Kommentar endgültig löschen?')) return;
    this.staff.deleteComment(comment.id).subscribe({
      next: () => {
        this.comments = this.comments.filter(item => item.id !== comment.id);
        this.notice = 'Kommentar gelöscht.';
      },
      error: () => { this.error = 'Der Kommentar konnte nicht gelöscht werden.'; },
    });
  }

  setReportStatus(report: StaffReport, status: string): void {
    this.staff.setReportStatus(report.id, status).subscribe({
      next: () => {
        this.reports = this.reports.filter(item => item.id !== report.id);
        this.notice = status === 'dismissed' ? 'Meldung abgewiesen.' : 'Meldung erledigt.';
      },
      error: () => { this.error = 'Die Meldung konnte nicht geändert werden.'; },
    });
  }
}
