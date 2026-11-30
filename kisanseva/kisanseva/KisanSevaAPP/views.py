import datetime
import json
import math
import os
import secrets
import urllib.parse
import urllib.request
import uuid

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.db import transaction
from django.db.models import F, Q, Sum
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _

from .i18n import get_supported_languages, load_translations, normalize_lang
from .middleware import clear_blacklisted_device_cache
from .models import BlacklistedDevice, Booking, DistributorAgent, Farmer, GSSCenter, Slot, UreaBag


def haversine(lat1, lon1, lat2, lon2):
    if None in (lat1, lon1, lat2, lon2):
        return -1
    R = 6371.0  # km
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def extract_bag_key(raw_value: str) -> str:
    if not raw_value:
        return ''
    val = str(raw_value).strip()
    if 'key=' in val:
        try:
            parsed = urllib.parse.urlparse(val)
            qs = urllib.parse.parse_qs(parsed.query)
            if 'key' in qs and qs['key']:
                return qs['key'][0].strip()[:64].upper()
        except Exception:
            pass
    return val[:64].upper()


def verify_recaptcha(recaptcha_response: str) -> bool:
    if not recaptcha_response:
        return False
    secret = os.environ.get('RECAPTCHA_SECRET_KEY', '6LeIxAcTAAAAAGG-vFI1TnRWxMZNFuojJ4WifJWe')
    data = urllib.parse.urlencode({
        'secret': secret,
        'response': recaptcha_response,
    }).encode('utf-8')
    try:
        req = urllib.request.Request('https://www.google.com/recaptcha/api/siteverify', data=data)
        with urllib.request.urlopen(req, timeout=5) as response:
            result = json.loads(response.read().decode('utf-8'))
            return bool(result.get('success'))
    except Exception:
        return False


# --- HOME & UNIFIED GATEWAY ---
def home(request):
    return render(request, 'app_selector.html')


def fertilizer_home(request):
    return render(request, 'landing.html')


