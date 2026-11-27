from django.urls import path
from procurement.security import SecurityHandshakeView, MSPAuthLogoutView
from procurement.views import (
    # Farmer
    FarmerLoginView, FarmerVerifyOTPView, FarmerDashboardView, FarmerCropsView,
    FarmerCentersView, FarmerSlotsView, FarmerHoldBookingView, FarmerConfirmBookingView,
    FarmerCancelBookingView, FarmerBookingsListView, FarmerFarmDetailsView,
    FarmerAddRepresentativeView, FarmerVerifyRepresentativeOTPView,
    FarmerPaymentsListView, PaymentDBTWebhookView,
    # Agent
    AgentDirectoryView, AgentLoginView, AgentDashboardView, AgentCreateSlotView,
    AgentScanTokenView, AgentEvaluateProduceView, AgentCompleteProcurementView,
    AgentDelayBroadcastView,
    # Admin
    AdminLoginView, AdminDashboardView, AdminFarmerSearchView, AdminCentersListView,
    AdminSlotsListView, AdminAuditLogView, AdminManualReviewQueueView,
    AdminReportsView, MSPCenterDetailsView, AdminBlacklistView, AdminBlacklistClearView
)

urlpatterns = [
    # Security Handshake & Session Lifecycle
    path('security/handshake/', SecurityHandshakeView.as_view(), name='security-handshake'),
    path('auth/logout/', MSPAuthLogoutView.as_view(), name='msp-auth-logout'),
    path('centers/', MSPCenterDetailsView.as_view(), name='msp-centers-details'),

    # Farmer Surface
    path('farmer/auth/login/', FarmerLoginView.as_view(), name='farmer-login'),
    path('farmer/login/', FarmerLoginView.as_view(), name='farmer-login-alias'),
    path('farmer/auth/verify-otp/', FarmerVerifyOTPView.as_view(), name='farmer-verify-otp'),
    path('farmer/otp/verify/', FarmerVerifyOTPView.as_view(), name='farmer-otp-verify-alias'),
    path('farmer/dashboard/', FarmerDashboardView.as_view(), name='farmer-dashboard'),
    path('farmer/crops/', FarmerCropsView.as_view(), name='farmer-crops'),
    path('farmer/centers/', FarmerCentersView.as_view(), name='farmer-centers'),
    path('farmer/slots/', FarmerSlotsView.as_view(), name='farmer-slots'),
    path('farmer/bookings/hold/', FarmerHoldBookingView.as_view(), name='farmer-booking-hold'),
    path('farmer/bookings/confirm/', FarmerConfirmBookingView.as_view(), name='farmer-booking-confirm'),
    path('farmer/bookings/cancel/', FarmerCancelBookingView.as_view(), name='farmer-booking-cancel'),
    path('farmer/bookings/', FarmerBookingsListView.as_view(), name='farmer-bookings-list'),
    path('farmer/farm-details/', FarmerFarmDetailsView.as_view(), name='farmer-farm-details'),
    path('farmer/payments/', FarmerPaymentsListView.as_view(), name='farmer-payments'),
    path('farmer/representatives/add/', FarmerAddRepresentativeView.as_view(), name='farmer-add-representative'),
    path('farmer/representative/add/', FarmerAddRepresentativeView.as_view(), name='farmer-add-representative-alias'),
    path('farmer/representatives/verify/', FarmerVerifyRepresentativeOTPView.as_view(), name='farmer-verify-representative'),
    path('farmer/representatives/verify-otp/', FarmerVerifyRepresentativeOTPView.as_view(), name='farmer-verify-representative-otp'),
    path('farmer/representative/verify/', FarmerVerifyRepresentativeOTPView.as_view(), name='farmer-verify-representative-alias'),
    path('payment/webhook/', PaymentDBTWebhookView.as_view(), name='payment-webhook'),
    path('farmer/payment/<int:pk>/advance/', PaymentDBTWebhookView.as_view(), name='farmer-payment-advance'),

    # Agent / Center Surface
    path('agent/directory/', AgentDirectoryView.as_view(), name='agent-directory'),
    path('agent/auth/login/', AgentLoginView.as_view(), name='agent-login'),
    path('agent/login/', AgentLoginView.as_view(), name='agent-login-alias'),
    path('agent/dashboard/', AgentDashboardView.as_view(), name='agent-dashboard'),
    path('agent/slots/create/', AgentCreateSlotView.as_view(), name='agent-create-slot'),
    path('agent/slots/', AdminSlotsListView.as_view(), name='agent-slots-list'),
    path('agent/verify/', AgentScanTokenView.as_view(), name='agent-verify'),
    path('agent/verify/scan/', AgentScanTokenView.as_view(), name='agent-scan-token'),
    path('agent/verify/evaluate/', AgentEvaluateProduceView.as_view(), name='agent-evaluate-produce'),
    path('agent/procurement/complete/', AgentCompleteProcurementView.as_view(), name='agent-complete-procurement'),
    path('agent/delay/broadcast/', AgentDelayBroadcastView.as_view(), name='agent-delay-broadcast'),
    path('agent/delay/', AgentDelayBroadcastView.as_view(), name='agent-delay-alias'),

    # Master Admin Surface
    path('admin/auth/login/', AdminLoginView.as_view(), name='admin-login'),
    path('admin/dashboard/', AdminDashboardView.as_view(), name='admin-dashboard'),
    path('admin/farmers/search/', AdminFarmerSearchView.as_view(), name='admin-farmer-search'),
    path('admin/farmers/<str:farmer_id>/', AdminFarmerSearchView.as_view(), name='admin-farmer-detail'),
    path('admin/centers/', AdminCentersListView.as_view(), name='admin-centers'),
    path('admin/slots/', AdminSlotsListView.as_view(), name='admin-slots'),
    path('admin/manual-review/', AdminManualReviewQueueView.as_view(), name='admin-manual-review'),
    path('admin/manual-review/<int:pk>/resolve/', AdminManualReviewQueueView.as_view(), name='admin-resolve-review'),
    path('admin/audit-log/', AdminAuditLogView.as_view(), name='admin-audit-log'),
    path('admin/reports/', AdminReportsView.as_view(), name='admin-reports'),
    path('admin/blacklist/', AdminBlacklistView.as_view(), name='admin-blacklist'),
    path('admin/blacklist/<int:pk>/clear/', AdminBlacklistClearView.as_view(), name='admin-blacklist-clear'),
]
