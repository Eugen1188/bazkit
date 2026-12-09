from django.urls import path

from .views import (
    BillingManageUrlView,
    BillingStatusView,
    BillingSyncView,
    CancellationView,
    PromoRedeemView,
    RevenueCatWebhookView,
    WithdrawalView,
)

urlpatterns = [
    path("status/", BillingStatusView.as_view(), name="billing-status"),
    path("sync/", BillingSyncView.as_view(), name="billing-sync"),
    path("redeem/", PromoRedeemView.as_view(), name="billing-redeem"),
    path("manage-url/", BillingManageUrlView.as_view(), name="billing-manage-url"),
    path("cancellations/", CancellationView.as_view(), name="billing-cancellation"),
    path("withdrawals/", WithdrawalView.as_view(), name="billing-withdrawal"),
    path("revenuecat/webhook/", RevenueCatWebhookView.as_view(), name="billing-revenuecat-webhook"),
]
