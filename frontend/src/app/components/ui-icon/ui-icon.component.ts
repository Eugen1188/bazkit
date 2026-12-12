import { CommonModule } from '@angular/common';
import { Component, Input } from '@angular/core';


/*
 * Einheitliche Icons für bazkit im Stil von Lucide (https://lucide.dev).
 * Lucide steht unter der ISC-Lizenz:
 * Copyright (c) for portions of Lucide are held by Cole Bemis 2013-2022 as part of
 * Feather (MIT). All other copyright (c) for Lucide are held by Lucide Contributors 2022.
 * Permission to use, copy, modify, and/or distribute this software for any purpose with
 * or without fee is hereby granted, provided that the above copyright notice and this
 * permission notice appear in all copies.
 *
 * Inline-SVGs in den Templates verwenden dieselben Zeichnungen, damit überall die
 * gleiche Linienstärke, Rundung und Formensprache gilt. Gegenstände (Tasche, Kalender,
 * Herz …) haben eine dezente Fläche in der Akzentfarbe (Duotone).
 */
export type UiIconName =
  | 'plus'
  | 'chevron-left'
  | 'chevron-right'
  | 'chevron-up'
  | 'chevron-down'
  | 'x'
  | 'check'
  | 'trash'
  | 'save'
  | 'lock'
  | 'timer'
  | 'clock'
  | 'users'
  | 'users-round'
  | 'user'
  | 'user-plus'
  | 'carrot'
  | 'list-ordered'
  | 'lightbulb'
  | 'pencil'
  | 'utensils'
  | 'eye'
  | 'eye-off'
  | 'share'
  | 'log-out'
  | 'message-square'
  | 'message-circle'
  | 'send'
  | 'more-vertical'
  | 'messages-square'
  | 'flag'
  | 'ban'
  | 'heart'
  | 'copy'
  | 'clipboard-list'
  | 'list'
  | 'shopping-bag'
  | 'shopping-basket'
  | 'shopping-cart'
  | 'book'
  | 'book-open'
  | 'calendar'
  | 'calendar-days'
  | 'calendar-check'
  | 'alert-circle'
  | 'camera'
  | 'upload'
  | 'search'
  | 'mail'
  | 'shield-check'
  | 'bell'
  | 'palette'
  | 'home'
  | 'settings'
  | 'crown'
  | 'star'
  | 'sparkles'
  | 'arrow-left'
  | 'chef-hat'
  | 'arrow-right'
  | 'arrow-up'
  | 'arrow-down'
  | 'download'
  | 'refresh'
  | 'sun'
  | 'moon'
  | 'plate'
  | 'ingredient'
  | 'steps'
  | 'idea'
  | 'cart'
  | 'cart';


