from django.urls import path

from . import views


urlpatterns = [
    path("stats/", views.StaffStatsAPIView.as_view(), name="staff-stats"),
    path("users/", views.StaffUserListAPIView.as_view(), name="staff-users"),
    path("users/<int:user_id>/active/", views.StaffUserActiveAPIView.as_view(), name="staff-user-active"),
    path("users/<int:user_id>/community/", views.StaffUserCommunityAPIView.as_view(), name="staff-user-community"),
    path("community/posts/", views.StaffPostListAPIView.as_view(), name="staff-posts"),
    path("community/posts/<int:post_id>/", views.StaffPostDetailAPIView.as_view(), name="staff-post-detail"),
    path("community/comments/", views.StaffCommentListAPIView.as_view(), name="staff-comments"),
    path("community/comments/<int:comment_id>/", views.StaffCommentDetailAPIView.as_view(), name="staff-comment-detail"),
    path("community/reports/", views.StaffReportListAPIView.as_view(), name="staff-reports"),
    path("community/reports/<int:report_id>/", views.StaffReportDetailAPIView.as_view(), name="staff-report-detail"),
]