def language_select(request):
    raw_next = request.GET.get('next', '/fertilizer/')
    if not url_has_allowed_host_and_scheme(
        url=raw_next,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        raw_next = '/fertilizer/'
    return render(request, 'language_select.html', {'next_url': raw_next})


def set_app_language(request):
    """
    Unified language switcher backed by KisanSevaAPP/translations.json.
    Supports any language code defined under `translations.json["languages"]`
    without requiring Django .po/.mo recompilation.
    """
    raw_next = request.POST.get('next') or request.GET.get('next') or '/'
    if not url_has_allowed_host_and_scheme(
        url=raw_next,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        raw_next = '/'

    chosen = normalize_lang(request.POST.get('language') or request.GET.get('language'))
    if chosen not in get_supported_languages():
        chosen = 'en'

    request.session['ks_language'] = chosen
    response = redirect(raw_next)
    response.set_cookie(
        'django_language',
        chosen,
        max_age=365 * 24 * 3600,
        path='/',
        samesite='Lax',
    )
    return response


def api_i18n_translations(request):
    """Returns the master translations.json dictionary for unified multi-app i18n."""
    return JsonResponse(load_translations())


# --- UREA BAG GLOBAL TOKEN SYSTEM (newureabag) ---
def newureabag(request):
    """
    Creates a new Urea Bag in the central database after authenticating with
    temporary password "Auth", generates a QR code, and sends it to the device.
    Also provides QR/key status checking across the 4 bag lifecycle states.
    """
    expected_password = os.environ.get('UREABAG_AUTH_PASSWORD', 'Auth')
    password = request.POST.get('password') if request.method == 'POST' else None

    if password is not None:
        if secrets.compare_digest(str(password), expected_password):
            request.session.cycle_key()
            request.session['ureabag_auth'] = True
        else:
            messages.error(request, _("Authentication failed. Invalid password."))
            return render(request, 'newureabag.html', {'authenticated': False})

    if request.method == 'POST' and request.POST.get('action') == 'logout_auth':
        request.session['ureabag_auth'] = False
        request.session.pop('last_created_bag_key', None)
        return redirect('newureabag')

    authenticated = bool(request.session.get('ureabag_auth'))
    if not authenticated:
        return render(request, 'newureabag.html', {'authenticated': False})

    created_bag = None
    checked_bag = None
    auto_download = False
    action = request.POST.get('action', '')

    if request.method == 'POST':
        if action in ('', 'auth_and_create', 'create'):
            with transaction.atomic():
                bag_key = "UB-" + uuid.uuid4().hex[:12].upper()
                while UreaBag.objects.filter(bag_key=bag_key).exists():
                    bag_key = "UB-" + uuid.uuid4().hex[:12].upper()

                initial_center_id = request.POST.get('center_id')
                initial_status = 'DISPATCHED_TO_CENTRAL_HUB'
                center_obj = None
                dispatched_time = None
                if initial_center_id:
                    center_obj = GSSCenter.objects.filter(id=initial_center_id).first()
                    if center_obj:
                        initial_status = 'DISPATCHED_TO_CENTER'
                        dispatched_time = timezone.now()

                created_bag = UreaBag.objects.create(
                    bag_key=bag_key,
                    status=initial_status,
                    gss_center=center_obj,
                    dispatched_to_center_at=dispatched_time,
                )
            request.session['last_created_bag_key'] = created_bag.bag_key
            auto_download = True

            if request.GET.get('format') == 'json' or 'application/json' in request.headers.get('Accept', ''):
                return JsonResponse({
                    'bag_key': created_bag.bag_key,
                    'status': created_bag.status,
                    'status_display': _(created_bag.get_status_display()),
                    'created_at': created_bag.created_at.isoformat(),
                })

        elif action == 'check_status':
            key_to_check = extract_bag_key(request.POST.get('bag_key', ''))
            if key_to_check:
                checked_bag = UreaBag.objects.filter(bag_key=key_to_check).first()
                if not checked_bag:
                    messages.error(request, _("No Urea Bag found with key '{key}'.").format(key=key_to_check))

        elif action == 'dispatch_bag':
            key_to_dispatch = extract_bag_key(request.POST.get('bag_key', ''))
            target_center_id = request.POST.get('center_id')
            with transaction.atomic():
                bag_obj = UreaBag.objects.select_for_update().filter(bag_key=key_to_dispatch).first()
                if not bag_obj:
                    messages.error(request, _("Urea Bag not found."))
                elif bag_obj.status != 'DISPATCHED_TO_CENTRAL_HUB':
                    messages.error(
                        request,
                        _("Bag {key} is already in status: {status}.").format(
                            key=bag_obj.bag_key, status=_(bag_obj.get_status_display())
                        ),
                    )
                else:
                    center_obj = GSSCenter.objects.filter(id=target_center_id).first() if target_center_id else None
                    bag_obj.status = 'DISPATCHED_TO_CENTER'
                    bag_obj.gss_center = center_obj
                    bag_obj.dispatched_to_center_at = timezone.now()
                    bag_obj.save()
                    checked_bag = bag_obj
                    messages.success(
                        request,
                        _("Bag {key} dispatched to Distribution Centre.").format(key=bag_obj.bag_key),
                    )

    if not created_bag and request.session.get('last_created_bag_key'):
        created_bag = UreaBag.objects.filter(bag_key=request.session['last_created_bag_key']).first()

    check_query = request.GET.get('key') or request.GET.get('check')
    if check_query and not checked_bag:
        checked_bag = UreaBag.objects.filter(bag_key=extract_bag_key(check_query)).first()

    recent_bags = UreaBag.objects.select_related('gss_center', 'farmer', 'booking').order_by('-created_at')[:15]
    centers = GSSCenter.objects.all().order_by('name')

    return render(request, 'newureabag.html', {
        'authenticated': True,
        'created_bag': created_bag,
        'checked_bag': checked_bag,
        'auto_download': auto_download,
        'recent_bags': recent_bags,
        'centers': centers,
    })


def urea_bag_status_api(request):
    """
    Checks a Urea Bag QR key against the central database and returns its current status:
    - Dispatched to a Central Hub
    - Dispatched to a Distribution Centre
    - Owned by a Distribution Centre
    - Accepted by a Farmer
    """
    raw_key = request.GET.get('key') or request.POST.get('bag_key') or ''
    if not raw_key and request.body:
        try:
            body_data = json.loads(request.body.decode('utf-8'))
            raw_key = body_data.get('key') or body_data.get('bag_key') or ''
        except Exception:
            pass

    bag_key = extract_bag_key(raw_key)
    if not bag_key:
        return JsonResponse({'found': False, 'error': _('Please provide a Urea Bag QR key.')}, status=400)

    bag = UreaBag.objects.select_related('gss_center', 'farmer', 'booking').filter(bag_key=bag_key).first()
    if not bag:
        return JsonResponse(
            {'found': False, 'error': _('Urea Bag "{key}" not found in central database.').format(key=bag_key)},
            status=404,
        )

    is_privileged = (
        bool(request.session.get('ureabag_auth'))
        or bool(request.session.get('agent_logged_in'))
        or bool(request.session.get('farmer_logged_in'))
        or (request.user.is_authenticated and request.user.is_superuser)
    )
    raw_fid = str(bag.farmer.farmer_id) if bag.farmer else None
    raw_fname = str(bag.farmer.name) if bag.farmer else None
    masked_fid = (
        raw_fid
        if (not raw_fid or is_privileged)
        else ('*' * max(0, len(raw_fid) - 3) + raw_fid[-3:])
    )
    masked_fname = (
        raw_fname
        if (not raw_fname or is_privileged)
        else (raw_fname[:1] + '***')
    )
    safe_booking_ref = (
        bag.booking.reference_id
        if (bag.booking and is_privileged)
        else None
    )

    return JsonResponse({
        'found': True,
        'bag_key': bag.bag_key,
        'status': bag.status,
        'status_display': _(bag.get_status_display()),
        'gss_center': bag.gss_center.name if bag.gss_center else None,
        'gss_branch': bag.gss_center.branch if bag.gss_center else None,
        'farmer_name': masked_fname,
        'farmer_id': masked_fid,
        'booking_ref': safe_booking_ref,
        'created_at': bag.created_at.strftime('%d %b %Y, %H:%M:%S') if bag.created_at else None,
        'dispatched_to_center_at': bag.dispatched_to_center_at.strftime('%d %b %Y, %H:%M:%S') if bag.dispatched_to_center_at else None,
        'received_by_center_at': bag.received_by_center_at.strftime('%d %b %Y, %H:%M:%S') if bag.received_by_center_at else None,
        'accepted_by_farmer_at': bag.accepted_by_farmer_at.strftime('%d %b %Y, %H:%M:%S') if bag.accepted_by_farmer_at else None,
    })


# --- FASAL SETU (FARMER) ---

def farmer_login(request):
    if request.session.get('farmer_logged_in'):
        return redirect('farmer_dashboard')
    if request.method == 'POST':
        recaptcha_response = request.POST.get('g-recaptcha-response')
        if not recaptcha_response:
            messages.error(request, _("Please complete the CAPTCHA."))
            return render(request, 'fasalsetu/login.html')

        if not verify_recaptcha(recaptcha_response):
            messages.error(request, _("CAPTCHA verification failed. Please try again."))
            return render(request, 'fasalsetu/login.html')

        farmer_id = (request.POST.get('farmer_id') or '').strip()
        farmer = Farmer.objects.filter(farmer_id=farmer_id).first()
        if farmer:
            request.session['farmer_id'] = farmer_id
            return redirect('farmer_otp')
        else:
            messages.error(request, _("Farmer ID not found in database."))
    return render(request, 'fasalsetu/login.html')


def farmer_otp(request):
    if request.session.get('farmer_logged_in'):
        return redirect('farmer_dashboard')
    farmer_id = request.session.get('farmer_id')
    if not farmer_id:
        return redirect('farmer_login')

    if request.method == 'POST':
        otp = (request.POST.get('otp') or '').strip()
        if secrets.compare_digest(otp, '123456'):
            farmer = Farmer.objects.get(farmer_id=farmer_id)
            from django.contrib.sessions.models import Session

            # Check for existing active session
            if farmer.current_session_key and farmer.current_session_key != request.session.session_key:
                active_session = Session.objects.filter(session_key=farmer.current_session_key).first()
                if active_session and active_session.expire_date > timezone.now():
                    request.session['pending_farmer_id'] = farmer_id
                    return redirect('farmer_session_conflict')

            # Rotate session key to prevent Session Fixation (CWE-384)
            request.session.cycle_key()
            request.session['farmer_id'] = farmer_id
            request.session['farmer_logged_in'] = True
            request.session.save()
            farmer.current_session_key = request.session.session_key
            farmer.save()
            return redirect('farmer_dashboard')
        else:
            messages.error(request, _("Invalid OTP. Use 123456"))
    return render(request, 'fasalsetu/otp.html')


def farmer_session_conflict(request):
    pending_farmer_id = request.session.get('pending_farmer_id')
    if not pending_farmer_id:
        return redirect('farmer_login')

    farmer = Farmer.objects.get(farmer_id=pending_farmer_id)

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'kick':
            from django.contrib.sessions.models import Session
            Session.objects.filter(session_key=farmer.current_session_key).delete()

            request.session.cycle_key()
            request.session['farmer_id'] = pending_farmer_id
            request.session['farmer_logged_in'] = True
            request.session.pop('pending_farmer_id', None)
            request.session.save()
            farmer.current_session_key = request.session.session_key
            farmer.save()
            return redirect('farmer_dashboard')
        else:
            request.session.pop('pending_farmer_id', None)
            return redirect('farmer_login')
    return render(request, 'fasalsetu/session_conflict.html', {'farmer': farmer})


def apply_penalties(farmer):
    now = timezone.now()
    bookings = Booking.objects.filter(farmer=farmer, status='BOOKED', late_notice_filed=False)
    for b in bookings:
        if b.slot.end_time:
            slot_end = timezone.make_aware(datetime.datetime.combine(b.slot.date, b.slot.end_time))
            if now > slot_end + datetime.timedelta(hours=1):
                with transaction.atomic():
                    b.status = 'NO_SHOW'
                    b.save()
                    b.slot.available_bags += b.bags_booked
                    b.slot.booked_farmers = max(0, b.slot.booked_farmers - 1)
                    b.slot.save()
                    farmer.penalty_until = (now + datetime.timedelta(days=2)).replace(
                        hour=0, minute=0, second=0, microsecond=0
                    )
                    farmer.save()


def release_expired_holds():
    now = timezone.now()
    expired_holds = Booking.objects.filter(status='HELD', held_until__lt=now)
    for hold in expired_holds:
        with transaction.atomic():
            hold.slot.available_bags += hold.bags_booked
            hold.slot.save()
            hold.delete()


def farmer_dashboard(request):
    release_expired_holds()
    if not request.session.get('farmer_logged_in'):
        return redirect('farmer_login')

    farmer = Farmer.objects.get(farmer_id=request.session['farmer_id'])
    apply_penalties(farmer)

    today = timezone.now().date()
    existing_booking = Booking.objects.filter(farmer=farmer, booking_date__date=today).order_by('-booking_date').first()
    is_penalized = farmer.penalty_until and farmer.penalty_until > timezone.now()

    context = {
        'farmer': farmer,
        'existing_booking': existing_booking,
        'season': _('Kharif') if today.month in [6, 7, 8, 9, 10] else _('Rabi'),
        'is_penalized': is_penalized,
    }
    return render(request, 'fasalsetu/dashboard.html', context)


def farmer_book_slot(request):
    if not request.session.get('farmer_logged_in'):
        return redirect('farmer_login')

    release_expired_holds()
    farmer = Farmer.objects.get(farmer_id=request.session['farmer_id'])
    apply_penalties(farmer)

    if farmer.penalty_until and farmer.penalty_until > timezone.now():
        messages.error(
            request,
            _("You missed a previous slot. You are forbidden from booking slots until ")
            + farmer.penalty_until.strftime("%d %B %Y")
            + ".",
        )
        return redirect('farmer_dashboard')

    if request.method == 'POST':
        slot_id = request.POST.get('slot_id')
        payment_method = request.POST.get('payment_method', 'ONLINE')
        if payment_method not in ('ONLINE', 'COD'):
            payment_method = 'ONLINE'

        try:
            bags_to_book = int(request.POST.get('bags', 1))
        except (ValueError, TypeError):
            messages.error(request, _("Invalid number of bags requested."))
            return redirect('farmer_book_slot')

        if bags_to_book <= 0:
            messages.error(request, _("Number of bags must be at least 1."))
            return redirect('farmer_book_slot')

        if bags_to_book > farmer.remaining_allocation:
            messages.error(
                request,
                _("You can only book up to {remaining} more bags.").format(
                    remaining=farmer.remaining_allocation
                ),
            )
            return redirect('farmer_book_slot')

        with transaction.atomic():
            # Anti-circumvention: prevent simultaneous active HELD/BOOKED bookings
            if Booking.objects.select_for_update().filter(farmer=farmer, status__in=('HELD', 'BOOKED')).exists():
                messages.error(request, _("You already have an active slot booking. Complete or cancel it first."))
                return redirect('farmer_dashboard')

            slot = Slot.objects.select_for_update().filter(id=slot_id).first()
            now_dt = timezone.now()
            slot_is_past = (
                not slot
                or slot.date < now_dt.date()
                or (slot.date == now_dt.date() and slot.end_time and slot.end_time < now_dt.time())
            )
            if slot_is_past or slot.is_full or bags_to_book > slot.available_bags:
                messages.error(request, _("Selected slot does not have enough bags available."))
                return redirect('farmer_book_slot')

            ref_id = "B" + str(uuid.uuid4().hex)[:8].upper()

            booking = Booking.objects.create(
                farmer=farmer,
                slot=slot,
                reference_id=ref_id,
                bags_booked=bags_to_book,
                payment_method=payment_method,
                payment_status='PENDING',
                status='HELD',
                held_until=now_dt + datetime.timedelta(minutes=5),
            )

            slot.available_bags -= booking.bags_booked
            slot.save()

        return redirect('farmer_confirm_booking', ref_id=ref_id)

    now = timezone.now()
    today = now.date()
    current_time = now.time()
    all_slots = Slot.objects.filter(date__gte=today, available_bags__gt=0).select_related('gss_center').order_by('date', 'start_time')
    slots = []
    for s in all_slots:
        if s.date == today and s.end_time and s.end_time < current_time:
            continue
        slots.append(s)

    centers_dict = {}
    for slot in slots:
        cid = slot.gss_center.id
        if cid not in centers_dict:
            centers_dict[cid] = {
                'id': cid,
                'name': slot.gss_center.name,
                'branch': slot.gss_center.branch,
                'distance': haversine(
                    farmer.latitude,
                    farmer.longitude,
                    slot.gss_center.latitude,
                    slot.gss_center.longitude,
                ),
                'slots': [],
            }

        if slot.available_bags > 50:
            color = 'green'
        elif slot.available_bags >= 10:
            color = 'yellow'
        else:
            color = 'red'

        centers_dict[cid]['slots'].append({
            'id': slot.id,
            'date': slot.date.strftime("%d-%m-%Y"),
            'start_time': slot.start_time.strftime("%H:%M") if slot.start_time else "",
            'end_time': slot.end_time.strftime("%H:%M") if slot.end_time else "",
            'available_bags': slot.available_bags,
            'color': color,
        })

    sorted_centers = sorted(centers_dict.values(), key=lambda x: x['distance'])
    # Escape </script> sequences to prevent script-breakout XSS
    centers_json = (
        json.dumps(sorted_centers)
        .replace('<', '\\u003c')
        .replace('>', '\\u003e')
        .replace('&', '\\u0026')
    )

    return render(
        request,
        'fasalsetu/booking.html',
        {'centers_json': centers_json, 'centers_list': sorted_centers, 'farmer': farmer},
    )


def farmer_success(request, ref_id):
    if not request.session.get('farmer_logged_in'):
        return redirect('farmer_login')
    booking = get_object_or_404(Booking, reference_id=ref_id, farmer__farmer_id=request.session['farmer_id'])
    return render(request, 'fasalsetu/success.html', {'booking': booking})


def farmer_confirm_booking(request, ref_id):
    if not request.session.get('farmer_logged_in'):
        return redirect('farmer_login')

    release_expired_holds()
    farmer = Farmer.objects.get(farmer_id=request.session['farmer_id'])
    booking = get_object_or_404(Booking, reference_id=ref_id, farmer=farmer, status='HELD')

    if request.method == 'POST':
        action = request.POST.get('action')
        with transaction.atomic():
            booking = Booking.objects.select_for_update().filter(reference_id=ref_id, farmer=farmer, status='HELD').first()
            if not booking:
                messages.error(request, _("Booking reservation expired or already processed."))
                return redirect('farmer_dashboard')
            slot = Slot.objects.select_for_update().get(pk=booking.slot_id)
            if action == 'confirm':
                if booking.held_until and booking.held_until < timezone.now():
                    slot.available_bags += booking.bags_booked
                    slot.save()
                    booking.delete()
                    messages.error(request, _("Time expired! Your reserved bags have been released."))
                    return redirect('farmer_dashboard')
                booking.status = 'BOOKED'
                booking.held_until = None
                if booking.payment_method == 'ONLINE':
                    booking.transaction_id = "TXN" + str(uuid.uuid4())[:8].upper()
                    booking.payment_status = 'COMPLETED'
                booking.save()
                slot.booked_farmers += 1
                slot.save()
                return redirect('farmer_success', ref_id=ref_id)
            elif action == 'cancel':
                slot.available_bags += booking.bags_booked
                slot.save()
                booking.delete()
                return redirect('farmer_dashboard')

    now = timezone.now()
    if booking.held_until and booking.held_until < now:
        return redirect('farmer_dashboard')

    return render(request, 'fasalsetu/confirm_booking.html', {'booking': booking})


def farmer_bookings(request):
    if not request.session.get('farmer_logged_in'):
        return redirect('farmer_login')

    farmer = Farmer.objects.get(farmer_id=request.session['farmer_id'])
    apply_penalties(farmer)

    bookings = Booking.objects.filter(farmer=farmer).select_related('slot', 'slot__gss_center').order_by('-booking_date')
    now = timezone.now()

    for b in bookings:
        if b.status == 'BOOKED' and b.slot.start_time:
            slot_start = timezone.make_aware(datetime.datetime.combine(b.slot.date, b.slot.start_time))
            b.can_cancel = (slot_start - now).total_seconds() > 3600
            if b.slot.end_time:
                slot_end = timezone.make_aware(datetime.datetime.combine(b.slot.date, b.slot.end_time))
                b.can_file_late = (
                    now >= slot_start
                    and now <= slot_end + datetime.timedelta(hours=1)
                    and not b.late_notice_filed
                )
            else:
                b.can_file_late = now >= slot_start and not b.late_notice_filed
        else:
            b.can_cancel = False
            b.can_file_late = False

    return render(request, 'fasalsetu/bookings.html', {'farmer': farmer, 'bookings': bookings, 'now': now})


def farmer_scan_bags(request, ref_id):
    """
    Farmer view to scan QR codes of individual Urea Bags.
    Only opens after the slot is booked and the farmer has arrived at the distribution centre
    (i.e. booking.agent_verified is True).
    Shows only (No. scanned / No. booked) and displays a splash screen once allocation is done.
    """
    if not request.session.get('farmer_logged_in'):
        return redirect('farmer_login')

    farmer = Farmer.objects.get(farmer_id=request.session['farmer_id'])
    booking = get_object_or_404(Booking, reference_id=ref_id, farmer=farmer)

    if not booking.agent_verified and booking.status != 'DISTRIBUTED':
        messages.error(
            request,
            _("Your slot booking must first be verified by the agent at the Distribution Centre before scanning Urea Bags."),
        )
        return redirect('farmer_success', ref_id=ref_id)

    return render(request, 'fasalsetu/scan_bags.html', {
        'farmer': farmer,
        'booking': booking,
    })


def farmer_api_booking_status(request, ref_id):
    if not request.session.get('farmer_logged_in'):
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    booking = get_object_or_404(Booking, reference_id=ref_id, farmer__farmer_id=request.session['farmer_id'])
    return JsonResponse({
        'reference_id': booking.reference_id,
        'status': booking.status,
        'agent_verified': booking.agent_verified,
        'bags_scanned': booking.bags_scanned,
        'bags_booked': booking.bags_booked,
        'allocation_done': booking.status == 'DISTRIBUTED' or booking.bags_scanned >= booking.bags_booked,
    })


def farmer_api_scan_bag(request):
    """
    Processes a Urea Bag QR scan by a registered farmer whose allocation is pending.
    Updates bag status to ACCEPTED_BY_FARMER, increments booking.bags_scanned,
    decrements center.total_stock by 1, and marks booking DISTRIBUTED when complete.
    """
    if not request.session.get('farmer_logged_in'):
        return JsonResponse({'success': False, 'error': _('Authentication required as a registered farmer.')}, status=403)

    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'POST required.'}, status=405)

    farmer = Farmer.objects.filter(farmer_id=request.session['farmer_id']).first()
    if not farmer:
        return JsonResponse({'success': False, 'error': _('Registered farmer not found.')}, status=404)

    ref_id = request.POST.get('reference_id', '')
    raw_key = request.POST.get('bag_key', '')
    if request.body and (not ref_id or not raw_key):
        try:
            body_data = json.loads(request.body.decode('utf-8'))
            ref_id = ref_id or body_data.get('reference_id', '')
            raw_key = raw_key or body_data.get('bag_key', '')
        except Exception:
            pass

    bag_key = extract_bag_key(raw_key)
    if not ref_id or not bag_key:
        return JsonResponse({'success': False, 'error': _('Booking reference and Urea Bag QR key are required.')}, status=400)

    with transaction.atomic():
        booking = Booking.objects.select_for_update().select_related('slot', 'slot__gss_center').filter(
            reference_id=ref_id, farmer=farmer
        ).first()
        if not booking:
            return JsonResponse({'success': False, 'error': _('Booking not found for this farmer.')}, status=404)

        if not booking.agent_verified:
            return JsonResponse({
                'success': False,
                'error': _('Booking has not yet been verified by the Distribution Centre Agent.'),
            }, status=400)

        if booking.status == 'DISTRIBUTED' or booking.bags_scanned >= booking.bags_booked:
            return JsonResponse({
                'success': False,
                'error': _('Your bag allocation for this booking is already complete.'),
                'bags_scanned': booking.bags_scanned,
                'bags_booked': booking.bags_booked,
                'allocation_done': True,
            }, status=400)

        if booking.status != 'BOOKED':
            return JsonResponse({
                'success': False,
                'error': _('Booking is in {status} state and does not have pending allocation.').format(status=booking.status),
            }, status=400)

        bag = UreaBag.objects.select_for_update().filter(bag_key=bag_key).first()
        if not bag:
            return JsonResponse({
                'success': False,
                'error': _('Invalid Urea Bag QR Code. Token not found in central database.'),
            }, status=404)

        if bag.status == 'ACCEPTED_BY_FARMER':
            return JsonResponse({
                'success': False,
                'error': _('This Urea Bag has already been scanned and accepted by a farmer.'),
            }, status=400)

        # Anti-circumvention: bag MUST first be owned/accepted by the Distribution Centre
        if bag.status != 'OWNED_BY_CENTER':
            return JsonResponse({
                'success': False,
                'error': _('This Urea Bag has not yet been received and accepted by the Distribution Centre.'),
            }, status=400)

        center = GSSCenter.objects.select_for_update().get(pk=booking.slot.gss_center_id)
        if bag.gss_center_id != center.id:
            return JsonResponse({
                'success': False,
                'error': _('This Urea Bag belongs to {bag_center}, not {center}.').format(
                    bag_center=bag.gss_center.name, center=center.name
                ),
            }, status=400)

        # Update UreaBag status to ACCEPTED_BY_FARMER
        bag.status = 'ACCEPTED_BY_FARMER'
        bag.gss_center = center
        bag.farmer = farmer
        bag.booking = booking
        bag.accepted_by_farmer_at = timezone.now()
        if not bag.dispatched_to_center_at:
            bag.dispatched_to_center_at = timezone.now()
        if not bag.received_by_center_at:
            bag.received_by_center_at = timezone.now()
        bag.save()

        # Update Booking count & Center physical stock
        booking.bags_scanned += 1
        center.total_stock = max(0, center.total_stock - 1)
        center.save()

        allocation_done = booking.bags_scanned >= booking.bags_booked
        if allocation_done:
            booking.status = 'DISTRIBUTED'
            booking.payment_status = 'COMPLETED'
        booking.save()

    return JsonResponse({
        'success': True,
        'bags_scanned': booking.bags_scanned,
        'bags_booked': booking.bags_booked,
        'allocation_done': allocation_done,
    })


