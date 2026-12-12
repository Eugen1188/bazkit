import {
  CommonModule
} from '@angular/common';

import {
  Component,
  HostListener,
  inject
} from '@angular/core';

import {
  NavigationEnd,
  Router,
  RouterModule
} from '@angular/router';

import {
  filter
} from 'rxjs/operators';

import {
  AuthService
} from '../services/auth.service';
import { UiIconComponent } from '../components/ui-icon/ui-icon.component';
import { BrandLogoComponent } from '../components/brand-logo/brand-logo.component';
import { FriendNotificationsService } from '../services/friend-notifications.service';
import {
  AIRecipeUsage,
  AIUsageService,
} from '../services/ai-usage.service';


@Component({
  selector: 'app-sidebar',

  standalone: true,

  imports: [
    CommonModule,
    RouterModule,
    BrandLogoComponent,
    UiIconComponent
  ],

  templateUrl:
    './sidebar.component.html',

  styleUrl:
    './sidebar.component.scss'
})
export class SidebarComponent {

  private authService =
    inject(AuthService);

  private router =
    inject(Router);

  /** Eine einzelne Liste gehört zum Bereich "Einkauf". */
  get onListPage(): boolean {
    return this.router.url.startsWith('/main/saved-list');
  }

  private aiUsageService =
    inject(AIUsageService);

  aiUsage: AIRecipeUsage | null = null;

  private friendNotifications =
    inject(FriendNotificationsService);

  /** Offene Anfragen + ungelesene Nachrichten für das Abzeichen. */
  get notificationCount(): number {
    return this.friendNotifications.counts.total;
  }

  get notificationLabel(): string {
    const count = this.notificationCount;
    return count > 99 ? '99+' : String(count);
  }


  get user() {
    return this.authService.getCurrentUser();
  }


  isMobileMoreOpen =
    false;

  /** Kleines Kontomenü hinter dem Pfeil neben dem Namen. */
  isUserMenuOpen = false;

  get isStaff(): boolean {
    return Boolean(this.user?.is_staff);
  }


  constructor() {

    this.friendNotifications.start();

    this.aiUsageService.load().subscribe({
      next: usage => { this.aiUsage = usage; },
      error: () => { this.aiUsage = null; },
    });

    this.router.events
      .pipe(
        filter(
          event =>
            event instanceof
            NavigationEnd
        )
      )
      .subscribe(
        () => {

          this.isMobileMoreOpen =
            false;
          this.isUserMenuOpen = false;
        }
      );
  }


  get userName():
    string {

    return (
      this.user?.first_name ||
      'Benutzer'
    );
  }


  get userInitial():
    string {

    return (
      this.user
        ?.first_name
        ?.charAt(0)
        ?.toUpperCase()
      ||
      '?'
    );
  }


  toggleMobileMore(
    event: MouseEvent
  ): void {

    event.stopPropagation();

    this.isMobileMoreOpen =
      !this.isMobileMoreOpen;
  }


  toggleUserMenu(event: MouseEvent): void {
    event.stopPropagation();
    this.isUserMenuOpen = !this.isUserMenuOpen;
  }


  closeUserMenu(): void {
    this.isUserMenuOpen = false;
  }


  @HostListener('document:keydown.escape')
  onEscape(): void {
    this.isUserMenuOpen = false;
  }


  closeMobileMore():
    void {

    this.isMobileMoreOpen =
      false;
  }


  @HostListener(
    'document:click'
  )
  onDocumentClick():
    void {

    this.isMobileMoreOpen =
      false;
    this.isUserMenuOpen = false;
  }


  logout():
    void {

    this.closeMobileMore();
    this.closeUserMenu();

    this.friendNotifications.stop();
    this.authService.logout();

    this.router.navigate([
      '/'
    ]);
  }

}
