import datetime
import math
import uuid
import json

def haversine(lat1, lon1, lat2, lon2):
    if None in (lat1, lon1, lat2, lon2):
        return -1
    R = 6371.0 # km
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

from django.shortcuts import render, redirect, get_object_or_404
import urllib.request
import urllib.parse
import json
from django.contrib import messages
from django.utils import timezone
from .models import Farmer, GSSCenter, Slot, Booking, DistributorAgent
from django.db.models import Sum, F
from django.utils.translation import gettext as _

# --- HOME ---
def home(request):
    return render(request, 'landing.html')

def language_select(request):
    next_url = request.GET.get('next', '/')
    return render(request, 'language_select.html', {'next_url': next_url})

# --- FASAL SETU (FARMER) ---

def farmer_login(request):
    if request.session.get('farmer_logged_in'):
        return redirect('farmer_dashboard')
    if request.method == 'POST':
        recaptcha_response = request.POST.get('g-recaptcha-response')
        if not recaptcha_response:
            messages.error(request, _("Please complete the CAPTCHA."))
            return redirect('farmer_login')
            
        data = urllib.parse.urlencode({
            'secret': '6LeIxAcTAAAAAGG-vFI1TnRWxMZNFuojJ4WifJWe',
            'response': recaptcha_response
        }).encode('utf-8')
        
        req = urllib.request.Request('https://www.google.com/recaptcha/api/siteverify', data=data)
        response = urllib.request.urlopen(req)
        result = json.loads(response.read().decode('utf-8'))
        
        if not result.get('success'):
            messages.error(request, _("CAPTCHA verification failed. Please try again."))
            return redirect('farmer_login')
            
        farmer_id = request.POST.get('farmer_id')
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
    
    # In a real system, send OTP to phone. Here we mock it (OTP: 123456)
    if request.method == 'POST':
        otp = request.POST.get('otp')
        if otp == '123456':
            farmer = Farmer.objects.get(farmer_id=farmer_id)
            from django.contrib.sessions.models import Session
            
            # Check for existing active session
            if farmer.current_session_key and farmer.current_session_key != request.session.session_key:
                active_session = Session.objects.filter(session_key=farmer.current_session_key).first()
                if active_session and active_session.expire_date > timezone.now():
                    # Conflict found!
                    request.session['pending_farmer_id'] = farmer_id
                    return redirect('farmer_session_conflict')
            
            # No conflict or we are the only session
            request.session['farmer_logged_in'] = True
            request.session.save() # Ensure session key is generated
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
            # Delete old session
            from django.contrib.sessions.models import Session
            Session.objects.filter(session_key=farmer.current_session_key).delete()
            
            # Log in current session
            request.session['farmer_id'] = pending_farmer_id
            request.session['farmer_logged_in'] = True
            del request.session['pending_farmer_id']
            request.session.save()
            farmer.current_session_key = request.session.session_key
            farmer.save()
            return redirect('farmer_dashboard')
        else:
            # Cancel
            del request.session['pending_farmer_id']
            return redirect('farmer_login')
    return render(request, 'fasalsetu/session_conflict.html', {'farmer': farmer})


def apply_penalties(farmer):
    now = timezone.now()
    bookings = Booking.objects.filter(farmer=farmer, status='BOOKED', late_notice_filed=False)
    for b in bookings:
        if b.slot.end_time:
            slot_end = timezone.make_aware(datetime.datetime.combine(b.slot.date, b.slot.end_time))
            if now > slot_end + datetime.timedelta(hours=1):
                b.status = 'NO_SHOW'
                b.save()
                b.slot.available_bags += b.bags_booked
                b.slot.booked_farmers = max(0, b.slot.booked_farmers - 1)
                b.slot.save()
                # Penalty lasts until the end of the next day (midnight of day 2)
                farmer.penalty_until = (now + datetime.timedelta(days=2)).replace(hour=0, minute=0, second=0, microsecond=0)
                farmer.save()

def release_expired_holds():
    now = timezone.now()
    expired_holds = Booking.objects.filter(status='HELD', held_until__lt=now)
    for hold in expired_holds:
        hold.slot.available_bags += hold.bags_booked
        hold.slot.save()
        hold.delete()