def farmer_cancel_booking(request, booking_id):
    if not request.session.get('farmer_logged_in'):
        return redirect('farmer_login')
    if request.method != 'POST':
        return redirect('farmer_bookings')

    farmer = Farmer.objects.get(farmer_id=request.session['farmer_id'])
    with transaction.atomic():
        booking = get_object_or_404(Booking.objects.select_for_update(), id=booking_id, farmer=farmer, status='BOOKED')
        now = timezone.now()
        if booking.slot.start_time:
            slot_start = timezone.make_aware(datetime.datetime.combine(booking.slot.date, booking.slot.start_time))
            if (slot_start - now).total_seconds() > 3600:
                booking.status = 'CANCELLED'
                booking.save()
                slot = Slot.objects.select_for_update().get(pk=booking.slot_id)
                slot.available_bags += booking.bags_booked
                slot.booked_farmers = max(0, slot.booked_farmers - 1)
                slot.save()
                messages.success(request, _("Booking cancelled successfully."))
            else:
                messages.error(request, _("Cannot cancel booking within 1 hour of slot start time."))

    return redirect('farmer_bookings')


def farmer_file_late_notice(request, booking_id):
    if not request.session.get('farmer_logged_in'):
        return redirect('farmer_login')
    if request.method != 'POST':
        return redirect('farmer_bookings')

    farmer = Farmer.objects.get(farmer_id=request.session['farmer_id'])
    booking = get_object_or_404(Booking, id=booking_id, farmer=farmer, status='BOOKED')

    if not booking.late_notice_filed:
        booking.late_notice_filed = True
        booking.save()
        messages.success(request, _("Late notice filed successfully. Waiting for agent approval."))

    return redirect('farmer_bookings')


