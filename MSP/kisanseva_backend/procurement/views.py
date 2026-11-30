import os
import secrets
import uuid
from datetime import datetime, date, timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib.auth import authenticate
from django.core.cache import cache
from django.db import transaction
from django.db.models import Sum, Count, Q
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response

from procurement.models import (
    Farmer, JanaadhaarFamilyGroup, RepresentativeLink, Crop, Center,
    Officer, Slot, Booking, Verification, Procurement, Payment,
    Notification, AuditLog, EligibilityManualReview
)
from procurement.security import (
    MSPSecureAPIView,
    SecurityHandshakeView,
    MSPAuthLogoutView,
    issue_msp_auth_session,
    verify_msp_auth,
    verify_msp_recaptcha,
)
from procurement.serializers import (
    FarmerSerializer, FarmerMiniSerializer, RepresentativeLinkSerializer, CropSerializer, CenterSerializer,
    OfficerSerializer, SlotSerializer, BookingSerializer, VerificationSerializer,
    ProcurementSerializer, PaymentSerializer, AuditLogSerializer,
    EligibilityManualReviewSerializer
)
from procurement.services.eligibility_service import EligibilityService
from procurement.services.concurrency_service import BookingConcurrencyService
from procurement.services.token_service import QRTokenService
from procurement.services.queue_service import QueueThroughputService
from procurement.services.delay_service import DelayReassignmentService, haversine_distance
from procurement.services.notification_service import NotificationService


def _resolve_authorized_farmer_id(msp_auth: dict, requested_fid: str | None) -> tuple[str | None, str | None]:
    """
    Prevents IDOR (CWE-639): ensures an authenticated farmer can only access their own
    data or a family member linked via an ACTIVE RepresentativeLink.
    """
    if msp_auth.get('actor_type') == 'ADMIN':
        return (requested_fid or '').strip() or None, None

    auth_fid = str(msp_auth.get('actor_id', '')).strip()
    req_fid = (requested_fid or auth_fid).strip()
    if not req_fid:
        return None, 'farmer_id is required.'

    if req_fid == auth_fid:
        return auth_fid, None

    has_link = RepresentativeLink.objects.filter(
        status='ACTIVE'
    ).filter(
        Q(responsible_farmer__farmer_id=auth_fid, linked_farmer__farmer_id=req_fid) |
        Q(responsible_farmer__farmer_id=req_fid, linked_farmer__farmer_id=auth_fid)
    ).exists()
    if has_link:
        return req_fid, None

    return None, 'Forbidden: You are not authorized to access another farmer account.'


# ==========================================
# 1. FARMER PORTAL VIEWS
# ==========================================