def farmer_dashboard(request):
    release_expired_holds()
    if not request.session.get('farmer_logged_in'):
        return redirect('farmer_login')
    
    farmer = Farmer.objects.get(farmer_id=request.session['farmer_id'])
    apply_penalties(farmer)
    
    # Check if already booked today
    today = timezone.now().date()
    existing_booking = Booking.objects.filter(farmer=farmer, booking_date__date=today).first()
        
    is_penalized = farmer.penalty_until and farmer.penalty_until > timezone.now()
        
    context = {
        'farmer': farmer,
        'existing_booking': existing_booking,
        'season': 'Kharif' if today.month in [6,7,8,9,10] else 'Rabi',
        'is_penalized': is_penalized
    }
    return render(request, 'fasalsetu/dashboard.html', context)

def farmer_book_slot(request):
    if not request.session.get('farmer_logged_in'):
        return redirect('farmer_login')
    
    release_expired_holds()
    farmer = Farmer.objects.get(farmer_id=request.session['farmer_id'])
    apply_penalties(farmer)
    
    if farmer.penalty_until and farmer.penalty_until > timezone.now():
        messages.error(request, _("You missed a previous slot. You are forbidden from booking slots until ") + farmer.penalty_until.strftime("%d %B %Y") + ".")
        return redirect('farmer_dashboard')
    
    if request.method == 'POST':
        slot_id = request.POST.get('slot_id')
        payment_method = request.POST.get('payment_method', 'ONLINE')
        bags_to_book = int(request.POST.get('bags', 1))
        
        # Check eligibility
        if bags_to_book > farmer.remaining_allocation:
            messages.error(request, _(f"You can only book up to {farmer.remaining_allocation} more bags."))
            return redirect('farmer_book_slot')
            
        slot = Slot.objects.filter(id=slot_id).first()
        if not slot or slot.is_full or bags_to_book > slot.available_bags:
            messages.error(request, _("Selected slot does not have enough bags available."))
            return redirect('farmer_book_slot')
            
        import uuid
        ref_id = "B" + str(uuid.uuid4().hex)[:8].upper()
        
        # Create booking
        booking = Booking.objects.create(
            farmer=farmer,
            slot=slot,
            reference_id=ref_id,
            bags_booked=bags_to_book,
            payment_method=payment_method,
            payment_status='PENDING',
            status='HELD',
            held_until=timezone.now() + datetime.timedelta(minutes=5)
        )
        
        slot.available_bags -= booking.bags_booked
        slot.save()
        
        return redirect('farmer_confirm_booking', ref_id=ref_id)
        
    now = timezone.now()
    today = now.date()
    current_time = now.time()
    all_slots = Slot.objects.filter(date__gte=today, available_bags__gt=0).order_by('date', 'start_time')
    slots = []
    for s in all_slots:
        if s.date == today and s.end_time and s.end_time < current_time:
            continue
        slots.append(s)
    
    # Group by center
    centers_dict = {}
    for slot in slots:
        cid = slot.gss_center.id
        if cid not in centers_dict:
            centers_dict[cid] = {
                'id': cid,
                'name': slot.gss_center.name,
                'branch': slot.gss_center.branch,
                'distance': haversine(farmer.latitude, farmer.longitude, slot.gss_center.latitude, slot.gss_center.longitude),
                'slots': []
            }
        
        # Color coding logic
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
            'color': color
        })
    
    # Sort centers by distance
    sorted_centers = sorted(centers_dict.values(), key=lambda x: x['distance'])
    centers_json = json.dumps(sorted_centers)
    
    return render(request, 'fasalsetu/booking.html', {'centers_json': centers_json, 'farmer': farmer})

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
        if action == 'confirm':
            booking.status = 'BOOKED'
            booking.held_until = None
            if booking.payment_method == 'ONLINE':
                booking.transaction_id = "TXN" + str(uuid.uuid4())[:8].upper()
                booking.payment_status = 'COMPLETED'
            booking.save()
            booking.slot.booked_farmers += 1
            booking.slot.save()
            return redirect('farmer_success', ref_id=ref_id)
        elif action == 'cancel':
            booking.slot.available_bags += booking.bags_booked
            booking.slot.save()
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
    
    bookings = Booking.objects.filter(farmer=farmer).order_by('-booking_date')
    now = timezone.now()
    
    for b in bookings:
        if b.status == 'BOOKED' and b.slot.start_time:
            slot_start = timezone.make_aware(datetime.datetime.combine(b.slot.date, b.slot.start_time))
            b.can_cancel = (slot_start - now).total_seconds() > 3600
            if b.slot.end_time:
                slot_end = timezone.make_aware(datetime.datetime.combine(b.slot.date, b.slot.end_time))
                b.can_file_late = now >= slot_start and now <= slot_end + datetime.timedelta(hours=1) and not b.late_notice_filed
            else:
                b.can_file_late = now >= slot_start and not b.late_notice_filed
        else:
            b.can_cancel = False
            b.can_file_late = False

    return render(request, 'fasalsetu/bookings.html', {'farmer': farmer, 'bookings': bookings, 'now': now})

