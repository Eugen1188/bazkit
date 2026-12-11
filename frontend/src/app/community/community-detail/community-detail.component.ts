import { QuantityPipe } from '../../pipes/quantity.pipe';
import {
  CommonModule
} from '@angular/common';

import {
  Component,
  OnInit
} from '@angular/core';

import {
  FormsModule
} from '@angular/forms';

import {
  ActivatedRoute,
  Router,
  RouterLink
} from '@angular/router';

import {
  CommunityComment,
  CommunityPost
} from '../../models/community.model';

import {
  CommunityService
} from '../../services/community.service';
import { UiStateComponent } from '../../components/ui-state/ui-state.component';
import {
  UiButtonDirective,
  UiCardDirective,
  UiDialogDirective,
} from '../../components/ui-primitives/ui-primitives.directive';
import { PremiumLockComponent } from '../../components/premium-lock/premium-lock.component';
import { UiIconComponent } from '../../components/ui-icon/ui-icon.component';


@Component({
  selector:
    'app-community-detail',

  standalone:
    true,

  imports: [
    UiIconComponent,
    QuantityPipe,
    PremiumLockComponent,
    CommonModule,
    FormsModule,
    UiStateComponent,
    UiButtonDirective,
    UiCardDirective,
    UiDialogDirective,
    RouterLink
  ],

  templateUrl:
    './community-detail.component.html',

  styleUrl:
    './community-detail.component.scss'
})
export class CommunityDetailComponent
implements OnInit {

  post:
    CommunityPost | null =
      null;


  comments:
    CommunityComment[] =
      [];


  commentText =
    '';


  isLoading =
    true;


  isSubmittingComment =
    false;


  isCopying =
    false;


  isRating =
    false;


  selectedRating:
    number | null =
      null;


  ratingComment =
    '';


  ratingError =
    '';


  ratingSuccess =
    '';


  isEditingRating =
    false;


  ratingJustSubmitted =
    false;

  isEditing = false;
  isSavingPost = false;
  isDeletingPost = false;
  isReportDialogOpen = false;
  isReporting = false;
  isBlocking = false;
  reportReason = 'spam';
  reportDetails = '';
  editTitle = '';
  editContent = '';
  editThreadCategory = 'other';


  message =
    '';


  errorMessage =
    '';


  stars = [
    1,
    2,
    3,
    4,
    5
  ];


  constructor(
    private route:
      ActivatedRoute,

    private router:
      Router,

    private communityService:
      CommunityService
  ) {}


  ngOnInit():
    void {

    const id =
      Number(
        this.route.snapshot
          .paramMap
          .get(
            'id'
          )
      );


    if (
      !id
    ) {

      this.router.navigate([
        '/main/community'
      ]);

      return;
    }


    this.loadPost(
      id
    );

    this.loadComments(
      id
    );
  }


  loadPost(
    id:
      number
  ): void {

    this.isLoading =
      true;

    this.errorMessage =
      '';


    this.communityService
      .getPost(
        id
      )
      .subscribe({

        next:
          post => {

            this.post =
              post;

            this.selectedRating =
              post.my_rating;

            this.ratingComment =
              post.my_rating_comment || '';

            this.isEditingRating =
              false;

            this.ratingJustSubmitted =
              false;

            this.isLoading =
              false;
          },


        error:
          error => {

            console.error(
              'Community-Beitrag konnte nicht geladen werden:',
              error
            );

            this.isLoading =
              false;

            this.errorMessage =
              'Der Beitrag konnte nicht geladen werden.';
          }

      });
  }


  loadComments(
    id:
      number
  ): void {

    this.communityService
      .getComments(
        id
      )
      .subscribe({

        next:
          comments => {

            this.comments =
              comments;
          },


        error:
          error => {

            console.error(
              'Kommentare konnten nicht geladen werden:',
              error
            );
          }

      });
  }


  goBack():
    void {

    this.router.navigate([
      '/main/community'
    ]);
  }


  toggleLike():
    void {

    if (
      !this.post
      || this.post.post_type === 'recipe'
    ) {

      return;
    }


    this.communityService
      .toggleLike(
        this.post.id
      )
      .subscribe({

        next:
          response => {

            if (
              !this.post
            ) {

              return;
            }


            this.post.liked_by_me =
              response.liked;

            this.post.like_count =
              response.like_count;
          },


        error:
          error => {

            console.error(
              'Like konnte nicht gespeichert werden:',
              error
            );
          }

      });
  }


  selectRating(value: number): void {
    this.selectedRating = value;
    this.ratingError = '';
    this.ratingSuccess = '';
  }


  get ratingHasChanges(): boolean {
    if (!this.post || this.selectedRating === null) {
      return false;
    }
    return (
      this.selectedRating !== this.post.my_rating
      || this.ratingComment.trim() !== (this.post.my_rating_comment || '')
    );
  }


  get selectedRatingLabel(): string {
    return this.selectedRating === null
      ? 'Noch keine Auswahl'
      : this.ratingOptionLabel(this.selectedRating);
  }


  ratingOptionLabel(value: number): string {
    const labels = [
      '',
      'Nicht meins',
      'Eher nicht',
      'Gut',
      'Sehr gut',
      'Großartig',
    ];
    return labels[value];
  }


  editRating(): void {
    if (!this.post || this.post.my_rating === null) {
      return;
    }
    this.selectedRating = this.post.my_rating;
    this.ratingComment = this.post.my_rating_comment || '';
    this.ratingError = '';
    this.ratingSuccess = '';
    this.ratingJustSubmitted = false;
    this.isEditingRating = true;
  }


  cancelRatingEdit(): void {
    if (!this.post || this.post.my_rating === null) {
      return;
    }
    this.selectedRating = this.post.my_rating;
    this.ratingComment = this.post.my_rating_comment || '';
    this.ratingError = '';
    this.isEditingRating = false;
  }


  submitRating(): void {
    if (
      !this.post
      || this.post.post_type !== 'recipe'
      || this.selectedRating === null
      || this.isRating
    ) {
      return;
    }

    this.isRating = true;
    this.ratingError = '';
    this.ratingSuccess = '';

    this.communityService
      .ratePost(
        this.post.id,
        this.selectedRating,
        this.ratingComment.trim()
      )
      .subscribe({
        next: response => {
          this.isRating = false;
          if (!this.post) {
            return;
          }

          this.post.my_rating = response.rating;
          this.post.rating_average = response.rating_average;
          this.post.rating_count = response.rating_count;
          this.post.my_rating_comment = response.rating_comment;

          const reviews = this.post.rating_reviews || [];
          this.post.rating_reviews = response.review.comment
            ? [
                response.review,
                ...reviews.filter(review => review.id !== response.review.id),
              ]
            : reviews.filter(review => review.id !== response.review.id);

          this.selectedRating = response.rating;
          this.ratingComment = response.rating_comment;
          this.ratingSuccess = 'Danke! Deine Bewertung wurde abgeschickt.';
          this.ratingJustSubmitted = true;
          this.isEditingRating = false;
        },
        error: error => {
          console.error('Bewertung konnte nicht gespeichert werden:', error);
          this.isRating = false;
          this.ratingError =
            'Deine Bewertung konnte nicht gespeichert werden. Bitte versuche es erneut.';
        }
      });
  }


  submitComment():
    void {

    if (
      !this.post
    ) {

      return;
    }


    const content =
      this.commentText
        .trim();


    if (
      !content
    ) {

      return;
    }


    this.isSubmittingComment =
      true;


    this.communityService
      .createComment(
        this.post.id,
        content
      )
      .subscribe({

        next:
          comment => {

            this.comments.push(
              comment
            );

            this.commentText =
              '';

            this.isSubmittingComment =
              false;


            if (
              this.post
            ) {

              this.post.comment_count =
                this.comments.length;
            }
          },


        error:
          error => {

            console.error(
              'Kommentar konnte nicht erstellt werden:',
              error
            );

            this.isSubmittingComment =
              false;
          }

      });
  }


  copyToMyAccount():
    void {

    if (
      !this.post
      ||
      this.post.post_type ===
        'thread'
    ) {

      return;
    }


    this.isCopying =
      true;

    this.message =
      '';


    this.communityService
      .copyPost(
        this.post.id
      )
      .subscribe({

        next:
          response => {

            this.isCopying =
              false;

            this.message =
              response.detail;
          },


        error:
          error => {

            console.error(
              'Übernahme fehlgeschlagen:',
              error
            );

            this.isCopying =
              false;

            this.message =
              'Der Inhalt konnte nicht übernommen werden.';
          }

      });
  }

  editPost(): void {
    if (!this.post || !this.post.is_author) return;
    if (this.post.post_type === 'recipe' && this.post.recipe) {
      void this.router.navigate(
        ['/main/recipe-list', this.post.recipe.id, 'edit'],
        { queryParams: { communityPost: this.post.id } }
      );
      return;
    }

    if (this.post.post_type === 'list' && this.post.saved_list) {
      void this.router.navigate(
        ['/main/saved-list', this.post.saved_list.id, 'edit'],
        { queryParams: { communityPost: this.post.id } }
      );
      return;
    }
    this.editTitle = this.post.title;
    this.editContent = this.post.content;
    this.editThreadCategory = this.post.thread_category || 'other';
    this.isEditing = true;
  }

  cancelEdit(): void {
    if (!this.isSavingPost) this.isEditing = false;
  }

  savePost(): void {
    if (!this.post || !this.editTitle.trim() || !this.editContent.trim()) return;
    this.isSavingPost = true;
    this.communityService.updatePost(this.post.id, {
      title: this.editTitle.trim(),
      content: this.editContent.trim(),
      thread_category: this.editThreadCategory
    }).subscribe({
      next: post => {
        this.post = post;
        this.isSavingPost = false;
        this.isEditing = false;
        this.message = 'Der Beitrag wurde aktualisiert.';
      },
      error: error => {
        console.error('Beitrag konnte nicht aktualisiert werden:', error);
        this.isSavingPost = false;
        this.errorMessage = 'Der Beitrag konnte nicht aktualisiert werden.';
      }
    });
  }

  deletePost(): void {
    if (!this.post || !this.post.is_author || this.isDeletingPost) return;
    if (!confirm(`Möchtest du den Community-Beitrag „${this.post.display_title}“ wirklich löschen?`)) return;
    this.isDeletingPost = true;
    this.communityService.deletePost(this.post.id).subscribe({
      next: () => void this.router.navigate(['/main/community']),
      error: error => {
        console.error('Beitrag konnte nicht gelöscht werden:', error);
        this.isDeletingPost = false;
        this.errorMessage = 'Der Beitrag konnte nicht gelöscht werden.';
      }
    });
  }

  openReportDialog(): void {
    if (!this.post || this.post.is_author) return;
    this.reportReason = 'spam';
    this.reportDetails = '';
    this.isReportDialogOpen = true;
    this.errorMessage = '';
  }

  closeReportDialog(): void {
    if (this.isReporting) return;
    this.isReportDialogOpen = false;
  }

  submitReport(): void {
    if (!this.post || this.post.is_author || this.isReporting) return;
    if (this.reportReason === 'other' && !this.reportDetails.trim()) return;

    this.isReporting = true;
    this.communityService.reportPost(
      this.post.id,
      this.reportReason,
      this.reportDetails.trim()
    ).subscribe({
      next: response => {
        this.isReporting = false;
        this.isReportDialogOpen = false;
        this.message = response.detail;
      },
      error: error => {
        console.error('Beitrag konnte nicht gemeldet werden:', error);
        this.isReporting = false;
        this.errorMessage = 'Die Meldung konnte nicht gesendet werden.';
      }
    });
  }

  blockAuthor(): void {
    if (!this.post || this.post.is_author || this.isBlocking) return;
    const author = this.post.author;
    if (!confirm(
      `${author.name} blockieren? Beiträge, Kommentare und Bewertungen dieser Person werden dir danach nicht mehr angezeigt.`
    )) return;

    this.isBlocking = true;
    this.communityService.blockUser(author.id).subscribe({
      next: () => void this.router.navigate(['/main/community'], {
        state: { message: `${author.name} wurde blockiert.` }
      }),
      error: error => {
        console.error('Nutzer konnte nicht blockiert werden:', error);
        this.isBlocking = false;
        this.errorMessage = 'Der Nutzer konnte nicht blockiert werden.';
      }
    });
  }

}
