import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { forkJoin } from 'rxjs';

import { UiCardDirective } from '../../components/ui-primitives/ui-primitives.directive';
import { UiStateComponent } from '../../components/ui-state/ui-state.component';
import { CommunityPost, CommunityUserProfile } from '../../models/community.model';
import { CommunityService } from '../../services/community.service';
import { UiIconComponent } from '../../components/ui-icon/ui-icon.component';


/** Öffentliches Kurzprofil eines Community-Mitglieds mit seinen Beiträgen. */
@Component({
  selector: 'app-community-profile',
  standalone: true,
  imports: [
    UiIconComponent,CommonModule, RouterLink, UiCardDirective, UiStateComponent],
  templateUrl: './community-profile.component.html',
  styleUrl: './community-profile.component.scss',
})
export class CommunityProfileComponent implements OnInit {
  profile: CommunityUserProfile | null = null;
  posts: CommunityPost[] = [];
  loading = true;
  notFound = false;

  readonly typeLabels: Record<string, string> = {
    recipe: 'Rezept',
    list: 'Liste',
    thread: 'Beitrag',
  };

  constructor(
    private readonly route: ActivatedRoute,
    private readonly community: CommunityService,
  ) {}

  ngOnInit(): void {
    const userId = Number(this.route.snapshot.paramMap.get('id'));
    if (!userId) {
      this.loading = false;
      this.notFound = true;
      return;
    }
    forkJoin({
      profile: this.community.getUserProfile(userId),
      posts: this.community.getPostsByAuthor(userId),
    }).subscribe({
      next: ({ profile, posts }) => {
        this.profile = profile;
        this.posts = posts;
        this.loading = false;
      },
      error: () => {
        this.loading = false;
        this.notFound = true;
      },
    });
  }
}
