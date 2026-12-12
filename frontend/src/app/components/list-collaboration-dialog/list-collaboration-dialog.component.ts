import { CommonModule } from '@angular/common';
import { Component, EventEmitter, HostListener, Input, OnInit, Output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';

import {
  SavedListCollaboration,
  SavedListInvitation,
  SavedListMember,
  SavedListRole,
  SavedListService,
} from '../../services/saved-list.service';
import { UiIconComponent } from '../ui-icon/ui-icon.component';
import { UiDialogDirective } from '../ui-primitives/ui-primitives.directive';


/**
 * "Gemeinsam nutzen": Freunde hinzufügen, per E-Mail oder Link einladen,
 * Rechte ändern und Mitglieder entfernen. Wird von der Listenansicht geöffnet.
 */
@Component({
  selector: 'app-list-collaboration-dialog',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, UiIconComponent, UiDialogDirective],
  templateUrl: './list-collaboration-dialog.component.html',
  styleUrl: './list-collaboration-dialog.component.scss',
})
export class ListCollaborationDialogComponent implements OnInit {
  @Input({ required: true }) listId!: number;
  @Input() isOwner = false;

  @Output() closed = new EventEmitter<void>();
  /** Kurze Rückmeldung für die Seite (Toast). */
  @Output() message = new EventEmitter<string>();
  /** Mitglieder haben sich geändert – die Seite sollte neu laden. */
  @Output() membersChanged = new EventEmitter<void>();

  collaboration: SavedListCollaboration | null = null;
  isCollaborationLoading = false;
  isInviting = false;
  addingFriendId: number | null = null;
  collaborationError = '';
  inviteEmail = '';
  inviteRole: Exclude<SavedListRole, 'owner'> = 'editor';
  lastInviteUrl = '';

  constructor(private readonly savedListService: SavedListService) {}

  ngOnInit(): void {
    this.loadCollaboration();
  }

  @HostListener('document:keydown.escape')
  onEscape(): void {
    this.closed.emit();
  }

  loadCollaboration(): void {
    this.isCollaborationLoading = true;
    this.collaborationError = '';
    this.savedListService.getCollaboration(this.listId).subscribe({
      next: collaboration => {
        this.collaboration = collaboration;
        this.isCollaborationLoading = false;
      },
      error: error => {
        this.collaborationError = this.apiError(error, 'Die Freigaben konnten nicht geladen werden.');
        this.isCollaborationLoading = false;
      },
    });
  }

  addFriend(userId: number): void {
    if (this.addingFriendId !== null) return;
    this.addingFriendId = userId;
    this.collaborationError = '';
    this.savedListService.addFriendToList(this.listId, userId, this.inviteRole).subscribe({
      next: member => {
        this.addingFriendId = null;
        this.message.emit(`${member.display_name} kann die Liste jetzt mitbenutzen.`);
        this.loadCollaboration();
        this.membersChanged.emit();
      },
      error: error => {
        this.addingFriendId = null;
        this.collaborationError = error?.error?.detail || 'Die Person konnte nicht hinzugefügt werden.';
      },
    });
  }

  createInvitation(asLink = false): void {
    if (!this.isOwner || this.isInviting) return;
    const email = asLink ? '' : this.inviteEmail.trim();
    if (!asLink && !email) {
      this.collaborationError = 'Bitte gib eine E-Mail-Adresse ein.';
      return;
    }
    this.isInviting = true;
    this.collaborationError = '';
    this.savedListService.inviteToList(this.listId, email, this.inviteRole).subscribe({
      next: invitation => {
        this.isInviting = false;
        this.inviteEmail = '';
        this.lastInviteUrl = invitation.invite_url;
        this.loadCollaboration();
        this.message.emit(email && invitation.email_sent
          ? 'Die Einladung wurde per E-Mail versendet.'
          : email
            ? 'Der Link wurde erstellt. Die E-Mail konnte nicht versendet werden – kopiere den Link manuell.'
            : 'Der Einladungslink wurde erstellt.');
      },
      error: error => {
        this.isInviting = false;
        this.collaborationError = this.apiError(error, 'Die Einladung konnte nicht erstellt werden.');
      },
    });
  }

  async copyInviteLink(url = this.lastInviteUrl): Promise<void> {
    if (!url) return;
    if (navigator.clipboard?.writeText) {
      try {
        await navigator.clipboard.writeText(url);
        this.message.emit('Einladungslink wurde kopiert.');
        return;
      } catch {
        // Auf HTTP-Seiten ist die moderne Zwischenablage häufig gesperrt.
      }
    }
    const input = document.createElement('textarea');
    input.value = url;
    input.setAttribute('readonly', '');
    input.style.position = 'fixed';
    input.style.left = '-9999px';
    document.body.appendChild(input);
    input.select();
    let copied = false;
    try {
      copied = document.execCommand('copy');
    } catch {
      copied = false;
    } finally {
      document.body.removeChild(input);
    }
    this.message.emit(copied ? 'Einladungslink wurde kopiert.' : 'Der Link konnte nicht kopiert werden.');
  }

  updateMemberRole(member: SavedListMember, role: Exclude<SavedListRole, 'owner'>): void {
    if (!this.isOwner || member.id === null) return;
    this.savedListService.updateMemberRole(this.listId, member.id, role).subscribe({
      next: () => this.loadCollaboration(),
      error: error => this.collaborationError = this.apiError(error, 'Die Berechtigung konnte nicht geändert werden.'),
    });
  }

  removeMember(member: SavedListMember): void {
    if (!this.isOwner || member.id === null) return;
    if (!confirm(`${member.display_name} wirklich aus der Liste entfernen?`)) return;
    this.savedListService.removeMember(this.listId, member.id).subscribe({
      next: () => {
        this.loadCollaboration();
        this.membersChanged.emit();
      },
      error: error => this.collaborationError = this.apiError(error, 'Die Person konnte nicht entfernt werden.'),
    });
  }

  updateInvitationRole(invitation: SavedListInvitation, role: Exclude<SavedListRole, 'owner'>): void {
    if (!this.isOwner) return;
    this.savedListService.updateInvitationRole(this.listId, invitation.id, role).subscribe({
      next: () => this.loadCollaboration(),
      error: error => this.collaborationError = this.apiError(error, 'Die Berechtigung konnte nicht geändert werden.'),
    });
  }

  revokeInvitation(invitation: SavedListInvitation): void {
    if (!this.isOwner) return;
    this.savedListService.revokeInvitation(this.listId, invitation.id).subscribe({
      next: () => this.loadCollaboration(),
      error: error => this.collaborationError = this.apiError(error, 'Die Einladung konnte nicht zurückgezogen werden.'),
    });
  }

  memberInitial(member: SavedListMember): string {
    return member.display_name.charAt(0).toUpperCase() || '?';
  }

  roleLabel(role: SavedListRole): string {
    if (role === 'owner') return 'Eigentümer';
    return role === 'editor' ? 'Kann bearbeiten' : 'Kann ansehen';
  }

  formatDate(date: string): string {
    return new Intl.DateTimeFormat('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' }).format(new Date(date));
  }

  private apiError(error: unknown, fallback: string): string {
    const response = error as { error?: { detail?: string; email?: string[]; role?: string[] } | string };
    if (typeof response.error === 'string') {
      const message = response.error.trim();
      if (message && !/^<!doctype html|^<html/i.test(message)) return message;
    }
    const details = typeof response.error === 'object' ? response.error : undefined;
    return details?.detail || details?.email?.[0] || details?.role?.[0] || fallback;
  }
}
