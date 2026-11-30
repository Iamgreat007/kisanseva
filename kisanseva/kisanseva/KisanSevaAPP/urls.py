from django.urls import path
from . import views
from . import api_views

urlpatterns = [
    path('', views.home, name='home'),
    path('fertilizer/', views.fertilizer_home, name='fertilizer_home'),
    path('language-select/', views.language_select, name='language_select'),
    path('set-language/', views.set_app_language, name='set_app_language'),
    path('api/i18n/translations/', views.api_i18n_translations, name='api_i18n_translations'),

    # Urea Bag Global Token System
    path('newureabag/', views.newureabag, name='newureabag'),
    path('newureabag', views.newureabag),
    path('api/urea-bag/status/', views.urea_bag_status_api, name='urea_bag_status_api'),

    # Fasal Setu (Farmer)
    path('farmer/login/', views.farmer_login, name='farmer_login'),
    path('farmer/otp/', views.farmer_otp, name='farmer_otp'),
    path('farmer/session-conflict/', views.farmer_session_conflict, name='farmer_session_conflict'),
    path('farmer/dashboard/', views.farmer_dashboard, name='farmer_dashboard'),
    path('farmer/book-slot/', views.farmer_book_slot, name='farmer_book_slot'),
    path('farmer/success/<str:ref_id>/', views.farmer_success, name='farmer_success'),
    path('farmer/confirm/<str:ref_id>/', views.farmer_confirm_booking, name='farmer_confirm_booking'),
    path('farmer/bookings/', views.farmer_bookings, name='farmer_bookings'),
    path('farmer/booking/<str:ref_id>/scan-bags/', views.farmer_scan_bags, name='farmer_scan_bags'),
    path('farmer/api/booking-status/<str:ref_id>/', views.farmer_api_booking_status, name='farmer_api_booking_status'),
    path('farmer/api/scan-bag/', views.farmer_api_scan_bag, name='farmer_api_scan_bag'),
    path('farmer/cancel/<int:booking_id>/', views.farmer_cancel_booking, name='farmer_cancel_booking'),
    path('farmer/late-notice/<int:booking_id>/', views.farmer_file_late_notice, name='farmer_file_late_notice'),
    path('farmer/logout/', views.farmer_logout, name='farmer_logout'),
    
    # Distribution Seva (Agent)
    path('agent/login/', views.agent_login, name='agent_login'),
    path('agent/otp/', views.agent_otp, name='agent_otp'),
    path('agent/session-conflict/', views.agent_session_conflict, name='agent_session_conflict'),
    path('agent/dashboard/', views.agent_dashboard, name='agent_dashboard'),
    path('agent/create-slot/', views.agent_create_slot, name='agent_create_slot'),
    path('agent/accept-allocation/', views.agent_accept_allocation, name='agent_accept_allocation'),
    path('agent/api/scan-bag/', views.agent_api_scan_bag, name='agent_api_scan_bag'),
    path('agent/verify/', views.agent_verify, name='agent_verify'),
    path('agent/late-notice/<int:booking_id>/', views.agent_handle_late_notice, name='agent_handle_late_notice'),
    path('agent/logout/', views.agent_logout, name='agent_logout'),
    
    # Admin Seva (ERP Portal)
    path('erp/login/', views.erp_login, name='erp_login'),
    path('erp/dashboard/', views.erp_dashboard, name='erp_dashboard'),
    path('erp/blacklist/', views.erp_blacklist, name='erp_blacklist'),
    path('erp/blacklist/clear/<int:device_id>/', views.erp_blacklist_clear, name='erp_blacklist_clear'),
    path('erp/api/dashboard_stats/', views.erp_api_dashboard_stats, name='erp_api_dashboard_stats'),
    path('erp/allocate/', views.erp_allocate, name='erp_allocate'),
    path('erp/center/<int:center_id>/', views.erp_center_detail, name='erp_center_detail'),
    path('erp/center/<int:center_id>/slots/<str:tab>/', views.erp_slots_data, name='erp_slots_data'),
    path('erp/api/center_stats/<int:center_id>/', views.erp_api_center_stats, name='erp_api_center_stats'),
    path('erp/farmers/', views.erp_farmers_list, name='erp_farmers_list'),
    path('erp/farmer/<str:farmer_id>/', views.erp_farmer_detail, name='erp_farmer_detail'),
    path('erp/logout/', views.erp_logout, name='erp_logout'),
    
    # Distribution Seva API
    path('agent/api/dashboard_stats/', views.agent_api_dashboard_stats, name='agent_api_dashboard_stats'),
    
    # Global API
    path('api/stock-sync/', views.api_stock_sync, name='api_stock_sync'),

    # Unified Strictly-Authenticated & AES-256-GCM Encrypted REST API (v1)
    path('api/v1/auth/farmer/login/', api_views.V1FarmerLoginAPIView.as_view(), name='api_v1_farmer_login'),
    path('api/v1/auth/farmer/verify-otp/', api_views.V1FarmerVerifyOTPAPIView.as_view(), name='api_v1_farmer_verify_otp'),
    path('api/v1/auth/agent/login/', api_views.V1AgentLoginAPIView.as_view(), name='api_v1_agent_login'),
    path('api/v1/auth/agent/verify-otp/', api_views.V1AgentVerifyOTPAPIView.as_view(), name='api_v1_agent_verify_otp'),
    path('api/v1/auth/admin/login/', api_views.V1AdminLoginAPIView.as_view(), name='api_v1_admin_login'),

    path('api/v1/centers/', api_views.V1CentersListAPIView.as_view(), name='api_v1_centers_list'),
    path('api/v1/centers/<int:center_id>/', api_views.V1CenterDetailAPIView.as_view(), name='api_v1_center_detail'),
    path('api/v1/centers/<int:center_id>/slots/', api_views.V1CenterSlotsAPIView.as_view(), name='api_v1_center_slots'),

    path('api/v1/fertilizer/dashboard/', api_views.V1FarmerDashboardAPIView.as_view(), name='api_v1_farmer_dashboard'),
    path('api/v1/fertilizer/bookings/hold/', api_views.V1FarmerHoldBookingAPIView.as_view(), name='api_v1_booking_hold'),
    path('api/v1/fertilizer/bookings/confirm/', api_views.V1FarmerConfirmBookingAPIView.as_view(), name='api_v1_booking_confirm'),
    path('api/v1/fertilizer/bookings/<str:ref_id>/cancel/', api_views.V1FarmerCancelBookingAPIView.as_view(), name='api_v1_booking_cancel'),
    path('api/v1/fertilizer/bookings/<str:ref_id>/late-notice/', api_views.V1FarmerLateNoticeAPIView.as_view(), name='api_v1_booking_late_notice'),
    path('api/v1/fertilizer/orders/', api_views.V1FarmerOrdersListAPIView.as_view(), name='api_v1_orders_list'),
    path('api/v1/fertilizer/orders/<str:ref_id>/', api_views.V1FarmerOrderDetailAPIView.as_view(), name='api_v1_order_detail'),
    path('api/v1/fertilizer/bags/scan/', api_views.V1FarmerScanBagAPIView.as_view(), name='api_v1_farmer_scan_bag'),

    path('api/v1/agent/center/', api_views.V1AgentCenterAPIView.as_view(), name='api_v1_agent_center'),
    path('api/v1/agent/slots/', api_views.V1AgentCreateSlotAPIView.as_view(), name='api_v1_agent_create_slot'),
    path('api/v1/agent/verify-booking/', api_views.V1AgentVerifyBookingAPIView.as_view(), name='api_v1_agent_verify_booking'),
    path('api/v1/agent/accept-bag/', api_views.V1AgentAcceptBagAPIView.as_view(), name='api_v1_agent_accept_bag'),
    path('api/v1/agent/late-notices/<int:booking_id>/', api_views.V1AgentHandleLateNoticeAPIView.as_view(), name='api_v1_agent_late_notice'),

    path('api/v1/admin/overview/', api_views.V1AdminOverviewAPIView.as_view(), name='api_v1_admin_overview'),
    path('api/v1/admin/allocate-stock/', api_views.V1AdminAllocateStockAPIView.as_view(), name='api_v1_admin_allocate_stock'),
    path('api/v1/admin/blacklist/', api_views.V1AdminBlacklistAPIView.as_view(), name='api_v1_admin_blacklist'),
    path('api/v1/admin/blacklist/<int:device_id>/clear/', api_views.V1AdminBlacklistClearAPIView.as_view(), name='api_v1_admin_blacklist_clear'),
    path('api/v1/admin/farmers/', api_views.V1AdminFarmersAPIView.as_view(), name='api_v1_admin_farmers'),
    path('api/v1/ureabag/mint/', api_views.V1UreaBagMintAPIView.as_view(), name='api_v1_ureabag_mint'),
    path('api/v1/ureabag/<str:bag_key>/', api_views.V1UreaBagDetailAPIView.as_view(), name='api_v1_ureabag_detail'),
]