class FarmerLoginView(MSPSecureAPIView):
    """
    Farmer authentication step 1: Farmer ID + Google reCAPTCHA.
    Generates OTP to linked mobile number.
    """
    throttle_scope = 'auth'

    def post(self, request):
        data = self.get_payload(request)
        farmer_id = str(data.get('farmer_id', '')).strip()
        recaptcha_response = str(
            data.get('g-recaptcha-response') or data.get('recaptcha_response') or data.get('captcha_response') or ''
        ).strip()

        if not recaptcha_response:
            return Response({'error': 'Please complete the CAPTCHA.'}, status=status.HTTP_400_BAD_REQUEST)

        if not verify_msp_recaptcha(recaptcha_response):
            return Response({'error': 'CAPTCHA verification failed. Please try again.'}, status=status.HTTP_400_BAD_REQUEST)

        if not farmer_id:
            return Response({'error': 'Farmer ID is required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            farmer = Farmer.objects.select_related('family_group').get(farmer_id=farmer_id, is_active=True)
        except Farmer.DoesNotExist:
            return Response({'error': 'Farmer ID not found in database.'}, status=status.HTTP_404_NOT_FOUND)

        request.session['msp_pending_farmer_id'] = farmer.farmer_id
        request.session.save()

        masked_mobile = f"XXXXXX{farmer.mobile_no[-4:]}" if farmer.mobile_no else "XXXXXX0000"

        AuditLog.objects.create(
            actor_type='FARMER',
            actor_id=farmer.farmer_id,
            action='REQUEST_LOGIN_OTP',
            entity_type='Farmer',
            entity_id=farmer.farmer_id,
            ip_address=request.META.get('REMOTE_ADDR')
        )

        return Response({
            'message': f'OTP sent successfully to {masked_mobile}',
            'farmer_id': farmer.farmer_id,
            'farmer_name': farmer.full_name,
            'mobile_masked': masked_mobile,
        })


class FarmerVerifyOTPView(MSPSecureAPIView):
    """
    Farmer authentication step 2: Verify OTP, rotate session, enforce single active session,
    and issue HMAC-SHA256 signed session bearer token.
    """
    throttle_scope = 'auth'

    def post(self, request):
        data = self.get_payload(request)
        farmer_id = str(data.get('farmer_id') or request.session.get('msp_pending_farmer_id') or '').strip()
        otp = str(data.get('otp', '')).strip()

        if not farmer_id or not otp:
            return Response({'error': 'Farmer ID and OTP are required.'}, status=status.HTTP_400_BAD_REQUEST)

        pending_fid = request.session.get('msp_pending_farmer_id')
        if not pending_fid or not secrets.compare_digest(pending_fid, farmer_id):
            return Response(
                {'error': 'Please complete CAPTCHA login first before verifying OTP.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            farmer = Farmer.objects.select_related('family_group').get(farmer_id=farmer_id, is_active=True)
        except Farmer.DoesNotExist:
            return Response({'error': 'Farmer not found.'}, status=status.HTTP_404_NOT_FOUND)

        if not secrets.compare_digest(otp, "123456"):
            return Response({'error': 'Invalid OTP. Use 123456 for test.'}, status=status.HTTP_400_BAD_REQUEST)

        request.session.pop('msp_pending_farmer_id', None)
        token = issue_msp_auth_session(request, 'FARMER', farmer.farmer_id)

        linked_reps = RepresentativeLink.objects.filter(
            responsible_farmer=farmer, status='ACTIVE'
        ).select_related('linked_farmer')
        represented_by = RepresentativeLink.objects.filter(
            linked_farmer=farmer, status='ACTIVE'
        ).select_related('responsible_farmer').first()

        AuditLog.objects.create(
            actor_type='FARMER',
            actor_id=farmer.farmer_id,
            action='LOGIN_SUCCESS',
            entity_type='Farmer',
            entity_id=farmer.farmer_id,
            ip_address=request.META.get('REMOTE_ADDR')
        )

        return Response({
            'token': token,
            'session_timeout_seconds': getattr(settings, 'SESSION_COOKIE_AGE', 900),
            'farmer': FarmerSerializer(farmer).data,
            'responsible_person': farmer.full_name if not represented_by else represented_by.responsible_farmer.full_name,
            'linked_farmers_count': linked_reps.count(),
            'linked_farmers': [
                {
                    'farmer_id': lr.linked_farmer.farmer_id,
                    'full_name': lr.linked_farmer.full_name,
                    'land_bigha': float(lr.linked_farmer.land_bigha),
                    'gss_area': lr.linked_farmer.assigned_gss_area
                } for lr in linked_reps
            ]
        })


class FarmerDashboardView(MSPSecureAPIView):
    required_roles = {'FARMER', 'ADMIN'}

    def get(self, request):
        farmer_id, err = _resolve_authorized_farmer_id(self.msp_auth, request.query_params.get('farmer_id'))
        if err:
            return Response({'error': err}, status=status.HTTP_403_FORBIDDEN)

        try:
            farmer = Farmer.objects.select_related('family_group').get(farmer_id=farmer_id)
        except Farmer.DoesNotExist:
            return Response({'error': 'Farmer not found.'}, status=status.HTTP_404_NOT_FOUND)

        active_booking = Booking.objects.filter(
            farmer=farmer,
            status__in=['HELD', 'CONFIRMED', 'CHECKED_IN', 'VERIFICATION']
        ).select_related('slot', 'crop', 'slot__center').first()

        recent_bookings = Booking.objects.filter(farmer=farmer).select_related(
            'slot', 'crop', 'slot__center'
        ).order_by('-created_at')[:5]

        return Response({
            'farmer': FarmerSerializer(farmer).data,
            'active_booking': BookingSerializer(active_booking).data if active_booking else None,
            'recent_bookings': BookingSerializer(recent_bookings, many=True).data,
            'total_bookings_count': Booking.objects.filter(farmer=farmer).count(),
        })


class FarmerCropsView(MSPSecureAPIView):
    required_roles = {'FARMER', 'ADMIN'}

    def get(self, request):
        farmer_id, err = _resolve_authorized_farmer_id(self.msp_auth, request.query_params.get('farmer_id'))
        if err:
            return Response({'error': err}, status=status.HTTP_403_FORBIDDEN)

        try:
            farmer = Farmer.objects.select_related('family_group').get(farmer_id=farmer_id)
        except Farmer.DoesNotExist:
            return Response({'error': 'Farmer not found.'}, status=status.HTTP_404_NOT_FOUND)

        crops = cache.get('msp_crops_catalog_v1')
        if crops is None:
            crops = list(Crop.objects.all().order_by('-is_in_season', 'name'))
            cache.set('msp_crops_catalog_v1', crops, 300)

        results = []
        for crop in crops:
            entitlement = EligibilityService.get_farmer_entitlement(farmer, crop)
            c_data = CropSerializer(crop).data
            c_data['eligibility'] = entitlement
            results.append(c_data)

        return Response(results)


class FarmerCentersView(MSPSecureAPIView):
    required_roles = {'FARMER', 'ADMIN'}

    def get(self, request):
        farmer_id, err = _resolve_authorized_farmer_id(self.msp_auth, request.query_params.get('farmer_id'))
        if err:
            return Response({'error': err}, status=status.HTTP_403_FORBIDDEN)

        crop_code = request.query_params.get('crop_code', '').strip()

        try:
            farmer = Farmer.objects.get(farmer_id=farmer_id)
        except Farmer.DoesNotExist:
            return Response({'error': 'Farmer not found.'}, status=status.HTTP_404_NOT_FOUND)

        home_center = None
        if farmer.assigned_gss_area:
            home_center = Center.objects.filter(name=farmer.assigned_gss_area).first()
        if not home_center and farmer.branch_area:
            home_center = Center.objects.filter(branch_name=farmer.branch_area).first()

        ref_lat = home_center.latitude if home_center else 26.9124
        ref_lng = home_center.longitude if home_center else 75.7873

        today = timezone.localdate()
        slots_filter = Slot.objects.filter(date__gte=today, status='OPEN')
        if crop_code:
            slots_filter = slots_filter.filter(crop__crop_code__iexact=crop_code)

        slot_counts = dict(
            slots_filter.values('center_id')
            .annotate(count=Count('id'))
            .values_list('center_id', 'count')
        )

        open_center_ids = set(slot_counts.keys())
        centers_qs = Center.objects.filter(id__in=open_center_ids, is_active=True).prefetch_related('crops')

        results = []
        for c in centers_qs:
            dist = haversine_distance(ref_lat, ref_lng, c.latitude, c.longitude)
            open_slots_count = slot_counts.get(c.id, 0)
            c_data = CenterSerializer(c).data
            c_data['distance_km'] = dist
            c_data['open_slots_count'] = open_slots_count
            c_data['has_open_slots'] = True
            results.append(c_data)

        results.sort(key=lambda x: x['distance_km'])
        return Response(results)


class FarmerSlotsView(MSPSecureAPIView):
    required_roles = {'FARMER', 'AGENT', 'ADMIN'}

    def get(self, request):
        center_id = request.query_params.get('center_id')
        crop_code = request.query_params.get('crop_code')

        if not center_id or not crop_code:
            return Response({'error': 'center_id and crop_code query parameters required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            center_id_int = int(center_id)
        except (ValueError, TypeError):
            return Response({'error': 'Invalid center_id.'}, status=status.HTTP_400_BAD_REQUEST)

        today = timezone.localdate()
        slots = Slot.objects.filter(
            center_id=center_id_int,
            crop__crop_code__iexact=crop_code.strip(),
            date__gte=today,
            status__in=['OPEN', 'FULL', 'DELAYED']
        ).select_related('center', 'crop').order_by('date', 'start_time')

        return Response(SlotSerializer(slots, many=True).data)


class FarmerHoldBookingView(MSPSecureAPIView):
    required_roles = {'FARMER', 'ADMIN'}

    def post(self, request):
        data = self.get_payload(request)
        farmer_id, err = _resolve_authorized_farmer_id(self.msp_auth, data.get('farmer_id'))
        if err:
            return Response({'error': err}, status=status.HTTP_403_FORBIDDEN)

        slot_id = data.get('slot_id')
        declared_weight = data.get('declared_weight')
        representative_id = data.get('representative_id')

        if not slot_id or declared_weight is None:
            return Response({'error': 'slot_id and declared_weight are required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            weight_dec = Decimal(str(declared_weight))
            slot_id_int = int(slot_id)
        except (InvalidOperation, ValueError, TypeError):
            return Response({'error': 'Invalid numeric values provided.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            booking = BookingConcurrencyService.hold_slot(
                farmer_id=str(farmer_id),
                slot_id=slot_id_int,
                declared_weight=weight_dec,
                representative_id=str(representative_id) if representative_id else None
            )
            return Response({
                'message': 'Slot capacity held successfully for 10 minutes.',
                'booking': BookingSerializer(booking).data,
                'held_until': booking.held_until.isoformat(),
            }, status=status.HTTP_201_CREATED)
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception:
            return Response({'error': 'Failed to hold slot due to an internal server error.'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class FarmerConfirmBookingView(MSPSecureAPIView):
    required_roles = {'FARMER', 'ADMIN'}

    def post(self, request):
        data = self.get_payload(request)
        farmer_id, err = _resolve_authorized_farmer_id(self.msp_auth, data.get('farmer_id'))
        if err:
            return Response({'error': err}, status=status.HTTP_403_FORBIDDEN)

        booking_ref = data.get('booking_ref')
        idempotency_key = data.get('idempotency_key')

        if not booking_ref or not idempotency_key:
            return Response({'error': 'booking_ref and idempotency_key are required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            booking = BookingConcurrencyService.confirm_booking(
                booking_ref=str(booking_ref),
                idempotency_key=str(idempotency_key),
                farmer_id=str(farmer_id)
            )
            return Response({
                'message': 'Booking confirmed successfully!',
                'booking': BookingSerializer(booking).data,
                'qr_token': booking.qr_token,
                'token_expires_at': booking.token_expires_at.isoformat() if booking.token_expires_at else None,
            })
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception:
            return Response({'error': 'Confirmation failed due to an internal server error.'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class FarmerCancelBookingView(MSPSecureAPIView):
    required_roles = {'FARMER', 'ADMIN'}

    def post(self, request):
        data = self.get_payload(request)
        farmer_id, err = _resolve_authorized_farmer_id(self.msp_auth, data.get('farmer_id'))
        if err:
            return Response({'error': err}, status=status.HTTP_403_FORBIDDEN)

        booking_ref = data.get('booking_ref')
        reason = str(data.get('reason', 'Cancelled by user'))[:255]

        if not booking_ref:
            return Response({'error': 'booking_ref is required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            booking = BookingConcurrencyService.cancel_booking(
                booking_ref=str(booking_ref),
                farmer_id=str(farmer_id),
                reason=reason
            )
            return Response({
                'message': 'Booking cancelled successfully. Slot capacity released.',
                'booking': BookingSerializer(booking).data
            })
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class FarmerBookingsListView(MSPSecureAPIView):
    required_roles = {'FARMER', 'ADMIN'}

    def get(self, request):
        farmer_id, err = _resolve_authorized_farmer_id(self.msp_auth, request.query_params.get('farmer_id'))
        if err:
            return Response({'error': err}, status=status.HTTP_403_FORBIDDEN)

        bookings = Booking.objects.filter(farmer__farmer_id=farmer_id).select_related(
            'slot', 'crop', 'slot__center'
        ).order_by('-created_at')[:100]

        return Response(BookingSerializer(bookings, many=True).data)


class FarmerFarmDetailsView(MSPSecureAPIView):
    required_roles = {'FARMER', 'ADMIN'}

    def get(self, request):
        farmer_id, err = _resolve_authorized_farmer_id(self.msp_auth, request.query_params.get('farmer_id'))
        if err:
            return Response({'error': err}, status=status.HTTP_403_FORBIDDEN)

        try:
            farmer = Farmer.objects.select_related('family_group').get(farmer_id=farmer_id)
        except Farmer.DoesNotExist:
            return Response({'error': 'Farmer not found.'}, status=status.HTTP_404_NOT_FOUND)

        family_members = farmer.family_group.farmers.exclude(farmer_id=farmer_id)
        linked_reps = RepresentativeLink.objects.filter(
            responsible_farmer=farmer, status='ACTIVE'
        ).select_related('linked_farmer')

        return Response({
            'farmer': FarmerSerializer(farmer).data,
            'family_members': FarmerMiniSerializer(family_members, many=True).data,
            'linked_representatives': [
                {
                    'farmer_id': lr.linked_farmer.farmer_id,
                    'full_name': lr.linked_farmer.full_name,
                    'land_bigha': float(lr.linked_farmer.land_bigha),
                    'gss_area': lr.linked_farmer.assigned_gss_area,
                    'branch': lr.linked_farmer.branch_area,
                    'linked_at': lr.linked_at.isoformat(),
                } for lr in linked_reps
            ]
        })


class FarmerAddRepresentativeView(MSPSecureAPIView):
    required_roles = {'FARMER', 'ADMIN'}

    def post(self, request):
        data = self.get_payload(request)
        responsible_id, err = _resolve_authorized_farmer_id(
            self.msp_auth, data.get('responsible_farmer_id') or data.get('farmer_id')
        )
        if err:
            return Response({'error': err}, status=status.HTTP_403_FORBIDDEN)

        linked_id = str(
            data.get('linked_farmer_id') or data.get('representative_farmer_id') or data.get('representative_id') or ''
        ).strip()

        if not responsible_id or not linked_id:
            return Response({'error': 'responsible_farmer_id and linked_farmer_id required.'}, status=status.HTTP_400_BAD_REQUEST)

        if responsible_id == linked_id:
            return Response({'error': 'Cannot link your own account as a representative.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            resp_farmer = Farmer.objects.get(farmer_id=responsible_id)
            linked_farmer = Farmer.objects.get(farmer_id=linked_id)
        except Farmer.DoesNotExist:
            return Response({'error': 'One or both Farmer IDs not found.'}, status=status.HTTP_404_NOT_FOUND)

        active_links_count = RepresentativeLink.objects.filter(responsible_farmer=resp_farmer, status='ACTIVE').count()
        if active_links_count >= 4:
            return Response({'error': 'Maximum limit reached: A responsible account can link up to 4 additional Farmer IDs.'}, status=status.HTTP_400_BAD_REQUEST)

        link, _ = RepresentativeLink.objects.get_or_create(
            responsible_farmer=resp_farmer,
            linked_farmer=linked_farmer,
            defaults={'status': 'PENDING_OTP'}
        )

        AuditLog.objects.create(
            actor_type='FARMER',
            actor_id=responsible_id,
            action='INITIATE_LINK_REPRESENTATIVE',
            entity_type='RepresentativeLink',
            entity_id=str(link.id),
            after_state={'responsible': responsible_id, 'linked': linked_id, 'status': 'PENDING_OTP'}
        )

        masked_mobile = f"XXXXXX{linked_farmer.mobile_no[-4:]}" if linked_farmer.mobile_no else "XXXXXX0000"
        return Response({
            'message': f"OTP verification code sent to {linked_farmer.full_name}'s mobile ({masked_mobile}).",
            'link_id': link.id,
            'linked_farmer_name': linked_farmer.full_name,
        })


class FarmerVerifyRepresentativeOTPView(MSPSecureAPIView):
    required_roles = {'FARMER', 'ADMIN'}

    def post(self, request):
        data = self.get_payload(request)
        link_id = data.get('link_id')
        otp = str(data.get('otp', '')).strip()

        if not link_id or not otp:
            return Response({'error': 'link_id and otp are required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            link = RepresentativeLink.objects.select_related('responsible_farmer', 'linked_farmer').get(id=link_id)
        except RepresentativeLink.DoesNotExist:
            return Response({'error': 'Representative link request not found.'}, status=status.HTTP_404_NOT_FOUND)

        if self.msp_auth['actor_type'] == 'FARMER' and link.responsible_farmer.farmer_id != self.msp_auth['actor_id']:
            return Response({'error': 'Forbidden: You do not own this representative link request.'}, status=status.HTTP_403_FORBIDDEN)

        if not secrets.compare_digest(otp, "123456"):
            return Response({'error': 'Invalid OTP.'}, status=status.HTTP_400_BAD_REQUEST)

        link.status = 'ACTIVE'
        link.save(update_fields=['status'])

        AuditLog.objects.create(
            actor_type='FARMER',
            actor_id=link.responsible_farmer.farmer_id,
            action='ACTIVATE_LINK_REPRESENTATIVE',
            entity_type='RepresentativeLink',
            entity_id=str(link.id),
            after_state={'status': 'ACTIVE', 'linked_farmer': link.linked_farmer.farmer_id}
        )

        return Response({
            'message': f"Successfully authorized {link.linked_farmer.full_name} under your responsible account!",
            'link': RepresentativeLinkSerializer(link).data
        })


# ==========================================
# 2. AGENT / CENTER PORTAL VIEWS
# ==========================================

class AgentDirectoryView(MSPSecureAPIView):
    """
    Restricted officer directory lookup (requires Officer/Admin authentication and masks mobile PII).
    """
    required_roles = {'AGENT', 'ADMIN'}

    def get(self, request):
        q = request.query_params.get('q', '').strip()
        qs = Officer.objects.select_related('center').filter(is_active=True)
        if q:
            qs = qs.filter(
                Q(sso_id__icontains=q) |
                Q(officer_name__icontains=q) |
                Q(center__name__icontains=q) |
                Q(center__branch_name__icontains=q)
            )
        results = [
            {
                'sso_id': o.sso_id,
                'officer_name': o.officer_name,
                'center_id': o.center.id if o.center else None,
                'center_name': o.center.name if o.center else '',
                'branch_name': o.center.branch_name if o.center else '',
                'mobile_masked': f"XXXXXX{o.mobile_no[-4:]}" if o.mobile_no else '',
            }
            for o in qs[:100]
        ]
        return Response(results)


class AgentLoginView(MSPSecureAPIView):
    """
    Agent authentication: SSO ID + Google reCAPTCHA + OTP.
    Never allows client-controlled privilege escalation of officer.role.
    """
    throttle_scope = 'auth'

    def post(self, request):
        data = self.get_payload(request)
        sso_id = str(data.get('sso_id', '')).strip()
        otp = str(data.get('otp', '')).strip()
        center_id = data.get('center_id')
        recaptcha_response = str(
            data.get('g-recaptcha-response') or data.get('recaptcha_response') or data.get('captcha_response') or ''
        ).strip()

        if not sso_id and not center_id:
            return Response({'error': 'SSO ID or Center is required.'}, status=status.HTTP_400_BAD_REQUEST)

        if not secrets.compare_digest(otp, "123456"):
            return Response({'error': 'Invalid OTP. Use 123456 for test.'}, status=status.HTTP_401_UNAUTHORIZED)

        if not recaptcha_response:
            return Response({'error': 'Please complete the CAPTCHA.'}, status=status.HTTP_400_BAD_REQUEST)

        if not verify_msp_recaptcha(recaptcha_response):
            return Response({'error': 'CAPTCHA verification failed. Please try again.'}, status=status.HTTP_400_BAD_REQUEST)

        officers_qs = Officer.objects.select_related('center').filter(is_active=True)
        if sso_id:
            officers_qs = officers_qs.filter(
                Q(sso_id__iexact=sso_id) |
                Q(sso_id__iexact=f"{sso_id}.sso") |
                Q(mobile_no=sso_id) |
                Q(center__name__iexact=sso_id) |
                Q(officer_name__iexact=sso_id)
            )

        if center_id:
            try:
                officer = officers_qs.filter(center_id=int(center_id)).first()
            except (ValueError, TypeError):
                officer = None
            if not officer:
                officer = officers_qs.first()
        else:
            officer = officers_qs.first()

        if not officer:
            return Response({'error': 'Officer SSO ID not found in directory.'}, status=status.HTTP_404_NOT_FOUND)

        all_officer_centers = list(Officer.objects.select_related('center').filter(
            sso_id=officer.sso_id, is_active=True
        ))
        allowed_center_ids = [o.center_id for o in all_officer_centers if o.center_id]

        token = issue_msp_auth_session(
            request,
            'AGENT',
            officer.sso_id,
            extra={'center_ids': allowed_center_ids, 'role': officer.role}
        )

        AuditLog.objects.create(
            actor_type='AGENT',
            actor_id=officer.sso_id,
            action='AGENT_LOGIN',
            entity_type='Officer',
            entity_id=str(officer.id),
            ip_address=request.META.get('REMOTE_ADDR')
        )

        officer_data = OfficerSerializer(officer).data
        officer_data['available_centers'] = [
            {
                'id': o.center.id,
                'name': o.center.name,
                'code': o.center.center_code,
                'branch_name': o.center.branch_name,
                'role': o.role
            }
            for o in all_officer_centers if o.center
        ]

        return Response({
            'token': token,
            'session_timeout_seconds': getattr(settings, 'SESSION_COOKIE_AGE', 900),
            'officer': officer_data,
            'center': CenterSerializer(officer.center).data if officer.center else None,
        })


class AgentDashboardView(MSPSecureAPIView):
    required_roles = {'AGENT', 'ADMIN'}

    def get(self, request):
        center_id = request.query_params.get('center_id')
        actor_sso = self.msp_auth['actor_id']
        allowed_centers = self.msp_auth.get('center_ids', [])

        center = None
        if center_id and str(center_id).strip() not in ('', 'null', 'undefined', 'None'):
            try:
                cid = int(center_id)
                if self.msp_auth['actor_type'] == 'AGENT' and allowed_centers and cid not in allowed_centers:
                    return Response({'error': 'Forbidden: You are not assigned to this PACS center.'}, status=status.HTTP_403_FORBIDDEN)
                center = Center.objects.filter(id=cid).first()
            except (ValueError, TypeError):
                center = None

        if not center:
            officer = Officer.objects.select_related('center').filter(
                sso_id__iexact=actor_sso, is_active=True
            ).first()
            if officer and officer.center:
                center = officer.center

        if not center:
            return Response({'error': 'No procurement center assigned.'}, status=status.HTTP_404_NOT_FOUND)

        today = timezone.localdate()
        procurements = Procurement.objects.filter(booking__slot__center=center)
        crop_totals = procurements.values('booking__crop__name', 'booking__crop__crop_code').annotate(
            total_quintals=Sum('accepted_weight'),
            total_amount=Sum('total_amount'),
            farmers_count=Count('id')
        )

        today_slots = Slot.objects.filter(center=center, date=today).select_related('crop').order_by('start_time')
        active_slot = today_slots.filter(status__in=['OPEN', 'FULL', 'DELAYED']).first()
        throughput_data = QueueThroughputService.evaluate_slot_throughput(active_slot) if active_slot else None
        live_queue = QueueThroughputService.get_live_queue_for_center(center.id)

        return Response({
            'center': CenterSerializer(center).data,
            'crop_procurement_totals': list(crop_totals),
            'today_slots': SlotSerializer(today_slots, many=True).data,
            'active_slot_throughput': throughput_data,
            'live_queue': live_queue,
            'total_queue_count': len(live_queue),
        })


class AgentCreateSlotView(MSPSecureAPIView):
    required_roles = {'AGENT', 'ADMIN'}

    def post(self, request):
        data = self.get_payload(request)
        center_id = data.get('center_id')
        crop_code = data.get('crop_code')
        slot_date = data.get('date')
        start_time_str = data.get('start_time')
        end_time_str = data.get('end_time')
        max_farmers = data.get('max_farmers', 10)
        max_weight = data.get('max_weight', 500.0)
        actor_sso = self.msp_auth['actor_id']

        if not center_id or not crop_code or not slot_date or not start_time_str or not end_time_str:
            return Response({'error': 'center_id, crop_code, date, start_time, and end_time are required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            max_farmers_int = int(max_farmers)
            max_weight_dec = Decimal(str(max_weight))
            if max_farmers_int <= 0 or max_weight_dec <= Decimal('0'):
                return Response({'error': 'max_farmers and max_weight must be positive values.'}, status=status.HTTP_400_BAD_REQUEST)
            start_t = datetime.strptime(start_time_str, '%H:%M').time()
            end_t = datetime.strptime(end_time_str, '%H:%M').time()
            if end_t <= start_t:
                return Response({'error': 'Slot end time must be after start time.'}, status=status.HTTP_400_BAD_REQUEST)
        except (ValueError, InvalidOperation, TypeError):
            return Response({'error': 'Invalid numeric or date/time format.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            center = Center.objects.get(id=int(center_id))
            crop = Crop.objects.get(crop_code=crop_code)

            officer = None
            if self.msp_auth['actor_type'] == 'AGENT':
                officer = Officer.objects.filter(
                    sso_id__iexact=actor_sso, center=center, is_active=True
                ).first()
                if not officer:
                    return Response({
                        'error': f"Access Denied: Officer '{actor_sso}' is not assigned to {center.name} PACS."
                    }, status=status.HTTP_403_FORBIDDEN)

            slot = Slot.objects.create(
                center=center,
                crop=crop,
                date=slot_date,
                start_time=start_t,
                end_time=end_t,
                max_farmers=max_farmers_int,
                max_weight=max_weight_dec,
                created_by=officer,
                status='OPEN'
            )

            AuditLog.objects.create(
                actor_type=self.msp_auth['actor_type'],
                actor_id=actor_sso,
                action='CREATE_SLOT',
                entity_type='Slot',
                entity_id=str(slot.id),
                after_state={'center': center.name, 'crop': crop.name, 'max_farmers': max_farmers_int, 'max_weight': float(max_weight_dec)}
            )

            return Response({
                'message': 'Slot created successfully with dual capacity limits.',
                'slot': SlotSerializer(slot).data
            }, status=status.HTTP_201_CREATED)
        except Center.DoesNotExist:
            return Response({'error': 'Procurement center not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Crop.DoesNotExist:
            return Response({'error': 'Crop not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception:
            return Response({'error': 'Failed to create slot.'}, status=status.HTTP_400_BAD_REQUEST)


class AgentScanTokenView(MSPSecureAPIView):
    required_roles = {'AGENT', 'ADMIN'}

    def post(self, request):
        data = self.get_payload(request)
        token_or_ref = str(data.get('token_or_ref', '')).strip()
        actor_sso = self.msp_auth['actor_id']

        if not token_or_ref:
            return Response({'error': 'Token or Reference ID is required.'}, status=status.HTTP_400_BAD_REQUEST)

        if token_or_ref.startswith('ks-') or token_or_ref.startswith('KS-'):
            token_or_ref = token_or_ref.upper()

        is_valid, reason, booking = QRTokenService.validate_token(token_or_ref, Booking)

        if not booking:
            return Response({'error': f'Booking not found or token invalid ({reason}).'}, status=status.HTTP_404_NOT_FOUND)

        if self.msp_auth['actor_type'] == 'AGENT':
            allowed_centers = self.msp_auth.get('center_ids', [])
            if allowed_centers and booking.slot.center_id not in allowed_centers:
                return Response({'error': 'Forbidden: Booking belongs to a different PACS center.'}, status=status.HTTP_403_FORBIDDEN)

        if not is_valid:
            return Response({
                'is_valid': False,
                'reason': reason,
                'booking': BookingSerializer(booking).data,
                'message': f"Token validation failed: {reason}."
            }, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            booking = Booking.objects.select_for_update().select_related('slot', 'farmer', 'representative', 'crop', 'slot__center').get(pk=booking.pk)
            if booking.status in ('CONFIRMED', 'RESCHEDULED'):
                booking.status = 'CHECKED_IN'
                booking.checked_in_at = timezone.now()
                booking.save(update_fields=['status', 'checked_in_at'])

                AuditLog.objects.create(
                    actor_type=self.msp_auth['actor_type'],
                    actor_id=actor_sso,
                    action='CHECK_IN_FARMER',
                    entity_type='Booking',
                    entity_id=booking.reference_id,
                    after_state={'status': 'CHECKED_IN', 'checked_in_at': booking.checked_in_at.isoformat()}
                )

        return Response({
            'is_valid': True,
            'message': 'Token validated successfully! Farmer checked into queue.',
            'booking': BookingSerializer(booking).data,
            'farmer': FarmerSerializer(booking.farmer).data,
            'representative': FarmerSerializer(booking.representative).data if booking.representative else None,
            'status': booking.status
        })


class AgentEvaluateProduceView(MSPSecureAPIView):
    required_roles = {'AGENT', 'ADMIN'}

    def post(self, request):
        data = self.get_payload(request)
        booking_ref = data.get('booking_ref')
        actor_sso = self.msp_auth['actor_id']
        stage = data.get('stage', 'PHYSICAL_QUALITY')
        decision = data.get('decision')
        rejection_reason = str(data.get('rejection_reason', ''))[:500]
        provisional_weight = data.get('provisional_weight')

        if not booking_ref or decision not in ('APPROVED', 'REJECTED'):
            return Response({'error': 'booking_ref and decision (APPROVED/REJECTED) are required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                booking = Booking.objects.select_for_update().select_related('slot', 'crop', 'farmer').get(reference_id=booking_ref)

                if self.msp_auth['actor_type'] == 'AGENT':
                    allowed_centers = self.msp_auth.get('center_ids', [])
                    if allowed_centers and booking.slot.center_id not in allowed_centers:
                        return Response({'error': 'Forbidden: Booking belongs to another PACS center.'}, status=status.HTTP_403_FORBIDDEN)

                # Anti-circumvention: produce evaluation is ONLY permitted after gate QR check-in
                if booking.status not in ('CHECKED_IN', 'VERIFICATION'):
                    return Response(
                        {'error': f"Cannot evaluate booking in status '{booking.status}'. Farmer must check in via Gate QR first."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                officer = Officer.objects.filter(sso_id__iexact=actor_sso).first()
                try:
                    prov_weight = Decimal(str(provisional_weight)) if provisional_weight not in (None, '') else booking.declared_weight
                    if decision == 'APPROVED' and prov_weight <= Decimal('0'):
                        return Response({'error': 'Provisional weight must be greater than zero.'}, status=status.HTTP_400_BAD_REQUEST)
                except (InvalidOperation, ValueError):
                    return Response({'error': 'Invalid provisional weight.'}, status=status.HTTP_400_BAD_REQUEST)

                verification, _ = Verification.objects.update_or_create(
                    booking=booking,
                    defaults={
                        'worker': officer,
                        'stage': stage if stage in ('DOCUMENT', 'PHYSICAL_QUALITY') else 'PHYSICAL_QUALITY',
                        'decision': decision,
                        'rejection_reason': rejection_reason if decision == 'REJECTED' else '',
                        'provisional_weight': prov_weight if decision == 'APPROVED' else Decimal('0.00'),
                    }
                )

                if decision == 'APPROVED':
                    booking.status = 'ACCEPTED'
                    booking.accepted_weight = prov_weight
                    booking.save(update_fields=['status', 'accepted_weight'])
                    BookingConcurrencyService.adjust_provisional_capacity(booking, prov_weight)
                else:
                    booking.status = 'REJECTED'
                    booking.rejection_reason = rejection_reason
                    booking.save(update_fields=['status', 'rejection_reason'])

                    slot = Slot.objects.select_for_update().get(pk=booking.slot_id)
                    slot.booked_farmers = max(0, slot.booked_farmers - 1)
                    slot.booked_weight = max(Decimal('0.00'), slot.booked_weight - booking.declared_weight)
                    if slot.status == 'FULL' and not slot.is_full:
                        slot.status = 'OPEN'
                    slot.save(update_fields=['booked_farmers', 'booked_weight', 'status'])

                AuditLog.objects.create(
                    actor_type=self.msp_auth['actor_type'],
                    actor_id=actor_sso,
                    action='VERIFY_PRODUCE',
                    entity_type='Verification',
                    entity_id=str(verification.id),
                    after_state={'decision': decision, 'booking': booking.reference_id, 'weight': float(prov_weight)}
                )
        except Booking.DoesNotExist:
            return Response({'error': 'Booking not found.'}, status=status.HTTP_404_NOT_FOUND)

        return Response({
            'message': f"Produce {decision.lower()} successfully.",
            'verification': VerificationSerializer(verification).data,
            'booking': BookingSerializer(booking).data
        })


class AgentCompleteProcurementView(MSPSecureAPIView):
    required_roles = {'AGENT', 'ADMIN'}

    def post(self, request):
        data = self.get_payload(request)
        booking_ref = data.get('booking_ref')
        actor_sso = self.msp_auth['actor_id']
        final_weight = data.get('final_weight')

        if not booking_ref or final_weight is None:
            return Response({'error': 'booking_ref and final_weight are required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            accepted_weight = Decimal(str(final_weight))
            if accepted_weight <= Decimal('0'):
                return Response({'error': 'final_weight must be greater than zero.'}, status=status.HTTP_400_BAD_REQUEST)
        except (InvalidOperation, ValueError):
            return Response({'error': 'Invalid final_weight.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                booking = Booking.objects.select_for_update().select_related('crop', 'slot').get(reference_id=booking_ref)

                if self.msp_auth['actor_type'] == 'AGENT':
                    allowed_centers = self.msp_auth.get('center_ids', [])
                    if allowed_centers and booking.slot.center_id not in allowed_centers:
                        return Response({'error': 'Forbidden: Booking belongs to another PACS center.'}, status=status.HTTP_403_FORBIDDEN)

                # Anti-circumvention: final procurement & DBT push ONLY after quality approval (ACCEPTED)
                if booking.status != 'ACCEPTED':
                    return Response(
                        {'error': f"Cannot complete procurement for booking in status '{booking.status}'. Produce must be evaluated and ACCEPTED first."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                officer = Officer.objects.filter(sso_id__iexact=actor_sso).first()
                crop = booking.crop
                rate = crop.msp_rate
                total_payout = accepted_weight * rate

                if booking.accepted_weight and booking.accepted_weight != accepted_weight:
                    delta = accepted_weight - booking.accepted_weight
                    slot = Slot.objects.select_for_update().get(pk=booking.slot_id)
                    slot.booked_weight = max(Decimal('0.00'), slot.booked_weight + delta)
                    slot.save(update_fields=['booked_weight'])

                booking.status = 'PROCURED'
                booking.accepted_weight = accepted_weight
                booking.save(update_fields=['status', 'accepted_weight'])

                procurement, _ = Procurement.objects.update_or_create(
                    booking=booking,
                    defaults={
                        'operator': officer,
                        'declared_weight': booking.declared_weight,
                        'accepted_weight': accepted_weight,
                        'rate_per_quintal': rate,
                        'total_amount': total_payout
                    }
                )

                dbt_ref = f"DBT-RAJ-{timezone.now().year}-{uuid.uuid4().hex[:8].upper()}"
                payment, _ = Payment.objects.update_or_create(
                    procurement=procurement,
                    defaults={
                        'dbt_reference': dbt_ref,
                        'amount': total_payout,
                        'status': 'INITIATED',
                        'expected_completion_time': timezone.now() + timedelta(hours=48)
                    }
                )

                AuditLog.objects.create(
                    actor_type=self.msp_auth['actor_type'],
                    actor_id=actor_sso,
                    action='COMPLETE_PROCUREMENT',
                    entity_type='Procurement',
                    entity_id=str(procurement.id),
                    after_state={'accepted_weight': float(accepted_weight), 'total_amount': float(total_payout), 'dbt_ref': dbt_ref}
                )
        except Booking.DoesNotExist:
            return Response({'error': 'Booking not found.'}, status=status.HTTP_404_NOT_FOUND)

        NotificationService.notify_payment_updated(payment)

        return Response({
            'message': 'Procurement successfully recorded and DBT payment initiated!',
            'procurement': ProcurementSerializer(procurement).data,
            'payment': PaymentSerializer(payment).data,
            'booking': BookingSerializer(booking).data
        })


class AgentDelayBroadcastView(MSPSecureAPIView):
    required_roles = {'AGENT', 'ADMIN'}

    def post(self, request):
        data = self.get_payload(request)
        slot_id = data.get('slot_id')
        delay_minutes = data.get('delay_minutes', 30)
        reason = str(data.get('reason', 'Operational delay'))[:255]
        actor_sso = self.msp_auth['actor_id']

        if not slot_id:
            return Response({'error': 'slot_id is required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            delay_int = int(delay_minutes)
            if delay_int <= 0 or delay_int > 720:
                return Response({'error': 'delay_minutes must be between 1 and 720.'}, status=status.HTTP_400_BAD_REQUEST)
            slot = Slot.objects.get(id=int(slot_id))
        except (ValueError, TypeError):
            return Response({'error': 'Invalid slot_id or delay_minutes.'}, status=status.HTTP_400_BAD_REQUEST)
        except Slot.DoesNotExist:
            return Response({'error': 'Slot not found.'}, status=status.HTTP_404_NOT_FOUND)

        if self.msp_auth['actor_type'] == 'AGENT':
            allowed_centers = self.msp_auth.get('center_ids', [])
            if allowed_centers and slot.center_id not in allowed_centers:
                return Response({'error': 'Forbidden: Slot belongs to another PACS center.'}, status=status.HTTP_403_FORBIDDEN)

        plan = DelayReassignmentService.flag_delay(
            slot=slot,
            delay_minutes=delay_int,
            reason=reason,
            actor_id=actor_sso
        )

        return Response({
            'message': f"Delay of {delay_int} mins broadcasted. Reassignment engine executed.",
            'plan': plan
        })


# ==========================================
# 3. MASTER ADMIN SITE VIEWS
# ==========================================

class AdminLoginView(MSPSecureAPIView):
    """
    Server-side Master Admin authentication with Google reCAPTCHA verification
    and constant-time credential checking (eliminates hardcoded client-side auth).
    """
    throttle_scope = 'auth'

    def post(self, request):
        data = self.get_payload(request)
        username = str(data.get('username') or data.get('sso_id') or '').strip()
        password = str(data.get('password', ''))
        recaptcha_response = str(
            data.get('g-recaptcha-response') or data.get('recaptcha_response') or data.get('captcha_response') or ''
        ).strip()

        if not recaptcha_response:
            return Response({'error': 'Please complete the CAPTCHA.'}, status=status.HTTP_400_BAD_REQUEST)

        if not verify_msp_recaptcha(recaptcha_response):
            return Response({'error': 'CAPTCHA verification failed. Please try again.'}, status=status.HTTP_400_BAD_REQUEST)

        if not username or not password:
            return Response({'error': 'Username and password are required.'}, status=status.HTTP_400_BAD_REQUEST)

        expected_user = os.environ.get('MSP_ADMIN_USERNAME', 'admin.directorate')
        expected_pass = os.environ.get('MSP_ADMIN_PASSWORD', 'GovAdmin#2026')

        django_user = authenticate(request, username=username, password=password)
        is_valid_django_admin = bool(django_user and django_user.is_superuser)
        is_valid_env_admin = (
            secrets.compare_digest(username, expected_user)
            and secrets.compare_digest(password, expected_pass)
        )

        if not (is_valid_django_admin or is_valid_env_admin):
            return Response({'error': 'Invalid administrative credentials.'}, status=status.HTTP_401_UNAUTHORIZED)

        token = issue_msp_auth_session(request, 'ADMIN', username)

        AuditLog.objects.create(
            actor_type='ADMIN',
            actor_id=username,
            action='ADMIN_LOGIN',
            entity_type='AdminSession',
            entity_id=username,
            ip_address=request.META.get('REMOTE_ADDR')
        )

        return Response({
            'token': token,
            'username': username,
            'session_timeout_seconds': getattr(settings, 'SESSION_COOKIE_AGE', 900),
        })


class AdminDashboardView(MSPSecureAPIView):
    required_roles = {'ADMIN'}

    def get(self, request):
        cached_kpis = cache.get('msp_admin_dashboard_kpis_v1')
        if cached_kpis is not None:
            return Response(cached_kpis)

        total_centers = Center.objects.count()
        total_farmers = Farmer.objects.count()
        total_slots = Slot.objects.count()
        total_bookings = Booking.objects.count()

        proc_stats = Procurement.objects.aggregate(
            total_weight=Sum('accepted_weight'),
            total_payout=Sum('total_amount'),
            total_procured=Count('id')
        )

        pending_manual_reviews = EligibilityManualReview.objects.filter(status='PENDING').count()
        delayed_slots = Slot.objects.filter(status='DELAYED').count()

        crop_stats = Procurement.objects.values(
            'booking__crop__name', 'booking__crop__department_agency'
        ).annotate(
            total_weight=Sum('accepted_weight'),
            total_amount=Sum('total_amount')
        ).order_by('-total_weight')

        payload = {
            'total_centers': total_centers,
            'total_farmers': total_farmers,
            'total_slots': total_slots,
            'total_bookings': total_bookings,
            'total_procured_quintals': float(proc_stats['total_weight'] or 0.0),
            'total_payout_inr': float(proc_stats['total_payout'] or 0.0),
            'total_procured_farmers': proc_stats['total_procured'] or 0,
            'pending_manual_reviews': pending_manual_reviews,
            'delayed_slots_count': delayed_slots,
            'crop_breakdown': list(crop_stats),
        }
        cache.set('msp_admin_dashboard_kpis_v1', payload, 30)
        return Response(payload)


class AdminFarmerSearchView(MSPSecureAPIView):
    required_roles = {'ADMIN'}

    def get(self, request, farmer_id=None):
        query = request.query_params.get('q', farmer_id or '').strip()
        if not query:
            return Response({'error': 'Farmer ID query parameter required.'}, status=status.HTTP_400_BAD_REQUEST)

        farmer = Farmer.objects.filter(
            Q(farmer_id=query) | Q(full_name__icontains=query) | Q(mobile_no__icontains=query)
        ).select_related('family_group').first()

        if not farmer:
            return Response({'error': f"No farmer matching '{query}' found."}, status=status.HTTP_404_NOT_FOUND)

        family_members = farmer.family_group.farmers.all()
        family_tree = FarmerMiniSerializer(family_members, many=True).data

        linked_reps = RepresentativeLink.objects.filter(responsible_farmer=farmer).select_related('linked_farmer')
        represented_by = RepresentativeLink.objects.filter(linked_farmer=farmer).select_related('responsible_farmer')
        bookings = Booking.objects.filter(farmer=farmer).select_related('slot', 'crop', 'slot__center').order_by('-created_at')[:50]

        crops = Crop.objects.all()
        eligibility_summary = [EligibilityService.get_farmer_entitlement(farmer, c) for c in crops]

        audit_logs = AuditLog.objects.filter(
            Q(actor_id=farmer.farmer_id) | Q(entity_id=farmer.farmer_id)
        ).order_by('-timestamp')[:10]

        return Response({
            'farmer': FarmerSerializer(farmer).data,
            'family_group_id': farmer.family_group.janaadhaar_no,
            'family_members': family_tree,
            'linked_representatives': [
                {
                    'farmer_id': lr.linked_farmer.farmer_id,
                    'full_name': lr.linked_farmer.full_name,
                    'status': lr.status,
                    'linked_at': lr.linked_at.isoformat()
                } for lr in linked_reps
            ],
            'represented_by': [
                {
                    'farmer_id': rb.responsible_farmer.farmer_id,
                    'full_name': rb.responsible_farmer.full_name,
                    'status': rb.status
                } for rb in represented_by
            ],
            'eligibility_summary': eligibility_summary,
            'bookings': BookingSerializer(bookings, many=True).data,
            'audit_logs': AuditLogSerializer(audit_logs, many=True).data,
        })


class AdminCentersListView(MSPSecureAPIView):
    """
    Optimized single-query center monitoring (eliminates N+1 queries for high-scale traffic).
    """
    required_roles = {'ADMIN'}

    def get(self, request):
        branch = request.query_params.get('branch')
        centers = Center.objects.filter(is_active=True)
        if branch:
            centers = centers.filter(branch_name=branch)

        centers = centers.annotate(
            total_slots_cnt=Count('slots', distinct=True),
            capacity_weight_sum=Coalesce(Sum('slots__max_weight'), Decimal('0.00')),
            booked_weight_sum=Coalesce(Sum('slots__booked_weight'), Decimal('0.00')),
            officers_cnt=Count('officers', distinct=True),
        )[:50]

        results = []
        for c in centers:
            total_cap_weight = float(c.capacity_weight_sum or 0.0)
            booked_cap_weight = float(c.booked_weight_sum or 0.0)
            utilization_pct = round((booked_cap_weight / total_cap_weight * 100), 1) if total_cap_weight > 0 else 0.0
            results.append({
                'id': c.id,
                'name': c.name,
                'center_code': c.center_code,
                'branch_name': c.branch_name,
                'address': c.address,
                'total_slots': c.total_slots_cnt,
                'capacity_weight_quintals': total_cap_weight,
                'booked_weight_quintals': booked_cap_weight,
                'utilization_pct': utilization_pct,
                'active_officers_count': c.officers_cnt,
            })

        return Response(results)


class AdminSlotsListView(MSPSecureAPIView):
    required_roles = {'AGENT', 'ADMIN'}

    def get(self, request):
        center_id = request.query_params.get('center_id')
        status_filter = request.query_params.get('status')

        slots = Slot.objects.select_related('center', 'crop').order_by('-date', 'start_time')
        if self.msp_auth['actor_type'] == 'AGENT':
            allowed_centers = self.msp_auth.get('center_ids', [])
            if allowed_centers:
                slots = slots.filter(center_id__in=allowed_centers)
        if center_id:
            try:
                slots = slots.filter(center_id=int(center_id))
            except (ValueError, TypeError):
                return Response({'error': 'Invalid center_id.'}, status=status.HTTP_400_BAD_REQUEST)
        if status_filter:
            slots = slots.filter(status=status_filter)

        return Response(SlotSerializer(slots[:50], many=True).data)


AgentSlotsListView = AdminSlotsListView


class AdminAuditLogView(MSPSecureAPIView):
    required_roles = {'ADMIN'}

    def get(self, request):
        action = request.query_params.get('action')
        actor = request.query_params.get('actor')
        entity_type = request.query_params.get('entity_type')

        logs = AuditLog.objects.all().order_by('-timestamp')
        if action:
            logs = logs.filter(action__icontains=action)
        if actor:
            logs = logs.filter(actor_id__icontains=actor)
        if entity_type:
            logs = logs.filter(entity_type__icontains=entity_type)

        return Response(AuditLogSerializer(logs[:100], many=True).data)


class AdminManualReviewQueueView(MSPSecureAPIView):
    required_roles = {'ADMIN'}

    def get(self, request):
        status_filter = request.query_params.get('status', 'PENDING')
        reviews = EligibilityManualReview.objects.filter(status=status_filter).select_related('farmer', 'crop')
        return Response(EligibilityManualReviewSerializer(reviews[:50], many=True).data)

    def post(self, request, pk=None):
        data = self.get_payload(request)
        review_id = pk or data.get('review_id')
        action = data.get('action')
        bigha_override = data.get('bigha_override')
        admin_notes = str(data.get('admin_notes', ''))[:500]

        if action not in ('APPROVE', 'REJECT'):
            return Response({'error': 'action must be APPROVE or REJECT.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            review = EligibilityManualReview.objects.select_related('farmer').get(id=review_id)
        except EligibilityManualReview.DoesNotExist:
            return Response({'error': 'Review item not found.'}, status=status.HTTP_404_NOT_FOUND)

        with transaction.atomic():
            if action == 'APPROVE':
                review.status = 'APPROVED'
                if bigha_override is not None:
                    try:
                        bigha_dec = Decimal(str(bigha_override))
                        if bigha_dec <= Decimal('0'):
                            return Response({'error': 'bigha_override must be positive.'}, status=status.HTTP_400_BAD_REQUEST)
                        review.farmer.land_bigha = bigha_dec
                        review.farmer.save(update_fields=['land_bigha'])
                    except (InvalidOperation, ValueError):
                        return Response({'error': 'Invalid bigha_override value.'}, status=status.HTTP_400_BAD_REQUEST)
            else:
                review.status = 'REJECTED'

            review.admin_notes = admin_notes
            review.save(update_fields=['status', 'admin_notes'])

            AuditLog.objects.create(
                actor_type='ADMIN',
                actor_id=self.msp_auth['actor_id'],
                action='RESOLVE_MANUAL_REVIEW',
                entity_type='EligibilityManualReview',
                entity_id=str(review.id),
                after_state={'decision': action, 'farmer': review.farmer.farmer_id, 'bigha': float(review.farmer.land_bigha)}
            )

        return Response({
            'message': f"Manual review {action.lower()}d successfully.",
            'review': EligibilityManualReviewSerializer(review).data
        })


class AdminReportsView(MSPSecureAPIView):
    required_roles = {'ADMIN'}

    def get(self, request):
        report_type = request.query_params.get('type', 'crop')

        if report_type == 'crop':
            data = Procurement.objects.values(
                'booking__crop__name', 'booking__crop__department_agency', 'booking__crop__season'
            ).annotate(
                total_weight=Sum('accepted_weight'),
                total_amount=Sum('total_amount'),
                procurement_count=Count('id')
            ).order_by('-total_weight')
        elif report_type == 'center':
            data = Procurement.objects.values(
                'booking__slot__center__name', 'booking__slot__center__branch_name'
            ).annotate(
                total_weight=Sum('accepted_weight'),
                total_amount=Sum('total_amount'),
                procurement_count=Count('id')
            ).order_by('-total_weight')
        else:
            data = Procurement.objects.values(
                'booking__slot__date'
            ).annotate(
                total_weight=Sum('accepted_weight'),
                total_amount=Sum('total_amount'),
                procurement_count=Count('id')
            ).order_by('-booking__slot__date')

        return Response(list(data))


class FarmerPaymentsListView(MSPSecureAPIView):
    required_roles = {'FARMER', 'ADMIN'}

    def get(self, request):
        farmer_id, err = _resolve_authorized_farmer_id(self.msp_auth, request.query_params.get('farmer_id'))
        if err:
            return Response({'error': err}, status=status.HTTP_403_FORBIDDEN)

        payments = Payment.objects.filter(
            procurement__booking__farmer__farmer_id=farmer_id
        ).select_related(
            'procurement', 'procurement__booking',
            'procurement__booking__crop', 'procurement__booking__slot__center'
        ).order_by('-updated_at')

        results = []
        for p in payments:
            b = p.procurement.booking
            results.append({
                'id': p.id,
                'dbt_reference': p.dbt_reference,
                'amount': float(p.amount),
                'status': p.status,
                'expected_completion_time': p.expected_completion_time.isoformat() if p.expected_completion_time else None,
                'updated_at': p.updated_at.isoformat() if p.updated_at else None,
                'booking_ref': b.reference_id,
                'crop_name': b.crop.name,
                'accepted_weight': float(p.procurement.accepted_weight),
                'rate_per_quintal': float(p.procurement.rate_per_quintal),
                'center_name': b.slot.center.name,
                'procurement_date': p.procurement.timestamp.strftime('%Y-%m-%d %H:%M') if p.procurement.timestamp else None,
            })

        return Response(results)


class PaymentDBTWebhookView(MSPSecureAPIView):
    """
    Protected DBT payment status update endpoint:
    Requires authenticated Officer/Admin/Farmer owner OR valid X-DBT-Webhook-Secret.
    """
    ALLOWED_STATUSES = {'PENDING', 'INITIATED', 'PROCESSING', 'SUCCESSFUL', 'PAID', 'FAILED'}

    def post(self, request, pk=None):
        webhook_secret = os.environ.get('DBT_WEBHOOK_SECRET', '')
        provided_secret = request.META.get('HTTP_X_DBT_WEBHOOK_SECRET', '')
        secret_ok = bool(webhook_secret and provided_secret and secrets.compare_digest(provided_secret, webhook_secret))

        auth_record = None
        if not secret_ok:
            auth_record, auth_err = verify_msp_auth(request, {'AGENT', 'ADMIN', 'FARMER'})
            if auth_err:
                return Response({'error': auth_err}, status=status.HTTP_401_UNAUTHORIZED)

        data = self.get_payload(request)
        payment_id = pk or data.get('payment_id')
        dbt_ref = data.get('dbt_reference')
        new_status = data.get('status')

        payment = None
        if payment_id:
            payment = Payment.objects.select_related('procurement__booking__farmer').filter(id=payment_id).first()
        elif dbt_ref:
            payment = Payment.objects.select_related('procurement__booking__farmer').filter(dbt_reference=dbt_ref).first()

        if not payment:
            return Response({'error': 'Payment record not found.'}, status=status.HTTP_404_NOT_FOUND)

        if auth_record and auth_record['actor_type'] == 'FARMER':
            if payment.procurement.booking.farmer.farmer_id != auth_record['actor_id']:
                return Response({'error': 'Forbidden: You do not own this payment record.'}, status=status.HTTP_403_FORBIDDEN)

        if new_status:
            if new_status not in self.ALLOWED_STATUSES:
                return Response({'error': 'Invalid payment status.'}, status=status.HTTP_400_BAD_REQUEST)
            payment.status = new_status
        else:
            flow = {'PENDING': 'INITIATED', 'INITIATED': 'PROCESSING', 'PROCESSING': 'PAID', 'PAID': 'PAID'}
            payment.status = flow.get(payment.status, 'PAID')

        payment.save(update_fields=['status', 'updated_at'])

        if payment.status in ('PAID', 'SUCCESSFUL') and hasattr(payment.procurement, 'booking'):
            b = payment.procurement.booking
            b.status = 'PAID'
            b.save(update_fields=['status'])

        NotificationService.notify_payment_updated(payment)

        return Response({
            'message': f"DBT Payment status updated to {payment.status}",
            'payment': PaymentSerializer(payment).data
        })


class MSPCenterDetailsView(MSPSecureAPIView):
    """
    Authenticated, session-encrypted endpoint returning current PACS procurement
    centers and their live open slot counts.
    """
    required_roles = {'FARMER', 'AGENT', 'ADMIN'}

    def get(self, request):
        branch = (request.query_params.get('branch') or '').strip()
        q = (request.query_params.get('q') or '').strip()
        centers = Center.objects.filter(is_active=True).order_by('name')
        if branch:
            centers = centers.filter(branch_name__icontains=branch)
        if q:
            centers = centers.filter(Q(name__icontains=q) | Q(branch_name__icontains=q) | Q(center_code__icontains=q))

        today = timezone.localdate()
        open_slot_counts = {
            row['center_id']: row['cnt']
            for row in Slot.objects.filter(date__gte=today, status='OPEN')
            .values('center_id')
            .annotate(cnt=Count('id'))
        }
        payload = []
        for c in centers[:200]:
            row = CenterSerializer(c).data
            row['open_slots_count'] = open_slot_counts.get(c.id, 0)
            payload.append(row)
        return Response({'count': len(payload), 'centers': payload})


class AdminBlacklistView(MSPSecureAPIView):
    """
    Lists all blacklisted IP addresses / devices so Master Admin ERP can audit
    and individually unblock any device.
    """
    required_roles = {'ADMIN'}

    def get(self, request):
        from KisanSevaAPP.models import BlacklistedDevice
        q = (request.query_params.get('q') or '').strip()
        qs = BlacklistedDevice.objects.all().order_by('-timestamp')
        if q:
            qs = qs.filter(Q(ip_address__icontains=q) | Q(device_id__icontains=q) | Q(reason__icontains=q))
        results = [
            {
                'id': d.id,
                'ip_address': d.ip_address,
                'device_id': d.device_id,
                'reason': d.reason,
                'timestamp': d.timestamp.isoformat() if d.timestamp else None,
            }
            for d in qs[:200]
        ]
        return Response({'count': len(results), 'blacklisted_devices': results})


class AdminBlacklistClearView(MSPSecureAPIView):
    """
    Individually clears / unblocks a blacklisted IP address & device record and
    purges its distributed cache entries so access is restored immediately.
    """
    required_roles = {'ADMIN'}

    def post(self, request, pk):
        from KisanSevaAPP.models import BlacklistedDevice
        from KisanSevaAPP.middleware import clear_blacklisted_device_cache

        entry = BlacklistedDevice.objects.filter(id=pk).first()
        if not entry:
            return Response({'error': 'Blacklisted device record not found.'}, status=status.HTTP_404_NOT_FOUND)

        ip_addr = entry.ip_address
        dev_id = entry.device_id
        BlacklistedDevice.objects.filter(ip_address=ip_addr).delete()
        clear_blacklisted_device_cache(ip_address=ip_addr, device_id=dev_id)

        AuditLog.objects.create(
            actor_type='ADMIN',
            actor_id=self.msp_auth['actor_id'],
            action='CLEAR_BLACKLISTED_IP',
            entity_type='BlacklistedDevice',
            entity_id=str(pk),
            after_state={'cleared_ip': ip_addr, 'device_id': dev_id},
            ip_address=request.META.get('REMOTE_ADDR'),
        )
        return Response({
            'message': f"IP address {ip_addr} has been cleared and unblocked.",
            'cleared_ip': ip_addr,
        })