def farmer_logout(request):
    """Logs out ONLY FasalSetu farmer state without disturbing independent MSP sessions or language."""
    fid = request.session.get('farmer_id')
    if fid:
        Farmer.objects.filter(farmer_id=fid, current_session_key=request.session.session_key).update(
            current_session_key=None
        )
    for k in ('farmer_logged_in', 'farmer_id', 'pending_farmer_id'):
        request.session.pop(k, None)
    request.session.save()
    return redirect('farmer_login')


# --- DISTRIBUTION SEVA (AGENT) ---

def agent_login(request):
    if request.session.get('agent_logged_in'):
        return redirect('agent_dashboard')
    if request.method == 'POST':
        recaptcha_response = request.POST.get('g-recaptcha-response')
        if not recaptcha_response:
            messages.error(request, _("Please complete the CAPTCHA."))
            return render(request, 'agent/login.html')

        if not verify_recaptcha(recaptcha_response):
            messages.error(request, _("CAPTCHA verification failed. Please try again."))
            return render(request, 'agent/login.html')

        ssoid = (request.POST.get('ssoid') or '').strip()
        agent = DistributorAgent.objects.filter(ssoid=ssoid).first()
        if agent:
            request.session['agent_ssoid'] = ssoid
            return redirect('agent_otp')
        else:
            messages.error(request, _("SSOID not found."))
    return render(request, 'agent/login.html')


