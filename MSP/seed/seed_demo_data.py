import os
import sys
import uuid
import hashlib
import hmac
from decimal import Decimal
from datetime import datetime, date, time, timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(BASE_DIR, 'kisanseva_backend')
sys.path.insert(0, BACKEND_DIR)
sys.path.insert(0, BASE_DIR)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'kisanseva_backend.settings')

import django
django.setup()

from django.utils import timezone
from procurement.models import (
    Center, Crop, Officer, Slot, Booking, Verification,
    Procurement, Payment, Notification, AuditLog, Farmer, RepresentativeLink
)


def generate_qr_token(reference_id, slot_id, farmer_id):
    secret = "kisanseva-secret-key-2026"
    msg = f"{reference_id}:{slot_id}:{farmer_id}"
    sig = hmac.new(secret.encode('utf-8'), msg.encode('utf-8'), hashlib.sha256).hexdigest()[:16]
    return f"KS-TOKEN:{reference_id}:{sig}"


def seed_demo_data():
    print("Seeding demo slots, bookings, and audit records...")

    wheat = Crop.objects.get(crop_code='WHEAT')
    mustard = Crop.objects.get(crop_code='MUSTARD')
    gram = Crop.objects.get(crop_code='GRAM')

    # Pick 4 demo centers
    centers = Center.objects.filter(name__in=['Aasalpur', 'Bagru', 'Kalwara', 'Sanganer'])
    if not centers.exists():
        centers = Center.objects.all()[:4]

    today = date.today()
    tomorrow = today + timedelta(days=1)

    slots_created = []

    # Slot 1: Today morning Wheat at Center 1 (Partial bookings)
    c1 = centers[0]
    manager1 = c1.officers.first()
    s1, _ = Slot.objects.get_or_create(
        center=c1,
        crop=wheat,
        date=today,
        start_time=time(9, 0),
        end_time=time(12, 0),
        defaults={
            'max_farmers': 10,
            'max_weight': Decimal('400.00'),
            'booked_farmers': 3,
            'booked_weight': Decimal('115.00'),
            'status': 'OPEN',
            'created_by': manager1
        }
    )
    slots_created.append(s1)

    # Slot 2: Today afternoon Wheat at Center 1 (Full)
    s2, _ = Slot.objects.get_or_create(
        center=c1,
        crop=wheat,
        date=today,
        start_time=time(13, 0),
        end_time=time(16, 0),
        defaults={
            'max_farmers': 8,
            'max_weight': Decimal('300.00'),
            'booked_farmers': 8,
            'booked_weight': Decimal('300.00'),
            'status': 'FULL',
            'created_by': manager1
        }
    )
    slots_created.append(s2)

    # Slot 3: Tomorrow morning Mustard at Center 1 (Open)
    s3, _ = Slot.objects.get_or_create(
        center=c1,
        crop=mustard,
        date=tomorrow,
        start_time=time(9, 0),
        end_time=time(13, 0),
        defaults={
            'max_farmers': 12,
            'max_weight': Decimal('450.00'),
            'booked_farmers': 1,
            'booked_weight': Decimal('35.00'),
            'status': 'OPEN',
            'created_by': manager1
        }
    )
    slots_created.append(s3)

    # Slot 4: Today morning Gram at Center 2
    if len(centers) > 1:
        c2 = centers[1]
        manager2 = c2.officers.first()
        s4, _ = Slot.objects.get_or_create(
            center=c2,
            crop=wheat,
            date=today,
            start_time=time(9, 30),
            end_time=time(12, 30),
            defaults={
                'max_farmers': 10,
                'max_weight': Decimal('350.00'),
                'booked_farmers': 2,
                'booked_weight': Decimal('70.00'),
                'status': 'OPEN',
                'created_by': manager2
            }
        )
        slots_created.append(s4)

    # Slot 5: Center 2 Delayed slot demo
    if len(centers) > 1:
        s5, _ = Slot.objects.get_or_create(
            center=c2,
            crop=mustard,
            date=today,
            start_time=time(13, 30),
            end_time=time(16, 30),
            defaults={
                'max_farmers': 6,
                'max_weight': Decimal('200.00'),
                'booked_farmers': 4,
                'booked_weight': Decimal('140.00'),
                'status': 'DELAYED',
                'delay_minutes': 45,
                'delay_reason': 'Weighbridge calibration and moisture meter maintenance',
                'created_by': manager2
            }
        )
        slots_created.append(s5)

    print(f"Created {len(slots_created)} demo slots across centers.")

    # Now create sample bookings for demo farmers
    # Demo Farmer 1: Raj Reddy (99990000001)
    f1 = Farmer.objects.get(farmer_id='99990000001')
    # Demo Farmer 2: Seema Kumar (99990000002) - same family
    f2 = Farmer.objects.get(farmer_id='99990000002')
    # Demo Farmer 3: Rajesh Sharma (99990000003)
    f3 = Farmer.objects.get(farmer_id='99990000003')
    # Demo Farmer 4: Rekha Choudhary (99990000004)
    f4 = Farmer.objects.get(farmer_id='99990000004')
    # Demo Farmer 5: Anuj Nair (99990000005)
    f5 = Farmer.objects.get(farmer_id='99990000005')

    # Link f2 as representative under f1
    rep_link, _ = RepresentativeLink.objects.get_or_create(
        responsible_farmer=f1,
        linked_farmer=f2,
        defaults={'status': 'ACTIVE'}
    )

    # Booking 1: Farmer 1 Confirmed booking for today morning
    slot_dt = timezone.now().replace(hour=12, minute=0, second=0) + timedelta(minutes=60)
    b1_ref = "KS-2026-00001"
    b1, _ = Booking.objects.get_or_create(
        reference_id=b1_ref,
        defaults={
            'farmer': f1,
            'crop': wheat,
            'slot': s1,
            'declared_weight': Decimal('45.00'),
            'status': 'CONFIRMED',
            'idempotency_key': str(uuid.uuid4()),
            'qr_token': generate_qr_token(b1_ref, s1.id, f1.farmer_id),
            'token_expires_at': slot_dt,
            'confirmed_at': timezone.now() - timedelta(hours=2)
        }
    )

    # Booking 2: Farmer 3 In Verification state
    b2_ref = "KS-2026-00002"
    b2, _ = Booking.objects.get_or_create(
        reference_id=b2_ref,
        defaults={
            'farmer': f3,
            'crop': wheat,
            'slot': s1,
            'declared_weight': Decimal('35.00'),
            'status': 'CHECKED_IN',
            'idempotency_key': str(uuid.uuid4()),
            'qr_token': generate_qr_token(b2_ref, s1.id, f3.farmer_id),
            'token_expires_at': slot_dt,
            'checked_in_at': timezone.now() - timedelta(minutes=25),
            'confirmed_at': timezone.now() - timedelta(hours=4)
        }
    )

    # Booking 3: Farmer 4 Procured & Paid
    b3_ref = "KS-2026-00003"
    b3, _ = Booking.objects.get_or_create(
        reference_id=b3_ref,
        defaults={
            'farmer': f4,
            'crop': wheat,
            'slot': s1,
            'declared_weight': Decimal('35.00'),
            'accepted_weight': Decimal('35.00'),
            'status': 'PAID',
            'idempotency_key': str(uuid.uuid4()),
            'qr_token': generate_qr_token(b3_ref, s1.id, f4.farmer_id),
            'token_expires_at': slot_dt,
            'checked_in_at': timezone.now() - timedelta(hours=1),
            'confirmed_at': timezone.now() - timedelta(hours=5)
        }
    )

    # Create Verification for Booking 3
    v3, _ = Verification.objects.get_or_create(
        booking=b3,
        defaults={
            'worker': manager1,
            'stage': 'PHYSICAL_QUALITY',
            'decision': 'APPROVED',
            'provisional_weight': Decimal('35.00')
        }
    )

    # Create Procurement for Booking 3
    p3, _ = Procurement.objects.get_or_create(
        booking=b3,
        defaults={
            'operator': manager1,
            'declared_weight': Decimal('35.00'),
            'accepted_weight': Decimal('35.00'),
            'rate_per_quintal': wheat.msp_rate,
            'total_amount': Decimal('35.00') * wheat.msp_rate
        }
    )

    # Create Payment for Booking 3
    pay3, _ = Payment.objects.get_or_create(
        procurement=p3,
        defaults={
            'dbt_reference': f"DBT-RAJ-2026-{uuid.uuid4().hex[:8].upper()}",
            'amount': p3.total_amount,
            'status': 'SUCCESSFUL',
            'expected_completion_time': timezone.now() - timedelta(minutes=15)
        }
    )

    # Seed Notifications
    Notification.objects.get_or_create(
        recipient_mobile=f1.mobile_no,
        event_type='BOOKING_CONFIRMED',
        defaults={
            'channel': 'WHATSAPP',
            'payload': {
                'farmer_name': f1.full_name,
                'crop': wheat.name,
                'center': c1.name,
                'slot_time': '09:00 - 12:00',
                'ref': b1_ref
            },
            'status': 'DELIVERED'
        }
    )

    Notification.objects.get_or_create(
        recipient_mobile=f4.mobile_no,
        event_type='PAYMENT_UPDATED',
        defaults={
            'channel': 'SMS',
            'payload': {
                'farmer_name': f4.full_name,
                'amount': float(p3.total_amount),
                'dbt_ref': pay3.dbt_reference,
                'status': 'SUCCESSFUL'
            },
            'status': 'DELIVERED'
        }
    )

    # Seed Audit Logs
    AuditLog.objects.create(
        actor_type='FARMER',
        actor_id=f1.farmer_id,
        action='LINK_REPRESENTATIVE',
        entity_type='RepresentativeLink',
        entity_id=str(rep_link.id),
        after_state={'responsible': f1.farmer_id, 'linked': f2.farmer_id, 'status': 'ACTIVE'},
        ip_address='127.0.0.1'
    )

    AuditLog.objects.create(
        actor_type='FARMER',
        actor_id=f1.farmer_id,
        action='CONFIRM_BOOKING',
        entity_type='Booking',
        entity_id=b1.reference_id,
        after_state={'ref': b1.reference_id, 'weight': 45.0, 'status': 'CONFIRMED'},
        ip_address='127.0.0.1'
    )

    AuditLog.objects.create(
        actor_type='AGENT',
        actor_id=manager1.sso_id if manager1 else 'system.agent',
        action='COMPLETE_PROCUREMENT',
        entity_type='Procurement',
        entity_id=str(p3.id),
        after_state={'booking_ref': b3.reference_id, 'accepted_weight': 35.0, 'amount': float(p3.total_amount)},
        ip_address='127.0.0.1'
    )

    print("Successfully seeded demo slots, bookings, verifications, payments, notifications, and audit logs!")


if __name__ == '__main__':
    if '--confirm' not in sys.argv and '--force' not in sys.argv:
        print("\n" + "=" * 60)
        print("DEMO SEED SCRIPT DISABLED BY DEFAULT (§2 Requirement)")
        print("This script creates sample demo slots, bookings, and payments.")
        print("To deliberately seed this sample operational data, run:")
        print("    python seed/seed_demo_data.py --confirm")
        print("or via management command:")
        print("    python manage.py seed_demo_data --confirm")
        print("=" * 60 + "\n")
        sys.exit(0)
    seed_demo_data()
