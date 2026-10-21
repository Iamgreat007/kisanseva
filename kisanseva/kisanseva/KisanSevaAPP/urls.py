from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('language-select/', views.language_select, name='language_select'),
    # Fasal Setu (Farmer)
    path('farmer/login/', views.farmer_login, name='farmer_login'),
    path('farmer/otp/', views.farmer_otp, name='farmer_otp'),
    path('farmer/session-conflict/', views.farmer_session_conflict, name='farmer_session_conflict'),
    path('farmer/dashboard/', views.farmer_dashboard, name='farmer_dashboard'),
    path('farmer/book-slot/', views.farmer_book_slot, name='farmer_book_slot'),
    path('farmer/success/<str:ref_id>/', views.farmer_success, name='farmer_success'),
    path('farmer/confirm/<str:ref_id>/', views.farmer_confirm_booking, name='farmer_confirm_booking'),
    path('farmer/bookings/', views.farmer_bookings, name='farmer_bookings'),
    path('farmer/cancel/<int:booking_id>/', views.farmer_cancel_booking, name='farmer_cancel_booking'),
    path('farmer/late-notice/<int:booking_id>/', views.farmer_file_late_notice, name='farmer_file_late_notice'),
    path('farmer/logout/', views.farmer_logout, name='farmer_logout'),
    
    # Distribution Seva (Agent)
    path('agent/login/', views.agent_login, name='agent_login'),
    path('agent/otp/', views.agent_otp, name='agent_otp'),
    path('agent/session-conflict/', views.agent_session_conflict, name='agent_session_conflict'),
    path('agent/dashboard/', views.agent_dashboard, name='agent_dashboard'),
    path('agent/create-slot/', views.agent_create_slot, name='agent_create_slot'),
    path('agent/verify/', views.agent_verify, name='agent_verify'),
    path('agent/late-notice/<int:booking_id>/', views.agent_handle_late_notice, name='agent_handle_late_notice'),
    path('agent/logout/', views.agent_logout, name='agent_logout'),
    
    # Admin Seva (ERP Portal)
    path('erp/dashboard/', views.erp_dashboard, name='erp_dashboard'),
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
]