def agent_otp(request):
    if request.session.get('agent_logged_in'):
        return redirect('agent_dashboard')
    ssoid = request.session.get('agent_ssoid')
    if not ssoid:
        return redirect('agent_login')

    if request.method == 'POST':
        otp = (request.POST.get('otp') or '').strip()
        if secrets.compare_digest(otp, '123456'):
            agent = DistributorAgent.objects.get(ssoid=ssoid)
            from django.contrib.sessions.models import Session

            if agent.current_session_key and agent.current_session_key != request.session.session_key:
                active_session = Session.objects.filter(session_key=agent.current_session_key).first()
                if active_session and active_session.expire_date > timezone.now():
                    request.session['pending_agent_ssoid'] = ssoid
                    return redirect('agent_session_conflict')

            request.session.cycle_key()
            request.session['agent_ssoid'] = ssoid
            request.session['agent_logged_in'] = True
            request.session.save()
            agent.current_session_key = request.session.session_key
            agent.save()
            return redirect('agent_dashboard')
        else:
            messages.error(request, _("Invalid OTP."))
    return render(request, 'agent/otp.html')


def agent_session_conflict(request):
    pending_ssoid = request.session.get('pending_agent_ssoid')
    if not pending_ssoid:
        return redirect('agent_login')

    agent = DistributorAgent.objects.get(ssoid=pending_ssoid)

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'kick':
            from django.contrib.sessions.models import Session
            Session.objects.filter(session_key=agent.current_session_key).delete()

            request.session.cycle_key()
            request.session['agent_ssoid'] = pending_ssoid
            request.session['agent_logged_in'] = True
            request.session.pop('pending_agent_ssoid', None)
            request.session.save()
            agent.current_session_key = request.session.session_key
            agent.save()
            return redirect('agent_dashboard')
        else:
            request.session.pop('pending_agent_ssoid', None)
            return redirect('agent_login')
    return render(request, 'agent/session_conflict.html', {'agent': agent})


def agent_dashboard(request):
    if not request.session.get('agent_logged_in'):
        return redirect('agent_login')
    agent = DistributorAgent.objects.get(ssoid=request.session['agent_ssoid'])

    slots = Slot.objects.filter(gss_center=agent.gss_center, date__gte=datetime.date.today()).order_by('date', 'start_time')
    slots_historical = Slot.objects.filter(gss_center=agent.gss_center, date__lt=datetime.date.today()).order_by('-date', '-start_time')

    total_distributed = Booking.objects.filter(slot__gss_center=agent.gss_center, status='DISTRIBUTED').aggregate(total=Sum('bags_booked'))['total'] or 0
    revenue = total_distributed * 266.5

    late_notices = Booking.objects.filter(
        slot__gss_center=agent.gss_center,
        late_notice_filed=True,
        late_notice_approved=False,
        status='BOOKED',
    ).select_related('farmer', 'slot')
    all_bookings = Booking.objects.filter(slot__gss_center=agent.gss_center).select_related('farmer', 'slot').order_by('-booking_date')

    return render(request, 'agent/dashboard.html', {
        'agent': agent,
        'slots': slots,
        'slots_historical': slots_historical,
        'revenue': revenue,
        'late_notices': late_notices,
        'all_bookings': all_bookings,
    })


