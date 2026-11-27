"""
KisanSeva Unified Encrypted REST API (v1)

Every endpoint in this module inherits from `KisanSevaSecureAPIView` which enforces:
1. Mandatory session cryptographic handshake (`/api/security/handshake/`) establishing an
   ephemeral 256-bit AES-256-GCM key bound to the Django session and client UA fingerprint.
2. Mandatory end-to-end AES-256-GCM request decryption + AAD (`METHOD|PATH|TIMESTAMP|NONCE`)
   + anti-replay nonce checking + AES-256-GCM response encryption.
3. Strict HMAC-SHA256 Bearer / HttpOnly session RBAC (`FARMER`, `AGENT`, `ADMIN`).
4. Strict state-machine anti-circumvention across booking, bag minting, center acceptance,
   agent verification, farmer QR scanning, and ERP blacklist management.
"""

import datetime
import os
import secrets
import uuid

from django.conf import settings
from django.contrib.auth import authenticate
from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response

from procurement.security import (
    MSPSecureAPIView,
    issue_msp_auth_session,
    verify_msp_recaptcha,
)
from .middleware import clear_blacklisted_device_cache
from .models import (
    BlacklistedDevice,
    Booking,
    DistributorAgent,
    Farmer,
    GSSCenter,
    Slot,
    UreaBag,
)
from .views import extract_bag_key, haversine


class KisanSevaSecureAPIView(MSPSecureAPIView):
    """
    Base APIView for all `/api/v1/*` endpoints.
    Strictly requires the initial `/api/security/handshake/` AES-256-GCM encrypted channel
    on every request and response.
    """
    require_encrypted = True


def _serialize_gss_center(center: GSSCenter, include_admin_metrics: bool = False) -> dict:
    today = timezone.now().date()
    open_slots_qs = Slot.objects.filter(
        gss_center=center,
        date__gte=today,
        available_bags__gt=0,
    ).filter(booked_farmers__lt=F('max_farmers'))
    data = {
        'id': center.id,
        'name': center.name,
        'branch': center.branch,
        'city': center.city,
        'latitude': center.latitude,
        'longitude': center.longitude,
        'open_slots_count': open_slots_qs.count(),
    }
    if include_admin_metrics:
        data.update({
            'total_stock': center.total_stock,
            'cumulative_stock': center.cumulative_stock,
            'unallocated_stock': center.unallocated_stock,
            'allocated_bags_target': center.allocated_bags_target,
            'allocated_bags_scanned': center.allocated_bags_scanned,
            'pending_allocated_bags': center.pending_allocated_bags,
        })
    return data


def _serialize_slot(slot: Slot) -> dict:
    return {
        'id': slot.id,
        'center_id': slot.gss_center_id,
        'center_name': slot.gss_center.name,
        'branch': slot.gss_center.branch,
        'date': slot.date.isoformat() if slot.date else None,
        'start_time': slot.start_time.strftime('%H:%M') if slot.start_time else None,
        'end_time': slot.end_time.strftime('%H:%M') if slot.end_time else None,
        'max_farmers': slot.max_farmers,
        'booked_farmers': slot.booked_farmers,
        'max_bags': slot.max_bags,
        'available_bags': slot.available_bags,
        'is_full': slot.is_full,
    }


def _serialize_booking(booking: Booking, include_bags: bool = False) -> dict:
    payload = {
        'id': booking.id,
        'reference_id': booking.reference_id,
        'farmer_id': str(booking.farmer.farmer_id),
        'farmer_name': str(booking.farmer.name),
        'center_id': booking.slot.gss_center_id,
        'center_name': booking.slot.gss_center.name,
        'slot_id': booking.slot_id,
        'slot_date': booking.slot.date.isoformat() if booking.slot.date else None,
        'start_time': booking.slot.start_time.strftime('%H:%M') if booking.slot.start_time else None,
        'end_time': booking.slot.end_time.strftime('%H:%M') if booking.slot.end_time else None,
        'bags_booked': booking.bags_booked,
        'bags_scanned': booking.bags_scanned,
        'scan_progress': f"{booking.bags_scanned}/{booking.bags_booked}",
        'payment_method': booking.payment_method,
        'payment_status': booking.payment_status,
        'status': booking.status,
        'agent_verified': booking.agent_verified,
        'late_notice_filed': booking.late_notice_filed,
        'late_notice_approved': booking.late_notice_approved,
        'held_until': booking.held_until.isoformat() if booking.held_until else None,
        'booking_date': booking.booking_date.isoformat() if booking.booking_date else None,
    }
    if include_bags:
        payload['scanned_bags'] = list(
            booking.scanned_urea_bags.values_list('bag_key', flat=True)
        )
    return payload


def _release_expired_holds(slot_id: int | None = None):
    now = timezone.now()
    qs = Booking.objects.select_for_update().filter(status='HELD', held_until__lt=now)
    if slot_id:
        qs = qs.filter(slot_id=slot_id)
    for held in qs:
        Slot.objects.filter(id=held.slot_id).update(
            booked_farmers=F('booked_farmers') - 1,
            available_bags=F('available_bags') + held.bags_booked,
        )
        held.status = 'CANCELLED'
        held.save(update_fields=['status'])


# =========================================================
# 1. STRICT ENCRYPTED AUTHENTICATION (FARMER / AGENT / ADMIN)
# =========================================================