def farmer_cancel_booking(request, booking_id):
    if not request.session.get('farmer_logged_in'):
        return redirect('farmer_login')
    farmer = Farmer.objects.get(farmer_id=request.session['farmer_id'])
    booking = get_object_or_404(Booking, id=booking_id, farmer=farmer, status='BOOKED')
    
    now = timezone.now()
    if booking.slot.start_time:
        slot_start = timezone.make_aware(datetime.datetime.combine(booking.slot.date, booking.slot.start_time))
        if (slot_start - now).total_seconds() > 3600:
            booking.status = 'CANCELLED'
            booking.save()
            booking.slot.available_bags += booking.bags_booked
            booking.slot.booked_farmers = max(0, booking.slot.booked_farmers - 1)
            booking.slot.save()
            messages.success(request, _("Booking cancelled successfully."))
        else:
            messages.error(request, _("Cannot cancel booking within 1 hour of slot start time."))
    
    return redirect('farmer_bookings')

def farmer_file_late_notice(request, booking_id):
    if not request.session.get('farmer_logged_in'):
        return redirect('farmer_login')
    farmer = Farmer.objects.get(farmer_id=request.session['farmer_id'])
    booking = get_object_or_404(Booking, id=booking_id, farmer=farmer, status='BOOKED')
    
    if not booking.late_notice_filed:
        booking.late_notice_filed = True
        booking.save()
        messages.success(request, _("Late notice filed successfully. Waiting for agent approval."))
    
    return redirect('farmer_bookings')

def farmer_logout(request):
    request.session.flush()
    return redirect('farmer_login')


# --- DISTRIBUTION SEVA (AGENT) ---

def agent_login(request):
    if request.session.get('agent_logged_in'):
        return redirect('agent_dashboard')
    if request.method == 'POST':
        recaptcha_response = request.POST.get('g-recaptcha-response')
        if not recaptcha_response:
            messages.error(request, _("Please complete the CAPTCHA."))
            return redirect('agent_login')
            
        data = urllib.parse.urlencode({
            'secret': '6LeIxAcTAAAAAGG-vFI1TnRWxMZNFuojJ4WifJWe',
            'response': recaptcha_response
        }).encode('utf-8')
        
        req = urllib.request.Request('https://www.google.com/recaptcha/api/siteverify', data=data)
        response = urllib.request.urlopen(req)
        result = json.loads(response.read().decode('utf-8'))
        
        if not result.get('success'):
            messages.error(request, _("CAPTCHA verification failed. Please try again."))
            return redirect('agent_login')
            
        ssoid = request.POST.get('ssoid')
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
    if not ssoid: return redirect('agent_login')
    
    if request.method == 'POST':
        otp = request.POST.get('otp')
        if otp == '123456':
            agent = DistributorAgent.objects.get(ssoid=ssoid)
            from django.contrib.sessions.models import Session
            
            # Check for existing active session
            if agent.current_session_key and agent.current_session_key != request.session.session_key:
                active_session = Session.objects.filter(session_key=agent.current_session_key).first()
                if active_session and active_session.expire_date > timezone.now():
                    # Conflict found!
                    request.session['pending_agent_ssoid'] = ssoid
                    return redirect('agent_session_conflict')
            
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
            # Delete old session
            from django.contrib.sessions.models import Session
            Session.objects.filter(session_key=agent.current_session_key).delete()
            
            # Log in current session
            request.session['agent_ssoid'] = pending_ssoid
            request.session['agent_logged_in'] = True
            del request.session['pending_agent_ssoid']
            request.session.save()
            agent.current_session_key = request.session.session_key
            agent.save()
            return redirect('agent_dashboard')
        else:
            # Cancel
            del request.session['pending_agent_ssoid']
            return redirect('agent_login')
    return render(request, 'agent/session_conflict.html', {'agent': agent})