def agent_create_slot(request):
    if not request.session.get('agent_logged_in'):
        return redirect('agent_login')
    agent = DistributorAgent.objects.get(ssoid=request.session['agent_ssoid'])

    if request.method == 'POST':
        date = request.POST.get('date')
        start_time = request.POST.get('start_time')
        end_time = request.POST.get('end_time')
        try:
            max_farmers = int(request.POST.get('max_farmers', 0))
            max_bags = int(request.POST.get('max_bags', 0))
        except (ValueError, TypeError):
            messages.error(request, _("Invalid numeric values provided."))
            return redirect('agent_create_slot')

        try:
            date_obj = datetime.datetime.strptime(date, '%Y-%m-%d').date()
            start_time_obj = datetime.datetime.strptime(start_time, '%H:%M').time()
            end_time_obj = datetime.datetime.strptime(end_time, '%H:%M').time()
            if end_time_obj <= start_time_obj:
                messages.error(request, _("Slot end time must be after the start time."))
                return redirect('agent_create_slot')
            slot_datetime = timezone.make_aware(datetime.datetime.combine(date_obj, start_time_obj))
        except Exception:
            messages.error(request, _("Invalid date or time format."))
            return redirect('agent_create_slot')

        now = timezone.now()

        if date_obj < now.date() or date_obj > now.date() + datetime.timedelta(days=1):
            messages.error(request, _("Slots can only be created for today or tomorrow."))
            return redirect('agent_create_slot')

        if slot_datetime < now:
            messages.error(request, _("Cannot create a slot in the past."))
            return redirect('agent_create_slot')

        if (slot_datetime - now).total_seconds() < 12 * 3600:
            messages.error(request, _("Slot start time must be at least 12 hours from now."))
            return redirect('agent_create_slot')

        if max_farmers <= 0:
            messages.error(request, _("Max Farmers Allowed must be greater than 0."))
            return redirect('agent_create_slot')

        if max_bags <= 0:
            messages.error(request, _("Bags to Allocate must be greater than 0."))
            return redirect('agent_create_slot')

        if max_bags > agent.gss_center.unallocated_stock:
            messages.error(
                request,
                _("Cannot allocate {max_bags} bags. Only {unallocated} bags available for allocation.").format(
                    max_bags=max_bags, unallocated=agent.gss_center.unallocated_stock
                ),
            )
            return redirect('agent_create_slot')

        Slot.objects.create(
            gss_center=agent.gss_center,
            date=date,
            start_time=start_time,
            end_time=end_time,
            max_farmers=max_farmers,
            max_bags=max_bags,
            available_bags=max_bags,
        )
        return redirect('agent_dashboard')
    return render(request, 'agent/create_slot.html', {'agent': agent})


def agent_accept_allocation(request):
    """
    Agent view to accept new baggage allocation by scanning individual Urea Bag QR codes.
    Only allows scanning up to the amount of stock allocated to the distribution centre
    via the ERP Admin Portal. Shows (No. scanned / No. allocated) and completion splash screen.
    """
    if not request.session.get('agent_logged_in'):
        return redirect('agent_login')
    agent = DistributorAgent.objects.get(ssoid=request.session['agent_ssoid'])
    return render(request, 'agent/accept_allocation.html', {
        'agent': agent,
        'center': agent.gss_center,
    })


def agent_api_scan_bag(request):
    """
    Processes an Agent scanning a Urea Bag QR code to accept allocated stock into the center.
    Increments center.total_stock by 1, center.cumulative_stock by 1, center.allocated_bags_scanned by 1,
    and updates UreaBag status to OWNED_BY_CENTER.
    """
    if not request.session.get('agent_logged_in'):
        return JsonResponse({'success': False, 'error': _('Agent authentication required.')}, status=403)

    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'POST required.'}, status=405)

    agent = DistributorAgent.objects.get(ssoid=request.session['agent_ssoid'])

    raw_key = request.POST.get('bag_key', '')
    if not raw_key and request.body:
        try:
            body_data = json.loads(request.body.decode('utf-8'))
            raw_key = body_data.get('bag_key', '')
        except Exception:
            pass

    bag_key = extract_bag_key(raw_key)
    if not bag_key:
        return JsonResponse({'success': False, 'error': _('Please scan or enter a valid Urea Bag QR key.')}, status=400)

    with transaction.atomic():
        center = GSSCenter.objects.select_for_update().get(pk=agent.gss_center_id)

        if center.allocated_bags_target <= 0 or center.allocated_bags_scanned >= center.allocated_bags_target:
            return JsonResponse({
                'success': False,
                'error': _('No pending ERP stock allocation remaining for this center. Bags can only be scanned up to the stock allocated via the ERP Admin portal.'),
                'bags_scanned': center.allocated_bags_scanned,
                'bags_allocated': center.allocated_bags_target,
                'allocation_done': center.allocated_bags_target > 0 and center.allocated_bags_scanned >= center.allocated_bags_target,
            }, status=400)

        bag = UreaBag.objects.select_for_update().filter(bag_key=bag_key).first()
        if not bag:
            return JsonResponse({'success': False, 'error': _('Invalid Urea Bag QR Code. Token not found in central database.')}, status=404)

        if bag.status == 'OWNED_BY_CENTER':
            owner_name = bag.gss_center.name if bag.gss_center else _('a Distribution Centre')
            return JsonResponse({'success': False, 'error': _('This bag is already owned by {owner}.').format(owner=owner_name)}, status=400)

        if bag.status == 'ACCEPTED_BY_FARMER':
            return JsonResponse({'success': False, 'error': _('This bag has already been accepted by a farmer.')}, status=400)

        if bag.status == 'DISPATCHED_TO_CENTER' and bag.gss_center_id and bag.gss_center_id != center.id:
            return JsonResponse({
                'success': False,
                'error': _('This bag was dispatched to {bag_center}, not {center}.').format(
                    bag_center=bag.gss_center.name, center=center.name
                ),
            }, status=400)

        if not bag.dispatched_to_center_at:
            bag.dispatched_to_center_at = timezone.now()
        bag.status = 'OWNED_BY_CENTER'
        bag.gss_center = center
        bag.received_by_center_at = timezone.now()
        bag.save()

        center.total_stock += 1
        center.cumulative_stock += 1
        center.allocated_bags_scanned += 1
        center.save()

        allocation_done = center.allocated_bags_scanned >= center.allocated_bags_target

    return JsonResponse({
        'success': True,
        'bag_key': bag.bag_key,
        'status': bag.status,
        'status_display': _(bag.get_status_display()),
        'bags_scanned': center.allocated_bags_scanned,
        'bags_allocated': center.allocated_bags_target,
        'total_stock': center.total_stock,
        'unallocated_stock': center.unallocated_stock,
        'allocation_done': allocation_done,
    })


def agent_verify(request):
    if not request.session.get('agent_logged_in'):
        return redirect('agent_login')
    agent = DistributorAgent.objects.get(ssoid=request.session['agent_ssoid'])

    booking = None
    ref_id = request.POST.get('reference_id') or request.GET.get('reference_id')
    if request.method == 'POST' and ref_id:
        ref_id = ref_id.strip()
        action = request.POST.get('action', 'verify')

        with transaction.atomic():
            booking = Booking.objects.select_for_update().select_related('slot', 'slot__gss_center', 'farmer').filter(reference_id=ref_id).first()
            if not booking:
                messages.error(request, _("Booking not found."))
            elif booking.slot.gss_center != agent.gss_center:
                messages.error(
                    request,
                    _("WARNING: This booking belongs to {booking_center}. You cannot distribute it from {agent_center}.").format(
                        booking_center=booking.slot.gss_center.name,
                        agent_center=agent.gss_center.name,
                    ),
                )
                booking = None
            elif booking.status not in ('BOOKED', 'DISTRIBUTED'):
                messages.error(
                    request,
                    _("Booking is in {status} state and cannot be verified or distributed.").format(status=booking.status),
                )
                booking = None
            else:
                if not booking.agent_verified:
                    booking.agent_verified = True
                    booking.save()
                    messages.success(
                        request,
                        _("Booking {ref} verified! Farmer can now scan their {bags} allocated Urea Bag QR code(s).").format(
                            ref=booking.reference_id, bags=booking.bags_booked
                        ),
                    )
                elif action == 'verify':
                    messages.success(
                        request,
                        _("Booking {ref} is verified ({scanned}/{booked} bags scanned by farmer).").format(
                            ref=booking.reference_id,
                            scanned=booking.bags_scanned,
                            booked=booking.bags_booked,
                        ),
                    )

                if action == 'distribute' and booking.status != 'DISTRIBUTED':
                    now = timezone.now()
                    if booking.slot.start_time:
                        slot_start = timezone.make_aware(datetime.datetime.combine(booking.slot.date, booking.slot.start_time))
                        if now < slot_start:
                            messages.error(request, _("Farmer cannot collect bags before their allocated slot time."))
                            return render(request, 'agent/verify.html', {'booking': booking})

                    remaining_to_deduct = max(0, booking.bags_booked - booking.bags_scanned)
                    booking.bags_scanned = booking.bags_booked
                    booking.status = 'DISTRIBUTED'
                    booking.save()

                    center = GSSCenter.objects.select_for_update().get(pk=booking.slot.gss_center_id)
                    center.total_stock = max(0, center.total_stock - remaining_to_deduct)
                    center.save()
                    messages.success(
                        request,
                        _("Successfully distributed {bags} bags. Physical stock updated.").format(
                            bags=booking.bags_booked
                        ),
                    )
                    return redirect('agent_dashboard')
    elif ref_id:
        booking = Booking.objects.filter(reference_id=ref_id.strip(), slot__gss_center=agent.gss_center).first()

    return render(request, 'agent/verify.html', {'booking': booking})


