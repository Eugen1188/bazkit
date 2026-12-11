from django.urls import path

from .views import (
    CommunityBlockedUsersAPIView,
    CommunityBlockAPIView,
    CommunityCommentDetailAPIView,
    CommunityCommentsAPIView,
    CommunityCopyPostAPIView,
    CommunityLikeAPIView,
    CommunityPostDetailAPIView,
    CommunityPostListCreateAPIView,
    CommunityRatingAPIView,
    CommunityReportAPIView,
    CommunityShareOptionsAPIView,
    CommunityUserProfileAPIView,
)


urlpatterns = [

    path(
        "blocks/",
        CommunityBlockedUsersAPIView.as_view(),
        name="community-blocked-users"
    ),

    path(
        "users/<int:user_id>/profile/",
        CommunityUserProfileAPIView.as_view(),
        name="community-user-profile"
    ),

    path(
        "users/<int:user_id>/block/",
        CommunityBlockAPIView.as_view(),
        name="community-block-user"
    ),

    path(
        "posts/",
        CommunityPostListCreateAPIView.as_view(),
        name="community-posts"
    ),

    path(
        "posts/<int:pk>/",
        CommunityPostDetailAPIView.as_view(),
        name="community-post-detail"
    ),

    path(
        "posts/<int:post_id>/comments/",
        CommunityCommentsAPIView.as_view(),
        name="community-comments"
    ),

    path(
        "comments/<int:comment_id>/",
        CommunityCommentDetailAPIView.as_view(),
        name="community-comment-detail"
    ),

    path(
        "posts/<int:post_id>/like/",
        CommunityLikeAPIView.as_view(),
        name="community-like"
    ),

    path(
        "posts/<int:post_id>/rating/",
        CommunityRatingAPIView.as_view(),
        name="community-rating"
    ),

    path(
        "posts/<int:post_id>/report/",
        CommunityReportAPIView.as_view(),
        name="community-report"
    ),

    path(
        "posts/<int:post_id>/copy/",
        CommunityCopyPostAPIView.as_view(),
        name="community-copy"
    ),

    path(
        "share-options/",
        CommunityShareOptionsAPIView.as_view(),
        name="community-share-options"
    ),

]