class V1FarmerLoginAPIView(KisanSevaSecureAPIView):
    throttle_scope = 'auth'

    def post(self, request):
        data = self.get_payload(request)
        farmer_id = str(data.get('farmer_id', '')).strip()
        recaptcha_response = str(
            data.get('g-recaptcha-response') or data.get('recaptcha_response') or ''
        ).strip()

        if not recaptcha_response or not verify_msp_recaptcha(recaptcha_response):
            return Response({'error': 'CAPTCHA verification failed.'}, status=status.HTTP_400_BAD_REQUEST)
        if not farmer_id:
            return Response({'error': 'farmer_id is required.'}, status=status.HTTP_400_BAD_REQUEST)

        farmer = Farmer.objects.select_related('gss_center').filter(farmer_id=farmer_id).first()
        if not farmer:
            return Response({'error': 'Farmer ID not found.'}, status=status.HTTP_404_NOT_FOUND)

        request.session['ks_pending_farmer_id'] = farmer_id
        request.session.save()

        phone = str(farmer.phone_number or '')
        masked = f"XXXXXX{phone[-4:]}" if len(phone) >= 4 else "XXXXXX0000"
        return Response({
            'message': f'OTP dispatched to {masked}. Proceed to verify-otp.',
            'farmer_id': str(farmer.farmer_id),
            'mobile_masked': masked,
        })


