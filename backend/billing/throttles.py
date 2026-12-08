from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class CancellationThrottle(AnonRateThrottle):
    scope = "billing_cancellation"
    rate = "5/hour"


class BillingSyncThrottle(UserRateThrottle):
    scope = "billing_sync"
    rate = "20/hour"