def agent_dashboard(request):
    if not request.session.get('agent_logged_in'): return redirect('agent_login')
    agent = DistributorAgent.objects.get(ssoid=request.session['agent_ssoid'])
    
    slots = Slot.objects.filter(gss_center=agent.gss_center, date__gte=datetime.date.today()).order_by('date', 'start_time')
    slots_historical = Slot.objects.filter(gss_center=agent.gss_center, date__lt=datetime.date.today()).order_by('-date', '-start_time')
    
    from django.db.models import Sum
    total_distributed = Booking.objects.filter(slot__gss_center=agent.gss_center, status='DISTRIBUTED').aggregate(total=Sum('bags_booked'))['total'] or 0
    revenue = total_distributed * 266.5
    
    late_notices = Booking.objects.filter(slot__gss_center=agent.gss_center, late_notice_filed=True, late_notice_approved=False, status='BOOKED')
    all_bookings = Booking.objects.filter(slot__gss_center=agent.gss_center).order_by('-booking_date')
    
    return render(request, 'agent/dashboard.html', {
        'agent': agent, 
        'slots': slots, 
        'slots_historical': slots_historical,
        'revenue': revenue,
        'late_notices': late_notices,
        'all_bookings': all_bookings
    })

def agent_create_slot(request):
    if not request.session.get('agent_logged_in'): return redirect('agent_login')
    agent = DistributorAgent.objects.get(ssoid=request.session['agent_ssoid'])
    
    if request.method == 'POST':
        date = request.POST.get('date')
        start_time = request.POST.get('start_time')
        end_time = request.POST.get('end_time')
        max_farmers = int(request.POST.get('max_farmers', 0))
        max_bags = int(request.POST.get('max_bags', 0))
        
        # Parse dates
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
        
        # Constraint 3: Only current day and next day
        if date_obj < now.date() or date_obj > now.date() + datetime.timedelta(days=1):
            messages.error(request, _("Slots can only be created for today or tomorrow."))
            return redirect('agent_create_slot')

        # Constraint 1 & 2: Not in past and at least 12 hours from now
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
            messages.error(request, _(f"Cannot allocate {max_bags} bags. Only {agent.gss_center.unallocated_stock} bags available for allocation."))
            return redirect('agent_create_slot')
        
        Slot.objects.create(
            gss_center=agent.gss_center,
            date=date,
            start_time=start_time,
            end_time=end_time,
            max_farmers=max_farmers,
            max_bags=max_bags,
            available_bags=max_bags
        )
        return redirect('agent_dashboard')
    return render(request, 'agent/create_slot.html', {'agent': agent})

def agent_verify(request):
    if not request.session.get('agent_logged_in'): return redirect('agent_login')
    agent = DistributorAgent.objects.get(ssoid=request.session['agent_ssoid'])
    
    booking = None
    if request.method == 'POST':
        ref_id = request.POST.get('reference_id')
        action = request.POST.get('action', 'verify')
        
        booking = Booking.objects.filter(reference_id=ref_id).first()
        if not booking:
            messages.error(request, _("Booking not found."))
        elif booking.slot.gss_center != agent.gss_center:
            messages.error(request, _(f"WARNING: This booking belongs to {booking.slot.gss_center.name}. You cannot distribute it from {agent.gss_center.name}."))
            booking = None
        elif action == 'distribute' and booking.status != 'DISTRIBUTED':
            now = timezone.now()
            if booking.slot.start_time:
                slot_start = timezone.make_aware(datetime.datetime.combine(booking.slot.date, booking.slot.start_time))
                if now < slot_start:
                    messages.error(request, _("Farmer cannot collect bags before their allocated slot time."))
                    return render(request, 'agent/verify.html', {'booking': booking})
                    
            booking.status = 'DISTRIBUTED'
            booking.save()
            # Deduct physical stock from center
            center = booking.slot.gss_center
            center.total_stock -= booking.bags_booked
            center.save()
            messages.success(request, _(f"Successfully distributed {booking.bags_booked} bags. Physical stock updated."))
            return redirect('agent_dashboard')
    return render(request, 'agent/verify.html', {'booking': booking})