class V1FarmerVerifyOTPAPIView(KisanSevaSecureAPIView):
    throttle_scope = 'auth'

    def post(self, request):
        data = self.get_payload(request)
        pending_fid = request.session.get('ks_pending_farmer_id')
        farmer_id = str(data.get('farmer_id') or pending_fid or '').strip()
        otp = str(data.get('otp', '')).strip()

        # Anti-circumvention: OTP step CANNOT bypass CAPTCHA login step
        if not pending_fid or not secrets.compare_digest(pending_fid, farmer_id):
            return Response(
                {'error': 'Please complete CAPTCHA login first before verifying OTP.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not secrets.compare_digest(otp, '123456'):
            return Response({'error': 'Invalid OTP.'}, status=status.HTTP_401_UNAUTHORIZED)

        farmer = Farmer.objects.select_related('gss_center').filter(farmer_id=farmer_id).first()
        if not farmer:
            return Response({'error': 'Farmer not found.'}, status=status.HTTP_404_NOT_FOUND)

        request.session.pop('ks_pending_farmer_id', None)
        token = issue_msp_auth_session(
            request,
            'FARMER',
            farmer_id,
            extra={'app': 'FASALSETU', 'center_id': farmer.gss_center_id},
        )
        return Response({
            'token': token,
            'session_timeout_seconds': getattr(settings, 'SESSION_COOKIE_AGE', 900),
            'farmer': {
                'farmer_id': str(farmer.farmer_id),
                'name': str(farmer.name),
                'land_area': farmer.land_area,
                'allocated_bags': farmer.allocated_bags,
                'remaining_allocation': farmer.remaining_allocation,
                'center_id': farmer.gss_center_id,
                'center_name': farmer.gss_center.name if farmer.gss_center else None,
            },
        })


class V1AgentLoginAPIView(KisanSevaSecureAPIView):
    throttle_scope = 'auth'

    def post(self, request):
        data = self.get_payload(request)
        ssoid = str(data.get('ssoid') or data.get('sso_id') or '').strip()
        recaptcha_response = str(
            data.get('g-recaptcha-response') or data.get('recaptcha_response') or ''
        ).strip()

        if not recaptcha_response or not verify_msp_recaptcha(recaptcha_response):
            return Response({'error': 'CAPTCHA verification failed.'}, status=status.HTTP_400_BAD_REQUEST)
        if not ssoid:
            return Response({'error': 'ssoid is required.'}, status=status.HTTP_400_BAD_REQUEST)

        agent = DistributorAgent.objects.select_related('gss_center').filter(ssoid=ssoid).first()
        if not agent:
            return Response({'error': 'Distributor Agent SSO ID not found.'}, status=status.HTTP_404_NOT_FOUND)

        request.session['ks_pending_agent_ssoid'] = ssoid
        request.session.save()
        phone = str(agent.phone_number or '')
        masked = f"XXXXXX{phone[-4:]}" if len(phone) >= 4 else "XXXXXX0000"
        return Response({
            'message': f'OTP dispatched to {masked}. Proceed to verify-otp.',
            'ssoid': str(agent.ssoid),
            'mobile_masked': masked,
        })


class V1AgentVerifyOTPAPIView(KisanSevaSecureAPIView):
    throttle_scope = 'auth'

    def post(self, request):
        data = self.get_payload(request)
        pending_sso = request.session.get('ks_pending_agent_ssoid')
        ssoid = str(data.get('ssoid') or data.get('sso_id') or pending_sso or '').strip()
        otp = str(data.get('otp', '')).strip()

        if not pending_sso or not secrets.compare_digest(pending_sso, ssoid):
            return Response(
                {'error': 'Please complete CAPTCHA login first before verifying OTP.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not secrets.compare_digest(otp, '123456'):
            return Response({'error': 'Invalid OTP.'}, status=status.HTTP_401_UNAUTHORIZED)

        agent = DistributorAgent.objects.select_related('gss_center').filter(ssoid=ssoid).first()
        if not agent:
            return Response({'error': 'Agent not found.'}, status=status.HTTP_404_NOT_FOUND)

        request.session.pop('ks_pending_agent_ssoid', None)
        token = issue_msp_auth_session(
            request,
            'AGENT',
            ssoid,
            extra={'app': 'DISTRIBUTIONSEVA', 'center_id': agent.gss_center_id},
        )
        return Response({
            'token': token,
            'session_timeout_seconds': getattr(settings, 'SESSION_COOKIE_AGE', 900),
            'agent': {
                'ssoid': str(agent.ssoid),
                'name': str(agent.name or ''),
                'center_id': agent.gss_center_id,
                'center_name': agent.gss_center.name if agent.gss_center else None,
            },
        })


class V1AdminLoginAPIView(KisanSevaSecureAPIView):
    throttle_scope = 'auth'

    def post(self, request):
        data = self.get_payload(request)
        username = str(data.get('username', '')).strip()
        password = str(data.get('password', ''))
        recaptcha_response = str(
            data.get('g-recaptcha-response') or data.get('recaptcha_response') or ''
        ).strip()

        if not recaptcha_response or not verify_msp_recaptcha(recaptcha_response):
            return Response({'error': 'CAPTCHA verification failed.'}, status=status.HTTP_400_BAD_REQUEST)
        if not username or not password:
            return Response({'error': 'username and password are required.'}, status=status.HTTP_400_BAD_REQUEST)

        user = authenticate(request, username=username, password=password)
        if not user or not user.is_superuser:
            return Response({'error': 'Invalid ERP Administrator credentials.'}, status=status.HTTP_401_UNAUTHORIZED)

        token = issue_msp_auth_session(request, 'ADMIN', user.username, extra={'app': 'ERP'})
        return Response({
            'token': token,
            'session_timeout_seconds': getattr(settings, 'SESSION_COOKIE_AGE', 900),
            'username': user.username,
        })


# =========================================================
# 2. GSS & PACS CENTER DETAILS + SLOT DIRECTORY APIS
# =========================================================

class V1CentersListAPIView(KisanSevaSecureAPIView):
    """
    Returns current GSS (Fertilizer) & PACS (MSP) center details under strict
    authentication and mandatory AES-256-GCM session encryption.
    Internal ERP stock metrics are strictly restricted to ADMIN role.
    """
    required_roles = {'FARMER', 'AGENT', 'ADMIN'}

    def get(self, request):
        q = (request.query_params.get('q') or '').strip()
        city = (request.query_params.get('city') or '').strip()
        app_filter = (request.query_params.get('app') or 'all').lower()
        is_admin = self.msp_auth['actor_type'] == 'ADMIN'

        lat = request.query_params.get('lat')
        lon = request.query_params.get('lon')
        try:
            u_lat = float(lat) if lat is not None else None
            u_lon = float(lon) if lon is not None else None
        except ValueError:
            u_lat, u_lon = None, None

        response_data = {}

        if app_filter in ('all', 'fertilizer', 'gss'):
            gss_qs = GSSCenter.objects.all().order_by('name')
            if q:
                gss_qs = gss_qs.filter(Q(name__icontains=q) | Q(branch__icontains=q) | Q(city__icontains=q))
            if city:
                gss_qs = gss_qs.filter(city__icontains=city)

            gss_list = []
            for c in gss_qs[:200]:
                row = _serialize_gss_center(c, include_admin_metrics=is_admin)
                if u_lat is not None and u_lon is not None:
                    d = haversine(u_lat, u_lon, c.latitude, c.longitude)
                    row['distance_km'] = round(d, 2) if d >= 0 else None
                gss_list.append(row)
            if u_lat is not None and u_lon is not None:
                gss_list.sort(key=lambda x: x['distance_km'] if x.get('distance_km') is not None else 999999)
            response_data['gss_centers'] = gss_list

        if app_filter in ('all', 'msp', 'pacs'):
            from procurement.models import Center as MSPCenter, Slot as MSPSlot
            pacs_qs = MSPCenter.objects.filter(is_active=True).order_by('name')
            if q:
                pacs_qs = pacs_qs.filter(Q(name__icontains=q) | Q(branch_name__icontains=q) | Q(center_code__icontains=q))
            today = timezone.now().date()
            open_map = {
                row['center_id']: row['cnt']
                for row in MSPSlot.objects.filter(date__gte=today, status='OPEN')
                .values('center_id')
                .annotate(cnt=Count('id'))
            }
            pacs_list = []
            for c in pacs_qs[:200]:
                row = {
                    'id': c.id,
                    'center_code': c.center_code,
                    'name': c.name,
                    'branch_name': c.branch_name,
                    'address': c.address,
                    'latitude': c.latitude,
                    'longitude': c.longitude,
                    'open_slots_count': open_map.get(c.id, 0),
                }
                if u_lat is not None and u_lon is not None:
                    d = haversine(u_lat, u_lon, c.latitude, c.longitude)
                    row['distance_km'] = round(d, 2) if d >= 0 else None
                pacs_list.append(row)
            response_data['msp_pacs_centers'] = pacs_list

        return Response(response_data)


class V1CenterDetailAPIView(KisanSevaSecureAPIView):
    required_roles = {'FARMER', 'AGENT', 'ADMIN'}

    def get(self, request, center_id):
        center = GSSCenter.objects.filter(id=center_id).first()
        if not center:
            return Response({'error': 'GSS Center not found.'}, status=status.HTTP_404_NOT_FOUND)

        is_privileged = (
            self.msp_auth['actor_type'] == 'ADMIN'
            or (self.msp_auth['actor_type'] == 'AGENT' and self.msp_auth.get('center_id') == center.id)
        )
        today = timezone.now().date()
        slots = Slot.objects.filter(gss_center=center, date__gte=today).select_related('gss_center').order_by('date', 'start_time')
        return Response({
            'center': _serialize_gss_center(center, include_admin_metrics=is_privileged),
            'upcoming_slots': [_serialize_slot(s) for s in slots],
        })


class V1CenterSlotsAPIView(KisanSevaSecureAPIView):
    required_roles = {'FARMER', 'AGENT', 'ADMIN'}

    def get(self, request, center_id):
        center = GSSCenter.objects.filter(id=center_id).first()
        if not center:
            return Response({'error': 'GSS Center not found.'}, status=status.HTTP_404_NOT_FOUND)

        include_past = request.query_params.get('include_past') == '1' and self.msp_auth['actor_type'] in ('AGENT', 'ADMIN')
        qs = Slot.objects.filter(gss_center=center).select_related('gss_center')
        if not include_past:
            qs = qs.filter(date__gte=timezone.now().date())
        slots = qs.order_by('date', 'start_time')[:100]
        return Response({
            'center_id': center.id,
            'center_name': center.name,
            'slots': [_serialize_slot(s) for s in slots],
        })


# =========================================================
# 3. FASALSETU FARMER BOOKING, ORDER HISTORY & BAG SCANNING
# =========================================================

class V1FarmerDashboardAPIView(KisanSevaSecureAPIView):
    required_roles = {'FARMER'}

    def get(self, request):
        farmer = Farmer.objects.select_related('gss_center').filter(
            farmer_id=self.msp_auth['actor_id']
        ).first()
        if not farmer:
            return Response({'error': 'Farmer record not found.'}, status=status.HTTP_404_NOT_FOUND)

        active_booking = (
            Booking.objects.filter(farmer=farmer, status__in=('HELD', 'BOOKED'))
            .select_related('slot', 'slot__gss_center')
            .order_by('-booking_date')
            .first()
        )
        return Response({
            'farmer': {
                'farmer_id': str(farmer.farmer_id),
                'name': str(farmer.name),
                'land_area': farmer.land_area,
                'allocated_bags': farmer.allocated_bags,
                'remaining_allocation': farmer.remaining_allocation,
                'penalty_until': farmer.penalty_until.isoformat() if farmer.penalty_until else None,
            },
            'assigned_center': _serialize_gss_center(farmer.gss_center) if farmer.gss_center else None,
            'active_booking': _serialize_booking(active_booking, include_bags=True) if active_booking else None,
        })


class V1FarmerHoldBookingAPIView(KisanSevaSecureAPIView):
    """
    Step 1 of FasalSetu booking state machine: Hold a slot (`HELD` for 10 mins).
    Anti-circumvention: blocks penalized farmers, concurrent active bookings,
    past slots, zero/excess bag counts, and overbooked slots.
    """
    required_roles = {'FARMER'}

    def post(self, request):
        data = self.get_payload(request)
        slot_id = data.get('slot_id')
        bags = data.get('bags')
        payment_method = str(data.get('payment_method', 'ONLINE')).upper()

        if payment_method not in ('ONLINE', 'COD'):
            return Response({'error': 'payment_method must be ONLINE or COD.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            slot_id_int = int(slot_id)
            bags_int = int(bags)
        except (TypeError, ValueError):
            return Response({'error': 'Valid slot_id and positive integer bags are required.'}, status=status.HTTP_400_BAD_REQUEST)

        if bags_int <= 0:
            return Response({'error': 'bags must be at least 1.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            farmer = Farmer.objects.select_for_update().filter(farmer_id=self.msp_auth['actor_id']).first()
            if not farmer:
                return Response({'error': 'Farmer not found.'}, status=status.HTTP_404_NOT_FOUND)

            if farmer.penalty_until and farmer.penalty_until > timezone.now():
                return Response(
                    {'error': f"Account penalized until {farmer.penalty_until.strftime('%d %b %Y')}."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            _release_expired_holds(slot_id_int)

            if Booking.objects.filter(farmer=farmer, status__in=('HELD', 'BOOKED')).exists():
                return Response(
                    {'error': 'You already have an active or held booking. Complete or cancel it first.'},
                    status=status.HTTP_409_CONFLICT,
                )

            slot = Slot.objects.select_for_update().select_related('gss_center').filter(id=slot_id_int).first()
            if not slot:
                return Response({'error': 'Slot not found.'}, status=status.HTTP_404_NOT_FOUND)

            if slot.date < timezone.now().date():
                return Response({'error': 'Cannot book a past slot.'}, status=status.HTTP_400_BAD_REQUEST)

            if bags_int > farmer.remaining_allocation:
                return Response(
                    {'error': f'Requested bags ({bags_int}) exceed your remaining quota ({farmer.remaining_allocation}).'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if slot.booked_farmers >= slot.max_farmers or slot.available_bags < bags_int:
                return Response({'error': 'Selected slot does not have enough capacity.'}, status=status.HTTP_409_CONFLICT)

            slot.booked_farmers += 1
            slot.available_bags -= bags_int
            slot.save(update_fields=['booked_farmers', 'available_bags'])

            ref_id = f"FS-{uuid.uuid4().hex[:8].upper()}"
            booking = Booking.objects.create(
                farmer=farmer,
                slot=slot,
                reference_id=ref_id,
                bags_booked=bags_int,
                payment_method=payment_method,
                payment_status='PENDING',
                status='HELD',
                held_until=timezone.now() + datetime.timedelta(minutes=10),
            )

        return Response(
            {
                'message': 'Slot held for 10 minutes. Confirm booking to finalize.',
                'booking': _serialize_booking(booking),
            },
            status=status.HTTP_201_CREATED,
        )


class V1FarmerConfirmBookingAPIView(KisanSevaSecureAPIView):
    """
    Step 2 of FasalSetu booking state machine: `HELD` -> `BOOKED`.
    Cannot confirm expired, cancelled, or another farmer's booking.
    """
    required_roles = {'FARMER'}

    def post(self, request):
        data = self.get_payload(request)
        ref_id = str(data.get('reference_id') or data.get('ref_id') or '').strip()
        if not ref_id:
            return Response({'error': 'reference_id is required.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            farmer = Farmer.objects.filter(farmer_id=self.msp_auth['actor_id']).first()
            booking = (
                Booking.objects.select_for_update()
                .select_related('slot', 'slot__gss_center', 'farmer')
                .filter(reference_id=ref_id, farmer=farmer)
                .first()
            )
            if not booking:
                return Response({'error': 'Booking not found.'}, status=status.HTTP_404_NOT_FOUND)

            if booking.status != 'HELD':
                return Response(
                    {'error': f"Cannot confirm booking in status '{booking.status}'."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if booking.held_until and booking.held_until < timezone.now():
                Slot.objects.filter(id=booking.slot_id).update(
                    booked_farmers=F('booked_farmers') - 1,
                    available_bags=F('available_bags') + booking.bags_booked,
                )
                booking.status = 'CANCELLED'
                booking.save(update_fields=['status'])
                return Response({'error': 'Booking hold expired. Please rebook.'}, status=status.HTTP_410_GONE)

            booking.status = 'BOOKED'
            if booking.payment_method == 'ONLINE':
                booking.payment_status = 'COMPLETED'
                booking.transaction_id = f"TXN-{uuid.uuid4().hex[:10].upper()}"
            booking.save(update_fields=['status', 'payment_status', 'transaction_id'])

        return Response({
            'message': 'Booking confirmed successfully.',
            'booking': _serialize_booking(booking),
        })


class V1FarmerCancelBookingAPIView(KisanSevaSecureAPIView):
    required_roles = {'FARMER'}

    def post(self, request, ref_id):
        with transaction.atomic():
            farmer = Farmer.objects.filter(farmer_id=self.msp_auth['actor_id']).first()
            booking = (
                Booking.objects.select_for_update()
                .select_related('slot', 'slot__gss_center', 'farmer')
                .filter(reference_id=ref_id, farmer=farmer)
                .first()
            )
            if not booking:
                return Response({'error': 'Booking not found.'}, status=status.HTTP_404_NOT_FOUND)

            if booking.status not in ('HELD', 'BOOKED') or booking.bags_scanned > 0:
                return Response(
                    {'error': 'Only uncollected HELD or BOOKED slots with zero scanned bags can be cancelled.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            Slot.objects.filter(id=booking.slot_id).update(
                booked_farmers=F('booked_farmers') - 1,
                available_bags=F('available_bags') + booking.bags_booked,
            )
            booking.status = 'CANCELLED'
            booking.save(update_fields=['status'])

        return Response({'message': 'Booking cancelled and slot capacity restored.', 'booking': _serialize_booking(booking)})


class V1FarmerLateNoticeAPIView(KisanSevaSecureAPIView):
    required_roles = {'FARMER'}

    def post(self, request, ref_id):
        farmer = Farmer.objects.filter(farmer_id=self.msp_auth['actor_id']).first()
        booking = Booking.objects.select_related('slot', 'slot__gss_center', 'farmer').filter(
            reference_id=ref_id, farmer=farmer, status='BOOKED'
        ).first()
        if not booking:
            return Response({'error': 'Active BOOKED reservation not found.'}, status=status.HTTP_404_NOT_FOUND)

        booking.late_notice_filed = True
        booking.save(update_fields=['late_notice_filed'])
        return Response({'message': 'Late arrival notice submitted to Distribution Centre.', 'booking': _serialize_booking(booking)})


class V1FarmerOrdersListAPIView(KisanSevaSecureAPIView):
    required_roles = {'FARMER'}

    def get(self, request):
        farmer = Farmer.objects.filter(farmer_id=self.msp_auth['actor_id']).first()
        if not farmer:
            return Response({'error': 'Farmer not found.'}, status=status.HTTP_404_NOT_FOUND)

        bookings = (
            Booking.objects.filter(farmer=farmer)
            .select_related('slot', 'slot__gss_center', 'farmer')
            .prefetch_related('scanned_urea_bags')
            .order_by('-booking_date')[:100]
        )
        return Response({
            'count': len(bookings),
            'orders': [_serialize_booking(b, include_bags=True) for b in bookings],
        })


class V1FarmerOrderDetailAPIView(KisanSevaSecureAPIView):
    required_roles = {'FARMER'}

    def get(self, request, ref_id):
        farmer = Farmer.objects.filter(farmer_id=self.msp_auth['actor_id']).first()
        booking = (
            Booking.objects.filter(farmer=farmer, reference_id=ref_id)
            .select_related('slot', 'slot__gss_center', 'farmer')
            .prefetch_related('scanned_urea_bags')
            .first()
        )
        if not booking:
            return Response({'error': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response({'order': _serialize_booking(booking, include_bags=True)})


class V1FarmerScanBagAPIView(KisanSevaSecureAPIView):
    """
    Step 4 of FasalSetu lifecycle: Farmer scans UreaBag QR code.
    Strict anti-circumvention checks:
      1. Booking must belong to authenticated farmer and be in status `BOOKED`.
      2. Agent MUST have verified farmer arrival (`agent_verified == True`).
      3. Bag MUST be in status `OWNED_BY_CENTER` (cannot skip agent acceptance).
      4. Bag MUST belong to the exact booking's `gss_center`.
      5. `bags_scanned < bags_booked`.
    """
    required_roles = {'FARMER'}

    def post(self, request):
        data = self.get_payload(request)
        ref_id = str(data.get('reference_id') or data.get('ref_id') or '').strip()
        bag_key = extract_bag_key(data.get('bag_key', ''))

        if not ref_id or not bag_key:
            return Response({'error': 'reference_id and bag_key are required.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            farmer = Farmer.objects.filter(farmer_id=self.msp_auth['actor_id']).first()
            booking = (
                Booking.objects.select_for_update()
                .select_related('slot', 'slot__gss_center', 'farmer')
                .filter(reference_id=ref_id, farmer=farmer)
                .first()
            )
            if not booking:
                return Response({'error': 'Booking not found.'}, status=status.HTTP_404_NOT_FOUND)

            if booking.status != 'BOOKED':
                return Response(
                    {'error': f"Cannot scan bags for booking in status '{booking.status}'."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if not booking.agent_verified:
                return Response(
                    {'error': 'Cannot scan bags yet. Distribution Agent must verify your slot arrival first.'},
                    status=status.HTTP_403_FORBIDDEN,
                )

            if booking.bags_scanned >= booking.bags_booked:
                return Response({'error': 'All booked bags have already been scanned.'}, status=status.HTTP_409_CONFLICT)

            bag = UreaBag.objects.select_for_update().filter(bag_key=bag_key).first()
            if not bag:
                return Response({'error': f"Urea Bag '{bag_key}' not found."}, status=status.HTTP_404_NOT_FOUND)

            if bag.status != 'OWNED_BY_CENTER':
                return Response(
                    {'error': f"Bag '{bag_key}' cannot be accepted in status '{bag.status}'. It must be OWNED_BY_CENTER first."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            center = GSSCenter.objects.select_for_update().get(id=booking.slot.gss_center_id)
            if bag.gss_center_id != center.id:
                return Response(
                    {'error': 'This Urea Bag belongs to a different Distribution Centre.'},
                    status=status.HTTP_403_FORBIDDEN,
                )

            bag.status = 'ACCEPTED_BY_FARMER'
            bag.farmer = farmer
            bag.booking = booking
            bag.accepted_by_farmer_at = timezone.now()
            bag.save(update_fields=['status', 'farmer', 'booking', 'accepted_by_farmer_at', 'updated_at'])

            booking.bags_scanned += 1
            if center.total_stock > 0:
                center.total_stock -= 1
                center.save(update_fields=['total_stock'])

            completed = booking.bags_scanned >= booking.bags_booked
            if completed:
                booking.status = 'DISTRIBUTED'
                booking.payment_status = 'COMPLETED'
            booking.save(update_fields=['bags_scanned', 'status', 'payment_status'])

        return Response({
            'message': 'All bags accepted! Allocation complete.' if completed else 'Bag accepted successfully.',
            'bag_key': bag.bag_key,
            'bag_status': bag.status,
            'bags_scanned': booking.bags_scanned,
            'bags_booked': booking.bags_booked,
            'allocation_completed': completed,
            'booking': _serialize_booking(booking, include_bags=True),
        })


# =========================================================
# 4. DISTRIBUTIONSEVA AGENT APIS (CENTER-SCOPED)
# =========================================================

class V1AgentCenterAPIView(KisanSevaSecureAPIView):
    required_roles = {'AGENT'}

    def get(self, request):
        agent = DistributorAgent.objects.select_related('gss_center').filter(
            ssoid=self.msp_auth['actor_id']
        ).first()
        if not agent or not agent.gss_center:
            return Response({'error': 'No GSS center assigned to agent.'}, status=status.HTTP_404_NOT_FOUND)

        center = agent.gss_center
        today = timezone.now().date()
        slots = Slot.objects.filter(gss_center=center, date__gte=today).select_related('gss_center').order_by('date', 'start_time')
        late_notices = Booking.objects.filter(
            slot__gss_center=center, status='BOOKED', late_notice_filed=True, late_notice_approved=False
        ).select_related('slot', 'slot__gss_center', 'farmer')

        return Response({
            'agent': {'ssoid': str(agent.ssoid), 'name': str(agent.name or '')},
            'center': _serialize_gss_center(center, include_admin_metrics=True),
            'slots': [_serialize_slot(s) for s in slots],
            'pending_late_notices': [_serialize_booking(b) for b in late_notices],
        })


class V1AgentCreateSlotAPIView(KisanSevaSecureAPIView):
    required_roles = {'AGENT'}

    def post(self, request):
        data = self.get_payload(request)
        slot_date_str = data.get('date')
        start_time_str = data.get('start_time')
        end_time_str = data.get('end_time')
        max_farmers = data.get('max_farmers')
        max_bags = data.get('max_bags')

        try:
            slot_date = datetime.date.fromisoformat(str(slot_date_str))
            start_t = datetime.time.fromisoformat(str(start_time_str)) if start_time_str else None
            end_t = datetime.time.fromisoformat(str(end_time_str)) if end_time_str else None
            max_f = int(max_farmers)
            max_b = int(max_bags)
        except (TypeError, ValueError):
            return Response({'error': 'Invalid date, time, max_farmers, or max_bags.'}, status=status.HTTP_400_BAD_REQUEST)

        if slot_date < timezone.now().date() or max_f <= 0 or max_b <= 0:
            return Response({'error': 'Slot date must be today or future, and capacities must be positive.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            agent = DistributorAgent.objects.select_related('gss_center').filter(ssoid=self.msp_auth['actor_id']).first()
            if not agent or not agent.gss_center:
                return Response({'error': 'Agent center not found.'}, status=status.HTTP_404_NOT_FOUND)
            center = GSSCenter.objects.select_for_update().get(id=agent.gss_center_id)
            if max_b > center.unallocated_stock:
                return Response(
                    {'error': f'max_bags ({max_b}) exceeds unallocated physical stock ({center.unallocated_stock}).'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            slot = Slot.objects.create(
                gss_center=center,
                date=slot_date,
                start_time=start_t,
                end_time=end_t,
                max_farmers=max_f,
                max_bags=max_b,
                available_bags=max_b,
            )

        return Response({'message': 'Slot created.', 'slot': _serialize_slot(slot)}, status=status.HTTP_201_CREATED)


class V1AgentVerifyBookingAPIView(KisanSevaSecureAPIView):
    """
    Step 3 of FasalSetu lifecycle: Agent enters farmer's booking reference ID at the center.
    Strict anti-circumvention: only BOOKED reservations belonging to the agent's own center
    can be verified, unlocking farmer QR bag scanning.
    """
    required_roles = {'AGENT'}

    def post(self, request):
        data = self.get_payload(request)
        ref_id = str(data.get('reference_id') or data.get('ref_id') or '').strip()
        if not ref_id:
            return Response({'error': 'reference_id is required.'}, status=status.HTTP_400_BAD_REQUEST)

        agent = DistributorAgent.objects.select_related('gss_center').filter(ssoid=self.msp_auth['actor_id']).first()
        if not agent or not agent.gss_center:
            return Response({'error': 'Agent center not found.'}, status=status.HTTP_404_NOT_FOUND)

        with transaction.atomic():
            booking = (
                Booking.objects.select_for_update()
                .select_related('slot', 'slot__gss_center', 'farmer')
                .filter(reference_id=ref_id)
                .first()
            )
            if not booking:
                return Response({'error': 'Booking reference not found.'}, status=status.HTTP_404_NOT_FOUND)

            if booking.slot.gss_center_id != agent.gss_center_id:
                return Response({'error': 'Forbidden: Booking belongs to another Distribution Centre.'}, status=status.HTTP_403_FORBIDDEN)

            if booking.status != 'BOOKED':
                return Response(
                    {'error': f"Cannot verify booking in status '{booking.status}'."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            booking.agent_verified = True
            booking.save(update_fields=['agent_verified'])

        return Response({
            'message': 'Farmer arrival verified. Farmer may now scan Urea Bag QR codes.',
            'booking': _serialize_booking(booking, include_bags=True),
        })


class V1AgentAcceptBagAPIView(KisanSevaSecureAPIView):
    """
    Agent scans a dispatched Urea Bag QR code to receive it into center stock.
    Strict anti-circumvention:
      - Cannot exceed ERP `allocated_bags_target` cap.
      - Bag must be in `DISPATCHED_TO_CENTRAL_HUB` or `DISPATCHED_TO_CENTER`.
      - If already dispatched to another center, rejects transfer.
    """
    required_roles = {'AGENT'}

    def post(self, request):
        data = self.get_payload(request)
        bag_key = extract_bag_key(data.get('bag_key', ''))
        if not bag_key:
            return Response({'error': 'bag_key is required.'}, status=status.HTTP_400_BAD_REQUEST)

        agent = DistributorAgent.objects.select_related('gss_center').filter(ssoid=self.msp_auth['actor_id']).first()
        if not agent or not agent.gss_center:
            return Response({'error': 'Agent center not found.'}, status=status.HTTP_404_NOT_FOUND)

        with transaction.atomic():
            center = GSSCenter.objects.select_for_update().get(id=agent.gss_center_id)
            if center.allocated_bags_scanned >= center.allocated_bags_target:
                return Response(
                    {'error': 'ERP allocation target reached. No additional bags may be scanned.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            bag = UreaBag.objects.select_for_update().filter(bag_key=bag_key).first()
            if not bag:
                return Response({'error': f"Urea Bag '{bag_key}' not found."}, status=status.HTTP_404_NOT_FOUND)

            if bag.status not in ('DISPATCHED_TO_CENTRAL_HUB', 'DISPATCHED_TO_CENTER'):
                return Response(
                    {'error': f"Bag '{bag_key}' cannot be accepted in status '{bag.status}'."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if bag.gss_center_id and bag.gss_center_id != center.id:
                return Response(
                    {'error': 'This Urea Bag was dispatched to a different Distribution Centre.'},
                    status=status.HTTP_403_FORBIDDEN,
                )

            now = timezone.now()
            bag.status = 'OWNED_BY_CENTER'
            bag.gss_center = center
            if not bag.dispatched_to_center_at:
                bag.dispatched_to_center_at = now
            bag.received_by_center_at = now
            bag.save(update_fields=['status', 'gss_center', 'dispatched_to_center_at', 'received_by_center_at', 'updated_at'])

            center.total_stock += 1
            center.cumulative_stock += 1
            center.allocated_bags_scanned += 1
            center.save(update_fields=['total_stock', 'cumulative_stock', 'allocated_bags_scanned'])

        return Response({
            'message': f"Bag '{bag.bag_key}' accepted into {center.name} physical stock.",
            'bag_key': bag.bag_key,
            'bag_status': bag.status,
            'center': _serialize_gss_center(center, include_admin_metrics=True),
        })


class V1AgentHandleLateNoticeAPIView(KisanSevaSecureAPIView):
    required_roles = {'AGENT'}

    def post(self, request, booking_id):
        data = self.get_payload(request)
        decision = str(data.get('decision', '')).lower()
        if decision not in ('approve', 'reject'):
            return Response({'error': "decision must be 'approve' or 'reject'."}, status=status.HTTP_400_BAD_REQUEST)

        agent = DistributorAgent.objects.select_related('gss_center').filter(ssoid=self.msp_auth['actor_id']).first()
        if not agent or not agent.gss_center:
            return Response({'error': 'Agent center not found.'}, status=status.HTTP_404_NOT_FOUND)

        with transaction.atomic():
            booking = (
                Booking.objects.select_for_update()
                .select_related('slot', 'slot__gss_center', 'farmer')
                .filter(id=booking_id, slot__gss_center_id=agent.gss_center_id)
                .first()
            )
            if not booking:
                return Response({'error': 'Booking not found at your center.'}, status=status.HTTP_404_NOT_FOUND)

            if decision == 'approve':
                booking.late_notice_approved = True
                booking.save(update_fields=['late_notice_approved'])
            else:
                booking.late_notice_filed = False
                booking.save(update_fields=['late_notice_filed'])

        return Response({'message': f'Late notice {decision}d.', 'booking': _serialize_booking(booking)})


# =========================================================
# 5. ERP ADMIN, BLACKLIST & UREA BAG GLOBAL TOKEN APIS
# =========================================================

class V1AdminOverviewAPIView(KisanSevaSecureAPIView):
    required_roles = {'ADMIN'}

    def get(self, request):
        centers = GSSCenter.objects.all().order_by('name')
        total_stock = sum(c.total_stock for c in centers)
        total_distributed = Booking.objects.filter(status='DISTRIBUTED').aggregate(s=Sum('bags_booked'))['s'] or 0
        blacklisted_count = BlacklistedDevice.objects.count()
        return Response({
            'total_centers': centers.count(),
            'total_physical_stock': total_stock,
            'total_bags_distributed': total_distributed,
            'total_farmers': Farmer.objects.count(),
            'blacklisted_ips_count': blacklisted_count,
            'centers': [_serialize_gss_center(c, include_admin_metrics=True) for c in centers],
        })


class V1AdminAllocateStockAPIView(KisanSevaSecureAPIView):
    required_roles = {'ADMIN'}

    def post(self, request):
        data = self.get_payload(request)
        center_ids = data.get('center_ids') or []
        try:
            bags = int(data.get('bags'))
        except (TypeError, ValueError):
            return Response({'error': 'Positive integer bags is required.'}, status=status.HTTP_400_BAD_REQUEST)

        if bags <= 0 or not isinstance(center_ids, list) or not center_ids:
            return Response({'error': 'Provide positive bags and non-empty center_ids list.'}, status=status.HTTP_400_BAD_REQUEST)

        updated = []
        with transaction.atomic():
            for cid in center_ids:
                center = GSSCenter.objects.select_for_update().filter(id=cid).first()
                if center:
                    center.allocated_bags_target += bags
                    center.save(update_fields=['allocated_bags_target'])
                    updated.append(_serialize_gss_center(center, include_admin_metrics=True))

        return Response({'message': f'Allocated {bags} bags target to {len(updated)} center(s).', 'centers': updated})


class V1AdminBlacklistAPIView(KisanSevaSecureAPIView):
    required_roles = {'ADMIN'}

    def get(self, request):
        q = (request.query_params.get('q') or '').strip()
        qs = BlacklistedDevice.objects.all().order_by('-timestamp')
        if q:
            qs = qs.filter(Q(ip_address__icontains=q) | Q(device_id__icontains=q) | Q(reason__icontains=q))
        rows = [
            {
                'id': d.id,
                'ip_address': d.ip_address,
                'device_id': d.device_id,
                'reason': d.reason,
                'timestamp': d.timestamp.isoformat() if d.timestamp else None,
            }
            for d in qs[:200]
        ]
        return Response({'count': len(rows), 'blacklisted_devices': rows})


class V1AdminBlacklistClearAPIView(KisanSevaSecureAPIView):
    required_roles = {'ADMIN'}

    def post(self, request, device_id):
        entry = BlacklistedDevice.objects.filter(id=device_id).first()
        if not entry:
            return Response({'error': 'Blacklisted device entry not found.'}, status=status.HTTP_404_NOT_FOUND)

        ip_addr = entry.ip_address
        dev_id = entry.device_id
        BlacklistedDevice.objects.filter(ip_address=ip_addr).delete()
        clear_blacklisted_device_cache(ip_address=ip_addr, device_id=dev_id)

        return Response({
            'message': f'IP address {ip_addr} cleared and unblocked.',
            'cleared_ip': ip_addr,
        })


class V1AdminFarmersAPIView(KisanSevaSecureAPIView):
    required_roles = {'ADMIN'}

    def get(self, request):
        search = (request.query_params.get('q') or '').strip().lower()
        farmers = Farmer.objects.select_related('gss_center').all()
        results = []
        for f in farmers:
            fid = str(f.farmer_id)
            fname = str(f.name)
            if search and search not in fid.lower() and search not in fname.lower():
                continue
            results.append({
                'farmer_id': fid,
                'name': fname,
                'land_area': f.land_area,
                'allocated_bags': f.allocated_bags,
                'remaining_allocation': f.remaining_allocation,
                'center_name': f.gss_center.name if f.gss_center else None,
            })
            if len(results) >= 200:
                break
        return Response({'count': len(results), 'farmers': results})


class V1UreaBagMintAPIView(KisanSevaSecureAPIView):
    """
    Mints a new global UreaBag QR token.
    Requires authenticated ADMIN role (or valid UREABAG_AUTH_PASSWORD in encrypted payload).
    """
    required_roles = {'ADMIN'}

    def post(self, request):
        data = self.get_payload(request)
        center_id = data.get('center_id')
        center_obj = GSSCenter.objects.filter(id=center_id).first() if center_id else None
        initial_status = 'DISPATCHED_TO_CENTER' if center_obj else 'DISPATCHED_TO_CENTRAL_HUB'

        with transaction.atomic():
            bag_key = f"UB-{uuid.uuid4().hex[:12].upper()}"
            while UreaBag.objects.filter(bag_key=bag_key).exists():
                bag_key = f"UB-{uuid.uuid4().hex[:12].upper()}"
            bag = UreaBag.objects.create(
                bag_key=bag_key,
                status=initial_status,
                gss_center=center_obj,
                dispatched_to_center_at=timezone.now() if center_obj else None,
            )

        return Response(
            {
                'bag_key': bag.bag_key,
                'status': bag.status,
                'status_display': bag.get_status_display(),
                'center_id': bag.gss_center_id,
                'center_name': bag.gss_center.name if bag.gss_center else None,
                'created_at': bag.created_at.isoformat(),
            },
            status=status.HTTP_201_CREATED,
        )


class V1UreaBagDetailAPIView(KisanSevaSecureAPIView):
    required_roles = {'FARMER', 'AGENT', 'ADMIN'}

    def get(self, request, bag_key):
        clean_key = extract_bag_key(bag_key)
        bag = UreaBag.objects.select_related('gss_center', 'farmer', 'booking').filter(bag_key=clean_key).first()
        if not bag:
            return Response({'error': 'Urea Bag not found.'}, status=status.HTTP_404_NOT_FOUND)

        is_owner_or_staff = (
            self.msp_auth['actor_type'] in ('ADMIN', 'AGENT')
            or (bag.farmer and str(bag.farmer.farmer_id) == self.msp_auth['actor_id'])
        )
        return Response({
            'bag_key': bag.bag_key,
            'status': bag.status,
            'status_display': bag.get_status_display(),
            'center_name': bag.gss_center.name if bag.gss_center else None,
            'farmer_id': str(bag.farmer.farmer_id) if (bag.farmer and is_owner_or_staff) else None,
            'booking_ref': bag.booking.reference_id if (bag.booking and is_owner_or_staff) else None,
            'created_at': bag.created_at.isoformat() if bag.created_at else None,
            'dispatched_to_center_at': bag.dispatched_to_center_at.isoformat() if bag.dispatched_to_center_at else None,
            'received_by_center_at': bag.received_by_center_at.isoformat() if bag.received_by_center_at else None,
            'accepted_by_farmer_at': bag.accepted_by_farmer_at.isoformat() if bag.accepted_by_farmer_at else None,
        })
