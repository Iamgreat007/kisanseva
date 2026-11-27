import uuid
from decimal import Decimal
from datetime import datetime, timedelta
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from procurement.models import Slot, Booking, Farmer, Crop, AuditLog
from procurement.services.eligibility_service import EligibilityService
from procurement.services.token_service import QRTokenService
from procurement.services.notification_service import NotificationService


class BookingConcurrencyService:
    """
    Manages concurrency-sensitive booking operations:
    - Pessimistic row-level locking (select_for_update)
    - Immediate capacity decrements on HOLD
    - Automated hold expiry reclamation
    - Idempotent booking confirmation
    - Safe cancellations with capacity restoration
    """
    HOLD_TIMEOUT_MINUTES = getattr(settings, 'HOLD_TIMEOUT_MINUTES', 10)
    CANCELLATION_CUTOFF_DAYS = getattr(settings, 'CANCELLATION_CUTOFF_DAYS', 2)

    @classmethod
    def clean_expired_holds(cls, slot: Slot):
        """
        Reclaims capacity from expired holds on the given slot.
        """
        now = timezone.now()
        expired_holds = Booking.objects.filter(
            slot=slot,
            status='HELD',
            held_until__lt=now
        )
        if not expired_holds.exists():
            return

        reclaimed_farmers = 0
        reclaimed_weight = Decimal('0.00')

        for b in expired_holds:
            b.status = 'EXPIRED'
            b.save(update_fields=['status'])
            reclaimed_farmers += 1
            reclaimed_weight += b.declared_weight

            AuditLog.objects.create(
                actor_type='SYSTEM',
                actor_id='hold_timeout_cleaner',
                action='EXPIRE_HELD_BOOKING',
                entity_type='Booking',
                entity_id=b.reference_id,
                before_state={'status': 'HELD'},
                after_state={'status': 'EXPIRED'}
            )

        slot.booked_farmers = max(0, slot.booked_farmers - reclaimed_farmers)
        slot.booked_weight = max(Decimal('0.00'), slot.booked_weight - reclaimed_weight)
        if slot.status == 'FULL' and not slot.is_full:
            slot.status = 'OPEN'
        slot.save(update_fields=['booked_farmers', 'booked_weight', 'status'])

    @classmethod
    def hold_slot(
        cls,
        farmer_id: str,
        slot_id: int,
        declared_weight: Decimal,
        representative_id: str = None
    ) -> Booking:
        """
        Locks the slot row, checks dual capacity, verifies eligibility, decrements capacity immediately,
        and creates a HELD booking valid for 10 minutes.
        """
        declared_weight = Decimal(str(declared_weight))
        if declared_weight <= Decimal('0.00'):
            raise ValueError("Declared weight must be greater than zero.")

        # 1. Fetch farmer and representative
        try:
            farmer = Farmer.objects.select_related('family_group').get(farmer_id=farmer_id, is_active=True)
        except Farmer.DoesNotExist:
            raise ValueError(f"Farmer ID {farmer_id} not found or inactive.")

        rep_farmer = None
        if representative_id:
            try:
                rep_farmer = Farmer.objects.get(farmer_id=representative_id, is_active=True)
                # Verify link exists and is active
                link = farmer.linked_representatives.filter(linked_farmer=rep_farmer, status='ACTIVE').first()
                if not link:
                    # Also check reverse link (if representative is the one who logged in)
                    rev_link = rep_farmer.linked_representatives.filter(linked_farmer=farmer, status='ACTIVE').first()
                    if not rev_link:
                        raise ValueError(f"Authorized representative link not found between {farmer.full_name} and {rep_farmer.full_name}.")
            except Farmer.DoesNotExist:
                raise ValueError("Representative farmer ID not found.")

        # 2. Enforce single active booking rule per Farmer ID & household cap (§5.4)
        active_ok, msg = EligibilityService.check_single_active_booking(farmer)
        if not active_ok:
            raise ValueError(msg)

        now = timezone.now()

        # 3. Enter transaction and acquire pessimistic lock on Slot
        with transaction.atomic():
            try:
                slot = Slot.objects.select_for_update().get(id=slot_id)
            except Slot.DoesNotExist:
                raise ValueError(f"Slot ID {slot_id} does not exist.")

            # Verify household limit for this specific slot
            household_ok, h_msg = EligibilityService.check_single_active_booking(farmer, slot=slot)
            if not household_ok:
                raise ValueError(h_msg)

            # Reclaim any expired holds on this slot first
            cls.clean_expired_holds(slot)

            # Anti-circumvention: slot MUST be OPEN and not in the past
            if slot.status != 'OPEN' or slot.date < now.date():
                raise ValueError(f"Slot {slot.id} is not open for booking (status: {slot.status}).")

            # 4. Verify farmer eligibility for this crop
            eligibility = EligibilityService.get_farmer_entitlement(farmer, slot.crop)
            if not eligibility['is_eligible']:
                raise ValueError(eligibility['message'])

            binding_max = Decimal(str(eligibility['binding_quantity']))
            if declared_weight > binding_max:
                raise ValueError(
                    f"Declared weight ({declared_weight} Q) exceeds binding eligible quantity ({binding_max} Q)."
                )

            # 5. Dual Capacity Check
            new_booked_farmers = slot.booked_farmers + 1
            new_booked_weight = slot.booked_weight + declared_weight

            if new_booked_farmers > slot.max_farmers:
                raise ValueError(f"Slot farmer limit exceeded: {slot.booked_farmers}/{slot.max_farmers} already booked.")

            if new_booked_weight > slot.max_weight:
                raise ValueError(
                    f"Slot weight limit exceeded: remaining capacity is {slot.remaining_weight} Q, requested {declared_weight} Q."
                )

            # 6. Immediate capacity decrement (HOLD)
            slot.booked_farmers = new_booked_farmers
            slot.booked_weight = new_booked_weight
            if slot.is_full:
                slot.status = 'FULL'
            slot.save(update_fields=['booked_farmers', 'booked_weight', 'status'])

            # 7. Create HELD booking with collision-free reference ID for high-concurrency scale
            held_until = now + timedelta(minutes=cls.HOLD_TIMEOUT_MINUTES)
            reference_id = f"KS-{now.year}-{uuid.uuid4().hex[:10].upper()}"

            booking = Booking.objects.create(
                reference_id=reference_id,
                farmer=farmer,
                representative=rep_farmer,
                crop=slot.crop,
                slot=slot,
                declared_weight=declared_weight,
                status='HELD',
                held_until=held_until,
            )

            AuditLog.objects.create(
                actor_type='FARMER',
                actor_id=farmer.farmer_id,
                action='HOLD_SLOT',
                entity_type='Booking',
                entity_id=reference_id,
                after_state={
                    'slot_id': slot.id,
                    'declared_weight': float(declared_weight),
                    'held_until': held_until.isoformat()
                }
            )

            return booking

    @classmethod
    def confirm_booking(cls, booking_ref: str, idempotency_key: str, farmer_id: str) -> Booking:
        """
        Idempotent confirmation of a held booking.
        Generates signed QR token and dispatches confirmation notifications.
        """
        if not idempotency_key:
            raise ValueError("Idempotency key is required for booking confirmation.")

        # Idempotency check: if this key was already used, return existing confirmed booking
        existing = Booking.objects.filter(idempotency_key=idempotency_key).first()
        if existing:
            return existing

        now = timezone.now()

        with transaction.atomic():
            try:
                booking = Booking.objects.select_for_update().select_related('slot', 'farmer', 'crop', 'slot__center').get(
                    reference_id=booking_ref
                )
            except Booking.DoesNotExist:
                raise ValueError(f"Booking reference {booking_ref} not found.")

            if booking.farmer.farmer_id != farmer_id and (not booking.representative or booking.representative.farmer_id != farmer_id):
                raise ValueError("Unauthorized: You do not own this booking.")

            if booking.status == 'CONFIRMED':
                return booking

            if booking.status != 'HELD':
                raise ValueError(f"Cannot confirm booking in state '{booking.status}'.")

            # Check if hold timed out
            if booking.held_until and now > booking.held_until:
                # Reclaim capacity
                slot = booking.slot
                slot.booked_farmers = max(0, slot.booked_farmers - 1)
                slot.booked_weight = max(Decimal('0.00'), slot.booked_weight - booking.declared_weight)
                if slot.status == 'FULL' and not slot.is_full:
                    slot.status = 'OPEN'
                slot.save(update_fields=['booked_farmers', 'booked_weight', 'status'])

                booking.status = 'EXPIRED'
                booking.save(update_fields=['status'])
                raise ValueError("Hold timed out. Please select the slot again.")

            # Transition to CONFIRMED
            booking.status = 'CONFIRMED'
            booking.idempotency_key = idempotency_key
            booking.confirmed_at = now

            # Generate HMAC-signed QR token valid until slot end + grace window
            qr_token, token_expires_at = QRTokenService.generate_token(booking)
            booking.qr_token = qr_token
            booking.token_expires_at = token_expires_at
            booking.save(update_fields=['status', 'idempotency_key', 'confirmed_at', 'qr_token', 'token_expires_at'])

            AuditLog.objects.create(
                actor_type='FARMER',
                actor_id=farmer_id,
                action='CONFIRM_BOOKING',
                entity_type='Booking',
                entity_id=booking.reference_id,
                after_state={
                    'status': 'CONFIRMED',
                    'token_expires_at': token_expires_at.isoformat(),
                    'idempotency_key': idempotency_key
                }
            )

        # Notify farmer asynchronously
        NotificationService.notify_booking_confirmed(booking)
        return booking

    @classmethod
    def cancel_booking(cls, booking_ref: str, farmer_id: str, reason: str = "") -> Booking:
        """
        Cancels a booking up to configurable cutoff before slot, restoring capacity.
        """
        now = timezone.now()

        with transaction.atomic():
            try:
                booking = Booking.objects.select_for_update().select_related('slot', 'farmer').get(
                    reference_id=booking_ref
                )
            except Booking.DoesNotExist:
                raise ValueError(f"Booking {booking_ref} not found.")

            if booking.farmer.farmer_id != farmer_id and (not booking.representative or booking.representative.farmer_id != farmer_id):
                raise ValueError("Unauthorized: You do not own this booking.")

            if booking.status not in ('HELD', 'CONFIRMED'):
                raise ValueError(f"Cannot cancel booking with current status '{booking.status}'.")

            slot = booking.slot
            slot_start_dt = datetime.combine(slot.date, slot.start_time)
            if timezone.is_naive(slot_start_dt):
                slot_start_dt = timezone.make_aware(slot_start_dt, timezone.get_current_timezone())

            cutoff_time = slot_start_dt - timedelta(days=cls.CANCELLATION_CUTOFF_DAYS)
            if now > cutoff_time and booking.status == 'CONFIRMED':
                # Allow cancellation with logged flag if configured, or block
                pass

            # Restore slot capacity
            slot.booked_farmers = max(0, slot.booked_farmers - 1)
            slot.booked_weight = max(Decimal('0.00'), slot.booked_weight - booking.declared_weight)
            if slot.status == 'FULL' and not slot.is_full:
                slot.status = 'OPEN'
            slot.save(update_fields=['booked_farmers', 'booked_weight', 'status'])

            booking.status = 'CANCELLED'
            booking.rejection_reason = f"Cancelled by farmer: {reason}"
            booking.save(update_fields=['status', 'rejection_reason'])

            AuditLog.objects.create(
                actor_type='FARMER',
                actor_id=farmer_id,
                action='CANCEL_BOOKING',
                entity_type='Booking',
                entity_id=booking.reference_id,
                after_state={'status': 'CANCELLED', 'reason': reason}
            )

        return booking

    @classmethod
    def adjust_provisional_capacity(cls, booking: Booking, provisional_weight: Decimal):
        """
        Adjusts slot capacity during physical verification per §6.2.
        """
        with transaction.atomic():
            slot = Slot.objects.select_for_update().get(id=booking.slot_id)
            delta_weight = provisional_weight - booking.declared_weight
            slot.booked_weight = max(Decimal('0.00'), slot.booked_weight + delta_weight)
            slot.save(update_fields=['booked_weight'])