def agent_handle_late_notice(request, booking_id):
    if not request.session.get('agent_logged_in'): return redirect('agent_login')
    agent = DistributorAgent.objects.get(ssoid=request.session['agent_ssoid'])
    
    booking = get_object_or_404(Booking, id=booking_id, slot__gss_center=agent.gss_center)
    action = request.POST.get('action')
    if action == 'approve':
        booking.late_notice_approved = True
        booking.save()
        messages.success(request, _("Late notice approved."))
    elif action == 'reject':
        booking.late_notice_filed = False # Reset so penalty applies lazily
        booking.save()
        messages.success(request, _("Late notice rejected. Penalty will apply if uncollected."))
    return redirect('agent_dashboard')
def agent_logout(request):
    request.session.flush()
    return redirect('agent_login')


# --- ADMIN SEVA (ERP PORTAL) ---

def erp_dashboard(request):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return redirect('/erp-admin/login/?next=/erp/dashboard/')
        
    total_bags_available = GSSCenter.objects.aggregate(total=Sum('total_stock'))['total'] or 0
    total_revenue = Booking.objects.filter(payment_status='COMPLETED').count() * 266
    total_distributed_bags = Booking.objects.filter(status='DISTRIBUTED').aggregate(total=Sum('bags_booked'))['total'] or 0
    
    search_query = request.GET.get('search', '')
    if search_query:
        centers = GSSCenter.objects.filter(name__icontains=search_query)
    else:
        centers = GSSCenter.objects.all()
        
    return render(request, 'erp/dashboard.html', {
        'total_bags_available': total_bags_available,
        'total_revenue': total_revenue,
        'total_distributed_bags': total_distributed_bags,
        'centers': centers,
        'search_query': search_query
    })

def erp_center_detail(request, center_id):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return redirect('/erp-admin/login/')
        
    center = get_object_or_404(GSSCenter, id=center_id)
    revenue = Booking.objects.filter(slot__gss_center=center, payment_status='COMPLETED').count() * 266
    agents = DistributorAgent.objects.filter(gss_center=center)
    
    return render(request, 'erp/center_detail.html', {
        'center': center,
        'agents': agents,
        'revenue': revenue
    })

def erp_slots_data(request, center_id, tab):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return redirect('/erp-admin/login/')
        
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
        'current_tab': tab
    })

def erp_allocate(request):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return redirect('/erp-admin/login/')
        
    if request.method == 'POST':
        center_ids = request.POST.getlist('center_ids')
        bags_to_add = int(request.POST.get('bags', 0))
        
        GSSCenter.objects.filter(id__in=center_ids).update(
            total_stock=F('total_stock') + bags_to_add,
            cumulative_stock=F('cumulative_stock') + bags_to_add
        )
        return redirect('erp_dashboard')
        
    search_query = request.GET.get('search', '')
    if search_query:
        centers = GSSCenter.objects.filter(name__icontains=search_query)
    else:
        centers = GSSCenter.objects.all()
        
    return render(request, 'erp/allocate.html', {
        'centers': centers,
        'search_query': search_query
    })

from django.contrib.auth import logout
from django.http import JsonResponse

def erp_logout(request):
    logout(request)
    return redirect('/erp-admin/login/?next=/erp/dashboard/')

def erp_api_dashboard_stats(request):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    total_bags_available = GSSCenter.objects.aggregate(total=Sum('total_stock'))['total'] or 0
    total_distributed_bags = Booking.objects.filter(status='DISTRIBUTED').aggregate(total=Sum('bags_booked'))['total'] or 0
    return JsonResponse({
        'total_bags_available': total_bags_available,
        'total_distributed_bags': total_distributed_bags
    })

def erp_api_center_stats(request, center_id):
    if not request.user.is_authenticated or not request.user.is_superuser:
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    center = get_object_or_404(GSSCenter, id=center_id)
    
    from django.db.models import Sum, Q
    from django.db.models.functions import Coalesce
    slots = center.slots.annotate(
        dist_bags=Coalesce(Sum('bookings__bags_booked', filter=Q(bookings__status='DISTRIBUTED')), 0)
    )
    
    slots_data = []
    for slot in slots:
        slots_data.append({
            'id': slot.id,
            'available_bags': slot.available_bags,
            'distributed_bags': slot.dist_bags
        })
    return JsonResponse({
        'total_stock': center.total_stock,
        'unallocated_stock': center.unallocated_stock,
        'slots': slots_data
    })