@Component({
  selector: 'app-ui-icon',
  standalone: true,
  imports: [CommonModule],
  template: `
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <ng-container [ngSwitch]="name">
        <ng-container *ngSwitchCase="'plus'"><path d="M5 12h14"></path><path d="M12 5v14"></path></ng-container>
        <ng-container *ngSwitchCase="'chevron-left'"><path d="m15 18-6-6 6-6"></path></ng-container>
        <ng-container *ngSwitchCase="'chevron-right'"><path d="m9 18 6-6-6-6"></path></ng-container>
        <ng-container *ngSwitchCase="'chevron-up'"><path d="m18 15-6-6-6 6"></path></ng-container>
        <ng-container *ngSwitchCase="'chevron-down'"><path d="m6 9 6 6 6-6"></path></ng-container>
        <ng-container *ngSwitchCase="'x'"><path d="M18 6 6 18"></path><path d="m6 6 12 12"></path></ng-container>
        <ng-container *ngSwitchCase="'check'"><path d="M20 6 9 17l-5-5"></path></ng-container>
        <ng-container *ngSwitchCase="'trash'"><path d="M3 6h18"></path><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6" style="fill:currentColor;fill-opacity:.22"></path><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path><path d="M10 11v6"></path><path d="M14 11v6"></path></ng-container>
        <ng-container *ngSwitchCase="'save'"><path d="M15.2 3a2 2 0 0 1 1.4.6l3.8 3.8a2 2 0 0 1 .6 1.4V19a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z" style="fill:currentColor;fill-opacity:.22"></path><path d="M17 21v-7a1 1 0 0 0-1-1H8a1 1 0 0 0-1 1v7"></path><path d="M7 3v4a1 1 0 0 0 1 1h7"></path></ng-container>
        <ng-container *ngSwitchCase="'lock'"><rect width="18" height="11" x="3" y="11" rx="2" style="fill:currentColor;fill-opacity:.22"></rect><path d="M7 11V7a5 5 0 0 1 10 0v4"></path></ng-container>
        <ng-container *ngSwitchCase="'timer'"><path d="M10 2h4"></path><path d="M12 14l3-3"></path><circle cx="12" cy="14" r="8" style="fill:currentColor;fill-opacity:.22"></circle></ng-container>
        <ng-container *ngSwitchCase="'clock'"><circle cx="12" cy="12" r="10" style="fill:currentColor;fill-opacity:.22"></circle><path d="M12 6v6l4 2"></path></ng-container>
        <ng-container *ngSwitchCase="'users'"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"></path><circle cx="9" cy="7" r="4" style="fill:currentColor;fill-opacity:.22"></circle><path d="M22 21v-2a4 4 0 0 0-3-3.87"></path><path d="M16 3.13a4 4 0 0 1 0 7.75"></path></ng-container>
        <ng-container *ngSwitchCase="'users-round'"><path d="M18 21a8 8 0 0 0-16 0"></path><circle cx="10" cy="8" r="5" style="fill:currentColor;fill-opacity:.22"></circle><path d="M22 20c0-3.37-2-6.5-4-8a5 5 0 0 0-.45-8.3"></path></ng-container>
        <ng-container *ngSwitchCase="'user'"><circle cx="12" cy="8" r="5" style="fill:currentColor;fill-opacity:.22"></circle><path d="M20 21a8 8 0 0 0-16 0"></path></ng-container>
        <ng-container *ngSwitchCase="'user-plus'"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"></path><circle cx="9" cy="7" r="4" style="fill:currentColor;fill-opacity:.22"></circle><path d="M19 8v6"></path><path d="M22 11h-6"></path></ng-container>
        <ng-container *ngSwitchCase="'carrot'"><path d="M2.27 21.7s9.87-3.5 12.73-6.36a4.5 4.5 0 0 0-6.36-6.37C5.77 11.84 2.27 21.7 2.27 21.7z" style="fill:currentColor;fill-opacity:.22"></path><path d="M8.64 14l-2.05-2.04"></path><path d="M15.34 15l-2.46-2.46"></path><path d="M22 9s-1.33-2-3.5-2C16.86 7 15 9 15 9s1.33 2 3.5 2S22 9 22 9z"></path><path d="M15 2s-2 1.33-2 3.5S15 9 15 9s2-1.84 2-3.5C17 3.33 15 2 15 2z"></path></ng-container>
        <ng-container *ngSwitchCase="'list-ordered'"><path d="M10 12h11"></path><path d="M10 18h11"></path><path d="M10 6h11"></path><path d="M4 10h2"></path><path d="M4 6h1v4"></path><path d="M6 18H4c0-1 2-2 2-3s-1-1.5-2-1"></path></ng-container>
        <ng-container *ngSwitchCase="'lightbulb'"><path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5" style="fill:currentColor;fill-opacity:.22"></path><path d="M9 18h6"></path><path d="M10 22h4"></path></ng-container>
        <ng-container *ngSwitchCase="'pencil'"><path d="M21.17 6.81a1 1 0 0 0-3.99-3.98L3.84 16.17a2 2 0 0 0-.5.83l-1.32 4.35a.5.5 0 0 0 .62.62l4.35-1.32a2 2 0 0 0 .83-.5z" style="fill:currentColor;fill-opacity:.22"></path><path d="m15 5 4 4"></path></ng-container>
        <ng-container *ngSwitchCase="'utensils'"><path d="M3 2v7c0 1.1.9 2 2 2h4a2 2 0 0 0 2-2V2"></path><path d="M7 2v20"></path><path d="M21 15V2a5 5 0 0 0-5 5v6c0 1.1.9 2 2 2h3Zm0 0v7"></path></ng-container>
        <ng-container *ngSwitchCase="'eye'"><path d="M2.06 12.35a1 1 0 0 1 0-.7 10.75 10.75 0 0 1 19.88 0 1 1 0 0 1 0 .7 10.75 10.75 0 0 1-19.88 0" style="fill:currentColor;fill-opacity:.22"></path><circle cx="12" cy="12" r="3"></circle></ng-container>
        <ng-container *ngSwitchCase="'eye-off'"><path d="M10.73 5.08A10.43 10.43 0 0 1 12 5c4.97 0 9.16 3.11 10.94 7.35a1 1 0 0 1 0 .7 10.8 10.8 0 0 1-1.44 2.49"></path><path d="M14.08 14.16a3 3 0 0 1-4.24-4.24"></path><path d="M17.48 17.5a10.75 10.75 0 0 1-15.42-5.15 1 1 0 0 1 0-.7 10.75 10.75 0 0 1 4.45-5.14"></path><path d="m2 2 20 20"></path></ng-container>
        <ng-container *ngSwitchCase="'share'"><circle cx="18" cy="5" r="3"></circle><circle cx="6" cy="12" r="3"></circle><circle cx="18" cy="19" r="3"></circle><path d="m8.59 13.51 6.83 3.98"></path><path d="m15.41 6.51-6.82 3.98"></path></ng-container>
        <ng-container *ngSwitchCase="'log-out'"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"></path><path d="m16 17 5-5-5-5"></path><path d="M21 12H9"></path></ng-container>
        <ng-container *ngSwitchCase="'message-square'"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" style="fill:currentColor;fill-opacity:.22"></path></ng-container>
        <ng-container *ngSwitchCase="'message-circle'"><path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z" style="fill:currentColor;fill-opacity:.22"></path></ng-container>
        <ng-container *ngSwitchCase="'more-vertical'"><circle cx="12" cy="5" r="1.6" style="fill:currentColor"></circle><circle cx="12" cy="12" r="1.6" style="fill:currentColor"></circle><circle cx="12" cy="19" r="1.6" style="fill:currentColor"></circle></ng-container>
        <ng-container *ngSwitchCase="'send'"><path d="M14.5 21.7a.5.5 0 0 0 .9-.1l6.5-19a.5.5 0 0 0-.6-.6l-19 6.5a.5.5 0 0 0-.1.9l7.9 3.2a2 2 0 0 1 1.1 1.1z" style="fill:currentColor;fill-opacity:.22"></path><path d="m21.9 2.1-10.9 10.9"></path></ng-container>
        <ng-container *ngSwitchCase="'messages-square'"><path d="M14 9a2 2 0 0 1-2 2H6l-4 4V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2z" style="fill:currentColor;fill-opacity:.22"></path><path d="M18 9h2a2 2 0 0 1 2 2v11l-4-4h-6a2 2 0 0 1-2-2v-1"></path></ng-container>
        <ng-container *ngSwitchCase="'flag'"><path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z" style="fill:currentColor;fill-opacity:.22"></path><path d="M4 22v-7"></path></ng-container>
        <ng-container *ngSwitchCase="'ban'"><circle cx="12" cy="12" r="10"></circle><path d="m4.9 4.9 14.2 14.2"></path></ng-container>
        <ng-container *ngSwitchCase="'heart'"><path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"></path></ng-container>
        <ng-container *ngSwitchCase="'copy'"><rect width="14" height="14" x="8" y="8" rx="2" style="fill:currentColor;fill-opacity:.22"></rect><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"></path></ng-container>
        <ng-container *ngSwitchCase="'clipboard-list'"><rect width="8" height="4" x="8" y="2" rx="1"></rect><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2" style="fill:currentColor;fill-opacity:.22"></path><path d="M12 11h4"></path><path d="M12 16h4"></path><path d="M8 11h.01"></path><path d="M8 16h.01"></path></ng-container>
        <ng-container *ngSwitchCase="'list'"><path d="M3 6h.01"></path><path d="M3 12h.01"></path><path d="M3 18h.01"></path><path d="M8 6h13"></path><path d="M8 12h13"></path><path d="M8 18h13"></path></ng-container>
        <ng-container *ngSwitchCase="'shopping-bag'"><path d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4Z" style="fill:currentColor;fill-opacity:.22"></path><path d="M3 6h18"></path><path d="M16 10a4 4 0 0 1-8 0"></path></ng-container>
        <ng-container *ngSwitchCase="'shopping-basket'"><path d="m15 11-1 9"></path><path d="m19 11-4-7"></path><path d="M2 11h20"></path><path d="m3.5 11 1.6 7.4a2 2 0 0 0 2 1.6h9.8a2 2 0 0 0 2-1.6l1.7-7.4"></path><path d="M4.5 15.5h15"></path><path d="m5 11 4-7"></path><path d="m9 11 1 9"></path></ng-container>
        <ng-container *ngSwitchCase="'shopping-cart'"><circle cx="8" cy="21" r="1"></circle><circle cx="19" cy="21" r="1"></circle><path d="M2.05 2.05h2l2.66 12.42a2 2 0 0 0 2 1.58h9.78a2 2 0 0 0 1.95-1.57l1.65-7.43H5.12"></path></ng-container>
        <ng-container *ngSwitchCase="'book'"><path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H19a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1H6.5a1 1 0 0 1 0-5H20" style="fill:currentColor;fill-opacity:.22"></path></ng-container>
        <ng-container *ngSwitchCase="'book-open'"><path d="M12 7v14"></path><path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z" style="fill:currentColor;fill-opacity:.22"></path></ng-container>
        <ng-container *ngSwitchCase="'calendar'"><path d="M8 2v4"></path><path d="M16 2v4"></path><rect width="18" height="18" x="3" y="4" rx="2" style="fill:currentColor;fill-opacity:.22"></rect><path d="M3 10h18"></path></ng-container>
        <ng-container *ngSwitchCase="'calendar-days'"><path d="M8 2v4"></path><path d="M16 2v4"></path><rect width="18" height="18" x="3" y="4" rx="2" style="fill:currentColor;fill-opacity:.22"></rect><path d="M3 10h18"></path><path d="M8 14h.01"></path><path d="M12 14h.01"></path><path d="M16 14h.01"></path><path d="M8 18h.01"></path><path d="M12 18h.01"></path><path d="M16 18h.01"></path></ng-container>
        <ng-container *ngSwitchCase="'calendar-check'"><path d="M8 2v4"></path><path d="M16 2v4"></path><rect width="18" height="18" x="3" y="4" rx="2" style="fill:currentColor;fill-opacity:.22"></rect><path d="M3 10h18"></path><path d="m9 16 2 2 4-4"></path></ng-container>
        <ng-container *ngSwitchCase="'alert-circle'"><circle cx="12" cy="12" r="10" style="fill:currentColor;fill-opacity:.22"></circle><path d="M12 8v4"></path><path d="M12 16h.01"></path></ng-container>
        <ng-container *ngSwitchCase="'camera'"><path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z" style="fill:currentColor;fill-opacity:.22"></path><circle cx="12" cy="13" r="3"></circle></ng-container>
        <ng-container *ngSwitchCase="'upload'"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><path d="m17 8-5-5-5 5"></path><path d="M12 3v12"></path></ng-container>
        <ng-container *ngSwitchCase="'search'"><circle cx="11" cy="11" r="8" style="fill:currentColor;fill-opacity:.22"></circle><path d="m21 21-4.3-4.3"></path></ng-container>
        <ng-container *ngSwitchCase="'mail'"><rect width="20" height="16" x="2" y="4" rx="2" style="fill:currentColor;fill-opacity:.22"></rect><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"></path></ng-container>
        <ng-container *ngSwitchCase="'shield-check'"><path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z" style="fill:currentColor;fill-opacity:.22"></path><path d="m9 12 2 2 4-4"></path></ng-container>
        <ng-container *ngSwitchCase="'bell'"><path d="M10.27 21a2 2 0 0 0 3.46 0"></path><path d="M3.26 15.33A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.67C19.41 13.96 18 12.5 18 8A6 6 0 0 0 6 8c0 4.5-1.41 5.96-2.74 7.33" style="fill:currentColor;fill-opacity:.22"></path></ng-container>
        <ng-container *ngSwitchCase="'palette'"><circle cx="13.5" cy="6.5" r=".5" fill="currentColor"></circle><circle cx="17.5" cy="10.5" r=".5" fill="currentColor"></circle><circle cx="8.5" cy="7.5" r=".5" fill="currentColor"></circle><circle cx="6.5" cy="12.5" r=".5" fill="currentColor"></circle><path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.93 0 1.65-.75 1.65-1.69 0-.44-.18-.84-.44-1.13-.29-.29-.44-.65-.44-1.13a1.64 1.64 0 0 1 1.67-1.67h2c3.05 0 5.55-2.5 5.55-5.55C21.96 6.01 17.46 2 12 2z" style="fill:currentColor;fill-opacity:.22"></path></ng-container>
        <ng-container *ngSwitchCase="'home'"><path d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8"></path><path d="M3 10a2 2 0 0 1 .709-1.528l7-5.999a2 2 0 0 1 2.582 0l7 5.999A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" style="fill:currentColor;fill-opacity:.22"></path></ng-container>
        <ng-container *ngSwitchCase="'settings'"><path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z" style="fill:currentColor;fill-opacity:.22"></path><circle cx="12" cy="12" r="3"></circle></ng-container>
        <ng-container *ngSwitchCase="'crown'"><path d="M11.562 3.266a.5.5 0 0 1 .876 0L15.39 8.87a1 1 0 0 0 1.516.294L21.183 5.5a.5.5 0 0 1 .798.519l-2.834 10.246a1 1 0 0 1-.956.734H5.81a1 1 0 0 1-.957-.734L2.02 6.02a.5.5 0 0 1 .798-.519l4.276 3.664a1 1 0 0 0 1.516-.294z" style="fill:currentColor;fill-opacity:.22"></path><path d="M5 21h14"></path></ng-container>
        <ng-container *ngSwitchCase="'star'"><path d="M11.525 2.295a.53.53 0 0 1 .95 0l2.31 4.679a2.12 2.12 0 0 0 1.595 1.16l5.166.756a.53.53 0 0 1 .294.904l-3.736 3.638a2.12 2.12 0 0 0-.611 1.878l.882 5.14a.53.53 0 0 1-.771.56l-4.618-2.428a2.12 2.12 0 0 0-1.973 0L6.396 21.01a.53.53 0 0 1-.77-.56l.881-5.139a2.12 2.12 0 0 0-.611-1.879L2.16 9.795a.53.53 0 0 1 .294-.906l5.165-.755a2.12 2.12 0 0 0 1.597-1.16z"></path></ng-container>
        <ng-container *ngSwitchCase="'sparkles'"><path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z" style="fill:currentColor;fill-opacity:.22"></path><path d="M20 3v4"></path><path d="M22 5h-4"></path><path d="M4 17v2"></path><path d="M5 18H3"></path></ng-container>
        <ng-container *ngSwitchCase="'arrow-left'"><path d="m12 19-7-7 7-7"></path><path d="M19 12H5"></path></ng-container>
        <ng-container *ngSwitchCase="'chef-hat'"><path d="M17 21a1 1 0 0 0 1-1v-5.35c0-.457.316-.844.727-1.041a4 4 0 0 0-2.134-7.589 5 5 0 0 0-9.186 0 4 4 0 0 0-2.134 7.588c.411.198.727.585.727 1.041V20a1 1 0 0 0 1 1Z" style="fill:currentColor;fill-opacity:.22"></path><path d="M6 17h12"></path></ng-container>
        <ng-container *ngSwitchCase="'arrow-right'"><path d="M5 12h14"></path><path d="m12 5 7 7-7 7"></path></ng-container>
        <ng-container *ngSwitchCase="'arrow-up'"><path d="m5 12 7-7 7 7"></path><path d="M12 19V5"></path></ng-container>
        <ng-container *ngSwitchCase="'arrow-down'"><path d="M12 5v14"></path><path d="m19 12-7 7-7-7"></path></ng-container>
        <ng-container *ngSwitchCase="'download'"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><path d="m7 10 5 5 5-5"></path><path d="M12 15V3"></path></ng-container>
        <ng-container *ngSwitchCase="'refresh'"><path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8"></path><path d="M21 3v5h-5"></path></ng-container>
        <ng-container *ngSwitchCase="'sun'"><circle cx="12" cy="12" r="4" style="fill:currentColor;fill-opacity:.22"></circle><path d="M12 2v2"></path><path d="M12 20v2"></path><path d="m4.93 4.93 1.41 1.41"></path><path d="m17.66 17.66 1.41 1.41"></path><path d="M2 12h2"></path><path d="M20 12h2"></path><path d="m6.34 17.66-1.41 1.41"></path><path d="m19.07 4.93-1.41 1.41"></path></ng-container>
        <ng-container *ngSwitchCase="'moon'"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z" style="fill:currentColor;fill-opacity:.22"></path></ng-container>
        <ng-container *ngSwitchCase="'plate'"><path d="M3 2v7c0 1.1.9 2 2 2h4a2 2 0 0 0 2-2V2"></path><path d="M7 2v20"></path><path d="M21 15V2a5 5 0 0 0-5 5v6c0 1.1.9 2 2 2h3Zm0 0v7"></path></ng-container>
        <ng-container *ngSwitchCase="'ingredient'"><path d="M2.27 21.7s9.87-3.5 12.73-6.36a4.5 4.5 0 0 0-6.36-6.37C5.77 11.84 2.27 21.7 2.27 21.7z" style="fill:currentColor;fill-opacity:.22"></path><path d="M8.64 14l-2.05-2.04"></path><path d="M15.34 15l-2.46-2.46"></path><path d="M22 9s-1.33-2-3.5-2C16.86 7 15 9 15 9s1.33 2 3.5 2S22 9 22 9z"></path><path d="M15 2s-2 1.33-2 3.5S15 9 15 9s2-1.84 2-3.5C17 3.33 15 2 15 2z"></path></ng-container>
        <ng-container *ngSwitchCase="'steps'"><path d="M10 12h11"></path><path d="M10 18h11"></path><path d="M10 6h11"></path><path d="M4 10h2"></path><path d="M4 6h1v4"></path><path d="M6 18H4c0-1 2-2 2-3s-1-1.5-2-1"></path></ng-container>
        <ng-container *ngSwitchCase="'idea'"><path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5" style="fill:currentColor;fill-opacity:.22"></path><path d="M9 18h6"></path><path d="M10 22h4"></path></ng-container>
        <ng-container *ngSwitchCase="'cart'"><path d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4Z" style="fill:currentColor;fill-opacity:.22"></path><path d="M3 6h18"></path><path d="M16 10a4 4 0 0 1-8 0"></path></ng-container>
      </ng-container>
    </svg>
  `,
  styles: [`
    :host { display: inline-flex; width: 1em; height: 1em; line-height: 1; }
    svg { width: 100%; height: 100%; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
    :host(.filled) svg { fill: currentColor; }
  `]
})
export class UiIconComponent {
  @Input({ required: true }) name!: UiIconName;
}