def agent_handle_late_notice(request, booking_id):
    if not request.session.get('agent_logged_in'):
        return redirect('agent_login')
    if request.method != 'POST':
        return redirect('agent_dashboard')

    agent = DistributorAgent.objects.get(ssoid=request.session['agent_ssoid'])

    booking = get_object_or_404(Booking, id=booking_id, slot__gss_center=agent.gss_center)
    action = request.POST.get('action')
    if action == 'approve':
        booking.late_notice_approved = True
        booking.save()
        messages.success(request, _("Late notice approved."))
    elif action == 'reject':
        booking.late_notice_filed = False
        booking.save()
        messages.success(request, _("Late notice rejected. Penalty will apply if uncollected."))
    return redirect('agent_dashboard')


def agent_logout(request):
    """Logs out ONLY DistributionSeva agent state without disturbing independent MSP sessions or language."""
    ssoid = request.session.get('agent_ssoid')
    if ssoid:
        DistributorAgent.objects.filter(ssoid=ssoid, current_session_key=request.session.session_key).update(
            current_session_key=None
        )
    for k in ('agent_logged_in', 'agent_ssoid', 'pending_agent_ssoid'):
        request.session.pop(k, None)
    request.session.save()
    return redirect('agent_login')


# --- ADMIN SEVA (ERP PORTAL) ---