def agent_api_dashboard_stats(request):
    if not request.session.get('agent_logged_in'):
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    agent = DistributorAgent.objects.get(ssoid=request.session['agent_ssoid'])
    return JsonResponse({
        'total_stock': agent.gss_center.total_stock,
        'unallocated_stock': agent.gss_center.unallocated_stock,
        'cumulative_stock': agent.gss_center.cumulative_stock
    })

def api_stock_sync(request):
    is_farmer = request.session.get('farmer_logged_in', False)
    is_agent = request.session.get('agent_logged_in', False)
    is_erp = request.user.is_authenticated and request.user.is_superuser
    
    if not (is_farmer or is_agent or is_erp):
        return JsonResponse({'error': 'Unauthorized access'}, status=403)
        
    release_expired_holds()
    
    centers_data = {}
    for center in GSSCenter.objects.all():
        centers_data[str(center.id)] = {
            'total_stock': center.total_stock,
            'unallocated_stock': center.unallocated_stock
        }
        
    slots_data = {}
    from django.db.models import Sum, Q
    from django.db.models.functions import Coalesce
    slots = Slot.objects.annotate(
        dist_bags=Coalesce(Sum('bookings__bags_booked', filter=Q(bookings__status='DISTRIBUTED')), 0)
    )
    for slot in slots:
        slots_data[str(slot.id)] = {
            'available_bags': slot.available_bags,
            'booked_farmers': slot.booked_farmers,
            'completed_farmers': slot.completed_farmers,
            'distributed_bags': slot.dist_bags
        }
        
    return JsonResponse({
        'centers': centers_data,
        'slots': slots_data
    })

def erp_farmers_list(request):
    if not (request.user.is_authenticated and request.user.is_superuser):
        return redirect('/admin/login/?next=/erp/farmers/')
        
    search_query = request.GET.get('search', '')
    center_id = request.GET.get('center_id', '')
    
    farmers = Farmer.objects.all()
    if search_query:
        # Note: Since farmer name and ID are EncryptedCharField, filtering via DB queries might not work seamlessly 
        # unless custom logic is used. But for now, we'll fetch all and filter in memory if needed, 
        # or rely on basic exact matches if supported by the custom field.
        # Given they are encrypted, we must filter in memory:
        matched_farmers = []
        sq_lower = search_query.lower()
        for f in farmers:
            if sq_lower in str(f.name).lower() or sq_lower in str(f.farmer_id).lower():
                matched_farmers.append(f)
        farmers = matched_farmers
        
    if center_id:
        # We can filter this in DB since it's a ForeignKey
        if isinstance(farmers, list):
            farmers = [f for f in farmers if str(f.gss_center_id) == center_id]
        else:
            farmers = farmers.filter(gss_center_id=center_id)
            
    centers = GSSCenter.objects.all()
    context = {
        'farmers': farmers,
        'centers': centers,
        'search_query': search_query,
        'selected_center': center_id
    }
    return render(request, 'erp/farmers_list.html', context)

def erp_farmer_detail(request, farmer_id):
    if not (request.user.is_authenticated and request.user.is_superuser):
        return redirect('/admin/login/?next=/erp/farmers/')
        
    # We must find the farmer by farmer_id. Since farmer_id is encrypted, 
    # we might need to iterate or match directly if deterministic encryption supports exact match lookup.
    # Deterministic encryption allows exact match lookup:
    try:
        farmer = Farmer.objects.get(farmer_id=farmer_id)
    except Farmer.DoesNotExist:
        # Fallback to loop if exact lookup fails due to lazy decryption issues
        farmer = next((f for f in Farmer.objects.all() if str(f.farmer_id) == farmer_id), None)
        if not farmer:
            messages.error(request, "Farmer not found.")
            return redirect('erp_farmers_list')
            
    bookings = farmer.bookings.all().order_by('-booking_date')
    
    context = {
        'farmer': farmer,
        'bookings': bookings
    }
    return render(request, 'erp/farmer_detail.html', context)