def erp_login(request):
    if request.user.is_authenticated and request.user.is_superuser:
        return redirect('erp_dashboard')

    raw_next = request.POST.get('next') or request.GET.get('next') or '/erp/dashboard/'
    if not url_has_allowed_host_and_scheme(
        url=raw_next, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        raw_next = '/erp/dashboard/'

    if request.method == 'POST':
        recaptcha_response = request.POST.get('g-recaptcha-response')
        if not recaptcha_response:
            messages.error(request, _("Please complete the CAPTCHA."))
            return render(request, 'erp/login.html', {'next_url': raw_next})

        if not verify_recaptcha(recaptcha_response):
            messages.error(request, _("CAPTCHA verification failed. Please try again."))
            return render(request, 'erp/login.html', {'next_url': raw_next})

        username = (request.POST.get('username') or '').strip()
        password = request.POST.get('password') or ''
        user = authenticate(request, username=username, password=password)
        if user is not None and user.is_superuser:
            login(request, user)
            request.session.cycle_key()
            return redirect(raw_next)
        messages.error(request, _("Authentication failed. Invalid credentials."))

    return render(request, 'erp/login.html', {'next_url': raw_next})


def erp_dashboard(request):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return redirect('/erp/login/?next=/erp/dashboard/')

    total_bags_available = GSSCenter.objects.aggregate(total=Sum('total_stock'))['total'] or 0
    total_revenue = Booking.objects.filter(payment_status='COMPLETED').count() * 266
    total_distributed_bags = Booking.objects.filter(status='DISTRIBUTED').aggregate(total=Sum('bags_booked'))['total'] or 0
    blacklisted_count = BlacklistedDevice.objects.count()

    search_query = request.GET.get('search', '')
    if search_query:
        centers = GSSCenter.objects.filter(name__icontains=search_query)
    else:
        centers = GSSCenter.objects.all()

    return render(request, 'erp/dashboard.html', {
        'total_bags_available': total_bags_available,
        'total_revenue': total_revenue,
        'total_distributed_bags': total_distributed_bags,
        'blacklisted_count': blacklisted_count,
        'centers': centers,
        'search_query': search_query,
    })


def erp_blacklist(request):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return redirect('/erp/login/?next=/erp/blacklist/')

    search_query = (request.GET.get('search') or '').strip()
    devices = BlacklistedDevice.objects.all().order_by('-timestamp')
    if search_query:
        devices = devices.filter(
            Q(ip_address__icontains=search_query)
            | Q(device_id__icontains=search_query)
            | Q(reason__icontains=search_query)
        )

    return render(request, 'erp/blacklist.html', {
        'devices': devices,
        'search_query': search_query,
    })


def erp_blacklist_clear(request, device_id):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return redirect('/erp/login/?next=/erp/blacklist/')
    if request.method != 'POST':
        return redirect('erp_blacklist')

    device = get_object_or_404(BlacklistedDevice, id=device_id)
    ip_addr = str(device.ip_address)
    dev_hash = device.device_id
    device.delete()
    clear_blacklisted_device_cache(ip_addr, dev_hash)
    messages.success(request, f"Cleared IP {ip_addr} from blacklist. Access restored.")
    return redirect('erp_blacklist')


def erp_center_detail(request, center_id):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return redirect('/erp/login/')

    center = get_object_or_404(GSSCenter, id=center_id)
    revenue = Booking.objects.filter(slot__gss_center=center, payment_status='COMPLETED').count() * 266
    agents = DistributorAgent.objects.filter(gss_center=center)

    return render(request, 'erp/center_detail.html', {
        'center': center,
        'agents': agents,
        'revenue': revenue,
    })


def erp_slots_data(request, center_id, tab):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return redirect('/erp/login/')

    center = get_object_or_404(GSSCenter, id=center_id)
    slots = []

    if tab == 'active':
        slots = center.slots.filter(date=datetime.date.today()).order_by('start_time')
    elif tab == 'upcoming':
        slots = center.slots.filter(date__gt=datetime.date.today()).order_by('date', 'start_time')
    elif tab == 'historical':
        slots = center.slots.filter(date__lt=datetime.date.today()).order_by('-date', '-start_time')

    return render(request, 'erp/slots_data.html', {
        'center': center,
        'slots': slots,
        'current_tab': tab,
    })


def erp_allocate(request):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return redirect('/erp/login/')

    if request.method == 'POST':
        center_ids = request.POST.getlist('center_ids')
        try:
            bags_to_add = int(request.POST.get('bags', 0))
        except (ValueError, TypeError):
            bags_to_add = 0

        if 0 < bags_to_add <= 100000 and center_ids:
            with transaction.atomic():
                selected_centers = GSSCenter.objects.select_for_update().filter(id__in=center_ids)
                for center in selected_centers:
                    if center.allocated_bags_scanned >= center.allocated_bags_target:
                        center.allocated_bags_target = bags_to_add
                        center.allocated_bags_scanned = 0
                    else:
                        center.allocated_bags_target += bags_to_add
                    center.save()

                    hub_bags = list(
                        UreaBag.objects.select_for_update()
                        .filter(status='DISPATCHED_TO_CENTRAL_HUB', gss_center__isnull=True)
                        .order_by('created_at')[:bags_to_add]
                    )
                    now = timezone.now()
                    for hb in hub_bags:
                        hb.status = 'DISPATCHED_TO_CENTER'
                        hb.gss_center = center
                        hb.dispatched_to_center_at = now
                        hb.save()

        return redirect('erp_dashboard')

    search_query = request.GET.get('search', '')
    if search_query:
        centers = GSSCenter.objects.filter(name__icontains=search_query)
    else:
        centers = GSSCenter.objects.all()

    return render(request, 'erp/allocate.html', {
        'centers': centers,
        'search_query': search_query,
    })


def erp_logout(request):
    """Logs out ONLY Django ERP superuser while preserving language and independent MSP state."""
    preserved = {
        k: request.session.get(k)
        for k in ('ks_language', 'msp_auth', '_msp_aes_key_b64', '_msp_aes_kid', '_msp_aes_ua')
        if k in request.session
    }
    logout(request)
    for k, v in preserved.items():
        request.session[k] = v
    request.session.save()
    return redirect('erp_login')


def erp_api_dashboard_stats(request):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    total_bags_available = GSSCenter.objects.aggregate(total=Sum('total_stock'))['total'] or 0
    total_distributed_bags = Booking.objects.filter(status='DISTRIBUTED').aggregate(total=Sum('bags_booked'))['total'] or 0
    return JsonResponse({
        'total_bags_available': total_bags_available,
        'total_distributed_bags': total_distributed_bags,
    })


def erp_api_center_stats(request, center_id):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    center = get_object_or_404(GSSCenter, id=center_id)

    slots = center.slots.annotate(
        dist_bags=Coalesce(Sum('bookings__bags_booked', filter=Q(bookings__status='DISTRIBUTED')), 0)
    )

    slots_data = []
    for slot in slots:
        slots_data.append({
            'id': slot.id,
            'available_bags': slot.available_bags,
            'distributed_bags': slot.dist_bags,
        })
    return JsonResponse({
        'total_stock': center.total_stock,
        'unallocated_stock': center.unallocated_stock,
        'allocated_bags_target': center.allocated_bags_target,
        'allocated_bags_scanned': center.allocated_bags_scanned,
        'slots': slots_data,
    })


def agent_api_dashboard_stats(request):
    if not request.session.get('agent_logged_in'):
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    agent = DistributorAgent.objects.get(ssoid=request.session['agent_ssoid'])
    return JsonResponse({
        'total_stock': agent.gss_center.total_stock,
        'unallocated_stock': agent.gss_center.unallocated_stock,
        'cumulative_stock': agent.gss_center.cumulative_stock,
        'allocated_bags_target': agent.gss_center.allocated_bags_target,
        'allocated_bags_scanned': agent.gss_center.allocated_bags_scanned,
    })


def api_stock_sync(request):
    """
    Strictly role-scoped stock sync API (prevents cross-center and internal ERP data leaks):
    - ERP Admin: all centers & slots
    - Agent: only their assigned GSSCenter & its slots
    - Farmer: only public open slot available_bags (no internal ERP stock/allocation counts)
    """
    is_farmer = request.session.get('farmer_logged_in', False)
    is_agent = request.session.get('agent_logged_in', False)
    is_erp = request.user.is_authenticated and request.user.is_superuser

    if not (is_farmer or is_agent or is_erp):
        return JsonResponse({'error': 'Unauthorized access'}, status=403)

    release_expired_holds()

    centers_data = {}
    slots_data = {}

    if is_erp:
        for center in GSSCenter.objects.all():
            centers_data[str(center.id)] = {
                'total_stock': center.total_stock,
                'unallocated_stock': center.unallocated_stock,
                'allocated_bags_target': center.allocated_bags_target,
                'allocated_bags_scanned': center.allocated_bags_scanned,
            }
        slots_qs = Slot.objects.annotate(
            dist_bags=Coalesce(Sum('bookings__bags_booked', filter=Q(bookings__status='DISTRIBUTED')), 0)
        )
        for slot in slots_qs:
            slots_data[str(slot.id)] = {
                'available_bags': slot.available_bags,
                'booked_farmers': slot.booked_farmers,
                'completed_farmers': slot.completed_farmers,
                'distributed_bags': slot.dist_bags,
            }
    elif is_agent:
        agent = DistributorAgent.objects.select_related('gss_center').filter(
            ssoid=request.session.get('agent_ssoid')
        ).first()
        if agent and agent.gss_center:
            c = agent.gss_center
            centers_data[str(c.id)] = {
                'total_stock': c.total_stock,
                'unallocated_stock': c.unallocated_stock,
                'allocated_bags_target': c.allocated_bags_target,
                'allocated_bags_scanned': c.allocated_bags_scanned,
            }
            for slot in c.slots.annotate(
                dist_bags=Coalesce(Sum('bookings__bags_booked', filter=Q(bookings__status='DISTRIBUTED')), 0)
            ):
                slots_data[str(slot.id)] = {
                    'available_bags': slot.available_bags,
                    'booked_farmers': slot.booked_farmers,
                    'completed_farmers': slot.completed_farmers,
                    'distributed_bags': slot.dist_bags,
                }
    else:
        today = timezone.now().date()
        for slot in Slot.objects.filter(date__gte=today):
            slots_data[str(slot.id)] = {
                'available_bags': slot.available_bags,
            }

    return JsonResponse({
        'centers': centers_data,
        'slots': slots_data,
    })


def erp_farmers_list(request):
    if not (request.user.is_authenticated and request.user.is_superuser):
        return redirect('/erp/login/?next=/erp/farmers/')

    search_query = request.GET.get('search', '')
    center_id = request.GET.get('center_id', '')

    farmers = Farmer.objects.all()
    if search_query:
        matched_farmers = []
        sq_lower = search_query.lower()
        for f in farmers:
            if sq_lower in str(f.name).lower() or sq_lower in str(f.farmer_id).lower():
                matched_farmers.append(f)
        farmers = matched_farmers

    if center_id:
        if isinstance(farmers, list):
            farmers = [f for f in farmers if str(f.gss_center_id) == center_id]
        else:
            farmers = farmers.filter(gss_center_id=center_id)

    centers = GSSCenter.objects.all()
    context = {
        'farmers': farmers,
        'centers': centers,
        'search_query': search_query,
        'selected_center': center_id,
    }
    return render(request, 'erp/farmers_list.html', context)


def erp_farmer_detail(request, farmer_id):
    if not (request.user.is_authenticated and request.user.is_superuser):
        return redirect('/erp/login/?next=/erp/farmers/')

    try:
        farmer = Farmer.objects.get(farmer_id=farmer_id)
    except Farmer.DoesNotExist:
        farmer = next((f for f in Farmer.objects.all() if str(f.farmer_id) == farmer_id), None)
        if not farmer:
            messages.error(request, _("Farmer not found."))
            return redirect('erp_farmers_list')

    bookings = farmer.bookings.all().order_by('-booking_date')

    context = {
        'farmer': farmer,
        'bookings': bookings,
    }
    return render(request, 'erp/farmer_detail.html', context)
